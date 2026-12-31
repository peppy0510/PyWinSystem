# encoding: utf-8


'''
author: Taehong Kim
email: peppy0510@hotmail.com
'''


import os
import subprocess
import threading
import time
import winreg
import wx
import wx.adv

import processes
import rootcerts  # noqa # https on a Windows just installed

from diskbox import DiskBox
from displaystate import DisplayState
from hardwarebox import HardwareBox
from processbox import ProcessBox
from resourcebox import ResourceBox
from sampler import Sampler
from settingsbox import SettingsBox
from sidemenu import SideMenu
from titlebar import TitleBar
from tray import TrayIcon
from updatebox import UpdateBox
from updater import Updater
from updater import restart_source
from updater import wx_call
from utilities import APP_NAME
from utilities import THEMES
from utilities import apply_clip_siblings
from utilities import apply_no_caption
from utilities import apply_titlebar_theme
from utilities import call_painted
from utilities import get_asset_path
from utilities import get_frame_margins
from utilities import load_settings
from utilities import save_settings
from monitorspage import MonitorsPage
from wslbox import WslBox


DEFAULT_SIZE = (480, 720)
MIN_SIZE = (340, 480)

MENU_ITEMS = (('Resources', 'chart'), ('Processes', 'list'), ('Hardware', 'chip'),
              ('Monitors', 'monitor'), ('Disks', 'disk'), ('WSL', 'terminal'), None,
              ('Settings', 'settings'))

FRAME_STYLE = wx.DEFAULT_FRAME_STYLE & ~wx.CAPTION

# the sampler ticks once a second at best, too slow to follow the cursor
HEADER_POLL = 150

MIN_VISIBLE_WIDTH = 120
MIN_VISIBLE_HEIGHT = 32


def is_windows_dark():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize')
        value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
        winreg.CloseKey(key)
        return value == 0
    except OSError:
        return True


class SamplerThread(threading.Thread):
    # WM_TIMER starves while the mouse keeps moving; a thread keeps the beat

    def __init__(self, frame):
        super().__init__(name='sampler', daemon=True)
        self.frame = frame
        self.sampler = Sampler()
        self.table = processes.ProcessTable()
        self.listing = False
        self.detailed = True
        self.interval = 1.0
        self.running = True
        self.visible = True
        self.updater = None

    def run(self):
        target = time.perf_counter()
        while self.running:
            target += self.interval
            delay = target - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                target = time.perf_counter()
            # hidden in the tray, the app still hears of a new release
            if self.running and self.updater is not None and self.updater.is_due():
                wx_call(self.updater.tick)
            if not self.running or not self.visible:
                continue
            if self.listing:
                try:
                    call_painted(self.frame, self.frame.on_processes, self.table.read(),
                                 time.monotonic())
                except Exception:
                    pass
            try:
                data = self.sampler.sample(self.detailed)
                call_painted(self.frame, self.frame.on_sample, data)
            except Exception:
                continue


class MainFrame(wx.Frame):

    stored_rect = None
    started = False
    restore_bounds = None
    tray = None
    quitting = False

    def __init__(self):
        settings = load_settings()
        super().__init__(None, title=APP_NAME, size=wx.Size(*DEFAULT_SIZE),
                         style=FRAME_STYLE)
        apply_no_caption(self)
        self.SetMinSize(wx.Size(*MIN_SIZE))

        self.theme_name = self.resolve_theme(settings.get('theme', 'dark'))
        theme = THEMES[self.theme_name]
        self.set_icon()

        self.folds = set(settings.get('folded_panels', []))

        self.book = wx.Simplebook(self)
        self.resourcebox = ResourceBox(self.book, theme, self.folds, self.store_settings)
        self.processbox = ProcessBox(self.book, theme, settings.get('processes'),
                                     self.store_settings, self.quit)
        self.hardwarebox = HardwareBox(self.book, theme, self.folds, self.store_settings)
        self.monitorspage = MonitorsPage(self.book, theme, settings, self.folds,
                                         self.store_settings, self.store_settings)
        self.diskbox = DiskBox(self.book, theme, self.folds, self.store_settings,
                               self.on_disks, self.quit)
        self.wslbox = WslBox(self.book, theme, self.folds, self.store_settings)
        self.settingsbox = SettingsBox(self.book, theme, settings, self.on_settings,
                                       self.folds, self.store_settings,
                                       self.monitorspage.reset_all, self.on_check_updates)
        for page in (self.resourcebox, self.processbox, self.hardwarebox, self.monitorspage,
                     self.diskbox, self.wslbox, self.settingsbox):
            self.book.AddPage(page, '')

        self.titlebar = TitleBar(self, theme, self.on_menu, self.toggle_maximize)
        # before the menu, which opens over it
        self.updatebox = UpdateBox(self, theme, self.on_update_action)
        self.updater = Updater(settings, self.on_update_checked)
        self.release = None
        self.sidemenu = SideMenu(self, theme, MENU_ITEMS, self.on_select)
        apply_clip_siblings(self.book)
        apply_clip_siblings(self.updatebox)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.titlebar, 0, wx.EXPAND)
        sizer.Add(self.updatebox, 0, wx.EXPAND)
        sizer.Add(self.book, 1, wx.EXPAND)
        self.SetSizer(sizer)

        self.header_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.update_header, self.header_timer)
        self.sampler = SamplerThread(self)
        self.sampler.updater = self.updater
        self.resourcebox.display = DisplayState()
        self.resourcebox.display.start()
        self.apply_theme()
        self.on_settings()

        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MAXIMIZE, self.on_maximize)
        self.Bind(wx.EVT_ICONIZE, self.on_iconize)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        # only the app hears this; hiding in the tray would hold the sign-out up
        wx.GetApp().Bind(wx.EVT_QUERY_END_SESSION, self.on_end_session)
        self.sampler.start()
        self.restore_rect(settings)
        self.started = True

    def is_rect_visible(self, rect):
        for index in range(wx.Display.GetCount()):
            shared = wx.Display(index).GetClientArea().Intersect(rect)
            if shared.width >= MIN_VISIBLE_WIDTH and shared.height >= MIN_VISIBLE_HEIGHT:
                return True
        return False

    def centre_on_primary(self):
        primary = wx.Display(wx.Display.GetFromPoint(wx.Point(0, 0))).GetClientArea()
        width, height = self.GetSize()
        self.SetPosition(wx.Point(primary.x + (primary.width - width) // 2,
                                  primary.y + (primary.height - height) // 2))

    def restore_rect(self, settings):
        stored = settings.get('rect')
        if stored and len(stored) == 4:
            rect = wx.Rect(*stored)
            if self.is_rect_visible(rect):
                self.SetRect(rect)
                self.stored_rect = list(stored)
                return
            self.SetSize(rect.GetSize())

        self.centre_on_primary()
        self.stored_rect = list(self.GetRect())

    def set_icon(self):
        path = get_asset_path('icon', 'icon.ico')
        if os.path.exists(path):
            self.SetIcon(wx.Icon(path, wx.BITMAP_TYPE_ICO))

    def apply_theme(self):
        theme = THEMES[self.theme_name]
        self.SetBackgroundColour(wx.Colour(theme['bg']))
        self.book.SetBackgroundColour(wx.Colour(theme['bg']))
        self.titlebar.set_theme(theme)
        self.sidemenu.set_theme(theme)
        self.updatebox.set_theme(theme)
        for page in (self.resourcebox, self.processbox, self.hardwarebox, self.monitorspage,
                     self.diskbox, self.wslbox, self.settingsbox):
            page.apply_theme(theme)
        apply_titlebar_theme(self, theme)
        self.Refresh()

    def on_menu(self):
        self.sidemenu.toggle()

    def on_select(self, index):
        self.book.SetSelection(index)
        listing = self.book.GetPage(index) is self.processbox
        self.processbox.set_active(listing)
        self.sampler.listing = listing
        self.sampler.detailed = self.book.GetPage(index) is self.resourcebox
        self.wslbox.set_active(self.book.GetPage(index) is self.wslbox)
        self.monitorspage.set_active(self.book.GetPage(index) is self.monitorspage)

    def toggle_maximize(self):
        # Windows maximizes a captionless frame past the work area and over the taskbar
        if self.restore_bounds is not None:
            bounds, self.restore_bounds = self.restore_bounds, None
            self.SetRect(wx.Rect(*bounds))
        else:
            self.restore_bounds = list(self.GetRect())
            index = max(0, wx.Display.GetFromWindow(self))
            work = wx.Display(index).GetClientArea()
            left, top, right, bottom = get_frame_margins(self)
            self.SetRect(wx.Rect(work.x - left, work.y - top,
                                 work.width + left + right,
                                 work.height + top + bottom))
        self.titlebar.set_maximized(self.restore_bounds is not None)

    def on_maximize(self, event):
        if not self.IsMaximized():
            return
        self.Maximize(False)
        if self.restore_bounds is None:
            self.toggle_maximize()

    def on_iconize(self, event):
        self.sampler.visible = not event.IsIconized()
        event.Skip()

    def on_char(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE and self.sidemenu.is_open():
            self.sidemenu.close()
            return
        event.Skip()

    @staticmethod
    def resolve_theme(choice):
        if choice == 'auto':
            return 'dark' if is_windows_dark() else 'light'
        return choice if choice in THEMES else 'dark'

    def on_settings(self):
        values = self.settingsbox.get_values()
        style = self.GetWindowStyle()
        if values['on_top']:
            self.SetWindowStyle(style | wx.STAY_ON_TOP)
        else:
            self.SetWindowStyle(style & ~wx.STAY_ON_TOP)

        theme_name = self.resolve_theme(values['theme'])
        if theme_name != self.theme_name:
            self.theme_name = theme_name
            self.apply_theme()
        self.sampler.interval = float(values['interval'])
        if values['tray_icon'] and self.tray is None:
            self.tray = TrayIcon(self)
            self.tray.Bind(wx.adv.EVT_TASKBAR_BALLOON_CLICK, lambda event: self.show_window())
        elif not values['tray_icon'] and self.tray is not None:
            self.remove_tray()
        self.settingsbox.update_tray_note()
        self.updater.enabled = values['update_check']
        self.resourcebox.set_interval(values['interval'])
        self.processbox.set_interval(values['interval'])
        self.resourcebox.set_electricity(values)
        if values['auto_hide_menu']:
            if not self.header_timer.IsRunning():
                self.header_timer.Start(HEADER_POLL)
        else:
            self.header_timer.Stop()
        self.update_header()
        self.store_settings()

    def update_header(self, event=None):
        visible = (not self.settingsbox.autohide.GetValue() or
                   self.book.GetCurrentPage() is self.settingsbox or
                   self.sidemenu.is_open() or
                   self.GetScreenRect().Contains(wx.GetMousePosition()))
        self.titlebar.set_visible(visible)

    def remove_tray(self):
        self.tray.RemoveIcon()
        self.tray.Destroy()
        self.tray = None

    def quit(self):
        self.quitting = True
        self.Close(True)

    def on_end_session(self, event):
        self.quitting = True
        event.Skip()

    def show_window(self):
        if self.IsIconized():
            self.Iconize(False)
        self.Show()
        self.Raise()
        self.SetFocus()
        self.sampler.visible = True
        self.wslbox.set_active(self.book.GetCurrentPage() is self.wslbox)

    def hide_window(self):
        if self.IsIconized() is False and self.IsMaximized() is False:
            self.stored_rect = list(self.GetRect())
        self.store_settings()
        # a second launch may have shown the window behind wx's back
        self.Show(True)
        self.Hide()
        self.sampler.visible = False
        self.wslbox.set_active(False)

    def get_tray_items(self):
        busy = self.wslbox.is_busy()
        return [('Restart WSL', None if busy else self.wslbox.restart),
                ('Apply WSL settings', None if busy else self.wslbox.apply)]

    def on_check_updates(self):
        self.settingsbox.check_now.set_tone('plain')
        self.settingsbox.check_now.set_description('Checking…')
        self.updater.check(forced=True)

    def get_checked_time(self):
        return time.strftime('%H:%M', time.localtime(self.updater.checked_at))

    def on_update_checked(self, release, result, forced):
        # a queued call can arrive after close
        if not self:
            return
        card = self.settingsbox.check_now
        card.set_tone('warn' if result == 'error' else 'plain')
        if result == 'error':
            card.set_description('Could not reach GitHub')
            return
        self.store_settings()
        if result == 'found':
            card.set_description(f'{release["version"]} is available')
            self.show_update(release)
        elif result == 'skipped':
            card.set_description(f'{self.updater.skipped} skipped, '
                                 f'checked at {self.get_checked_time()}')
        else:
            card.set_description(f'Up to date, checked at {self.get_checked_time()}')

    def show_update(self, release):
        # a notice already updating stays as it is
        if self.updatebox.IsShown() and self.updatebox.state == 'busy':
            return
        self.release = release
        self.updatebox.show_release(release)
        if not self.updatebox.IsShown():
            self.updatebox.Show()
            self.Layout()
        if (self.tray is not None and self.settingsbox.tray_notice.GetValue()
                and not self.tray.is_window_shown()):
            self.tray.ShowBalloon(f'{APP_NAME} {release["version"]}',
                                  'A new version is available', 10000, wx.ICON_INFORMATION)

    def hide_update(self):
        self.updatebox.Hide()
        self.Layout()

    def on_update_action(self, key):
        release = self.release
        if key == 'skip':
            self.updater.skipped = release['version']
            self.store_settings()
            self.settingsbox.check_now.set_description(f'{release["version"]} skipped')
            self.hide_update()
        elif key == 'later':
            self.hide_update()
        elif key == 'cancel':
            self.updater.cancel()
        elif release['kind'] == 'page':
            # explorer hands the link to the shell, as the About card does
            subprocess.Popen(['explorer', release['page']])
            self.hide_update()
        else:
            if release['kind'] == 'installer':
                self.updatebox.set_busy('Downloading 0%', 0.0)
            else:
                self.updatebox.set_busy('Updating…')
            self.updater.update(release, self.on_update_progress, self.on_update_done)

    def on_update_progress(self, ratio):
        if not self or self.updatebox.state != 'busy':
            return
        message = f'Downloading {int(ratio * 100)}%'
        if message != self.updatebox.message:
            self.updatebox.set_busy(message, ratio)

    def on_update_done(self, error):
        if not self:
            return
        if error is not None:
            self.updatebox.set_failed(error)
            return
        if self.release['kind'] == 'git':
            try:
                restart_source()
            except OSError:
                self.updatebox.set_failed('Updated, start the app again to use it')
                return
        # the installer replaces the app's files once it is gone
        self.quit()

    def on_disks(self, found):
        self.resourcebox.set_disk_names(found)
        self.sampler.sampler.sensors.set_disks(found)

    def on_sample(self, data):
        if self:
            self.resourcebox.set_data(data)
            self.hardwarebox.set_clock(data.get('clock'))

    def on_processes(self, rows, now):
        if self:
            self.processbox.set_rows(rows, now)

    def on_size(self, event):
        self.sidemenu.place(TitleBar.HEIGHT)
        event.Skip()

    def store_settings(self):
        if not self.started:
            return
        settings = self.settingsbox.get_values()
        settings.update({
            'rect': self.stored_rect,
            'folded_panels': sorted(self.folds),
            'processes': self.processbox.get_state(),
            'update_checked_at': self.updater.checked_at,
            'update_skipped': self.updater.skipped,
            **self.monitorspage.get_state(),
        })
        save_settings(settings)

    def on_close(self, event):
        self.resourcebox.energy.save()
        values = self.settingsbox.get_values()
        if (self.tray is not None and values['close_to_tray'] and not self.quitting
                and event.CanVeto()):
            event.Veto()
            self.hide_window()
            return
        self.sampler.running = False
        self.header_timer.Stop()
        self.updater.cancel()
        # the WSL helpers would keep their distros awake
        self.processbox.close()
        self.wslbox.close()
        self.monitorspage.close()
        # the drawer's capture and slide timer crash a closing frame (0xc0000374)
        self.sidemenu.close()
        self.sidemenu.timer.Stop()
        if self.restore_bounds is not None:
            self.stored_rect = list(self.restore_bounds)
        elif self.IsIconized() is False and self.IsMaximized() is False:
            self.stored_rect = list(self.GetRect())
        self.store_settings()
        # a live tray icon keeps the app running after the frame is gone
        if self.tray is not None:
            self.remove_tray()
        event.Skip()


def launch_mainapp():
    app = wx.App(False)
    frame = MainFrame()
    frame.Show()
    apply_titlebar_theme(frame, THEMES[frame.theme_name])
    app.MainLoop()
