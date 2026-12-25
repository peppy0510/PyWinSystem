# encoding: utf-8


'''
author: Taehong Kim
email: peppy0510@hotmail.com
'''


import math
import re
import time
import wx

from hovertip import hide_hover_tip
from hovertip import show_hover_tip
from utilities import BAND_INSET
from utilities import BUTTON_FONT
from utilities import BUTTON_GAP
from utilities import BUTTON_HEIGHT
from utilities import BUTTON_PAD
from utilities import CARD_HEIGHT
from utilities import CHIP_FONT
from utilities import CHIP_PAD
from utilities import Canvas
from utilities import HEADER_BAND
from utilities import PANEL_GAP
from utilities import PANEL_MARGIN
from utilities import PANEL_PAD
from utilities import PANEL_RADIUS
from utilities import ROUND_SIZE
from utilities import apply_clip_siblings
from utilities import draw_chevron
from utilities import draw_frame
from utilities import draw_text_in
from utilities import fill_rect
from utilities import fill_rounded
from utilities import get_font
from utilities import get_ink
from utilities import get_ink_span
from utilities import get_text_top
from utilities import get_text_width
from utilities import shade


COPIED = 'Copied'
COPIED_MS = 1500


class Pressable(Canvas):

    def __init__(self, parent, theme, on_click):
        super().__init__(parent, theme)
        self.on_click = on_click
        self.hovered = False
        self.pressed = False
        self.holding = False
        self.up_position = wx.Point(-1, -1)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_down)
        self.Bind(wx.EVT_LEFT_DCLICK, self.on_dclick)
        self.Bind(wx.EVT_LEFT_UP, self.on_up)
        self.Bind(wx.EVT_MOTION, self.on_track)
        self.Bind(wx.EVT_ENTER_WINDOW, self.on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self.on_leave)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self.on_lost)

    def get_hit(self):
        return None

    def hits(self, position):
        rect = self.get_hit()
        return rect is None or rect.Contains(position)

    def set_hovered(self, hovered):
        if hovered != self.hovered:
            self.hovered = hovered
            self.update_cursor()
            self.Refresh()

    def update_cursor(self):
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND if self.hovered else wx.CURSOR_ARROW))

    def on_track(self, event):
        inside = self.hits(event.GetPosition())
        self.set_hovered(inside)
        if self.holding and inside != self.pressed:
            self.pressed = inside
            self.Refresh()
        event.Skip()

    def on_down(self, event):
        if not self.hits(event.GetPosition()):
            event.Skip()
            return
        self.holding = True
        self.pressed = True
        if not self.HasCapture():
            self.CaptureMouse()
        self.Refresh()

    # wx turns a quick second press into a double click
    def on_dclick(self, event):
        self.on_down(event)

    def on_up(self, event):
        if self.HasCapture():
            self.ReleaseMouse()
        self.up_position = event.GetPosition()
        clicked = self.holding and self.hits(self.up_position)
        self.holding = False
        self.pressed = False
        self.Refresh()
        if clicked and self.on_click:
            self.on_click()

    def on_lost(self, event):
        self.holding = False
        self.pressed = False
        self.Refresh()

    def on_enter(self, event):
        self.set_hovered(self.hits(event.GetPosition()))

    def on_leave(self, event):
        if self.holding:
            if self.pressed:
                self.pressed = False
                self.Refresh()
            self.set_hovered(False)
            return
        self.set_hovered(False)


class RoundButton(Pressable):

    TONES = {
        'plain': ('control', 'text'),
        'primary': ('accent', '#ffffff'),
        'ghost': (None, 'dim'),
    }

    CORNER = 9

    def __init__(self, parent, theme, icon, on_click, tone='plain', size=ROUND_SIZE,
                 square=False, backdrop=None):
        super().__init__(parent, theme, on_click)
        self.icon = icon
        self.tone = tone
        self.square = square
        self.backdrop = backdrop
        self.SetMinSize(wx.Size(size, size))

    def set_backdrop(self, colour):
        self.backdrop = colour
        self.Refresh()

    def set_icon(self, icon):
        if icon != self.icon:
            self.icon = icon
            self.Refresh()

    def set_tone(self, tone):
        if tone != self.tone:
            self.tone = tone
            self.Refresh()

    def draw(self, gc, width, height):
        theme = self.theme
        radius = min(width, height) / 2 - 1
        cx, cy = width / 2, height / 2

        key, mark = self.TONES[self.tone]
        if self.backdrop is not None:
            gc.SetPen(wx.TRANSPARENT_PEN)
            gc.SetBrush(wx.Brush(wx.Colour(self.backdrop)))
            gc.DrawRectangle(0, 0, width, height)
        else:
            self.draw_backdrop(gc)
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(self.get_fill(key)))
        if self.square:
            fill_rounded(gc, self.get_fill(key), cx - radius, cy - radius,
                         radius * 2, radius * 2, self.CORNER)
        else:
            gc.DrawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        self.draw_icon(gc, cx, cy, radius, wx.Colour(theme.get(mark, mark)))

    def get_fill(self, key):
        if key is None:
            grey = wx.Colour(self.theme['tick'])
            alpha = 96 if self.pressed else 64 if self.hovered else 0
            return wx.Colour(grey.Red(), grey.Green(), grey.Blue(), alpha)

        fill = self.theme[key]
        if self.pressed:
            fill = shade(fill, 0.85)
        elif self.hovered:
            fill = shade(fill, 1.16)
        return wx.Colour(fill)

    def draw_icon(self, gc, cx, cy, radius, colour):
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(colour))

        if self.icon == 'play':
            path = gc.CreatePath()
            path.MoveToPoint(cx - radius * 0.19, cy - radius * 0.40)
            path.AddLineToPoint(cx + radius * 0.44, cy)
            path.AddLineToPoint(cx - radius * 0.19, cy + radius * 0.40)
            path.CloseSubpath()
            gc.FillPath(path)

        elif self.icon == 'pause':
            for sign in (-1, 1):
                gc.DrawRectangle(cx + sign * radius * 0.24 - radius * 0.08,
                                 cy - radius * 0.38, radius * 0.16, radius * 0.76)

        elif self.icon == 'flag':
            gc.SetPen(wx.Pen(colour, max(2, int(radius * 0.11))))
            gc.StrokeLine(cx - radius * 0.28, cy - radius * 0.44,
                          cx - radius * 0.28, cy + radius * 0.46)
            gc.SetPen(wx.TRANSPARENT_PEN)
            path = gc.CreatePath()
            path.MoveToPoint(cx - radius * 0.28, cy - radius * 0.40)
            path.AddLineToPoint(cx + radius * 0.40, cy - radius * 0.14)
            path.AddLineToPoint(cx - radius * 0.28, cy + radius * 0.12)
            path.CloseSubpath()
            gc.FillPath(path)

        elif self.icon in ('plus', 'minus'):
            cy -= 1
            arm = radius * 0.44
            gc.SetPen(wx.Pen(colour, max(1, round(radius * 0.13))))
            gc.StrokeLine(cx - arm, cy, cx + arm, cy)
            if self.icon == 'plus':
                gc.StrokeLine(cx, cy - arm, cx, cy + arm)
            gc.SetPen(wx.TRANSPARENT_PEN)

        elif self.icon == 'pencil':
            length = radius * 0.60
            half = radius * 0.15
            neck = radius * 0.26
            dx, dy = math.cos(math.radians(-45)), math.sin(math.radians(-45))
            px, py = -dy, dx
            tip = (cx - dx * length, cy - dy * length)
            end = (cx + dx * length, cy + dy * length)

            path = gc.CreatePath()
            path.MoveToPoint(tip[0], tip[1])
            path.AddLineToPoint(tip[0] + dx * neck + px * half,
                                tip[1] + dy * neck + py * half)
            path.AddLineToPoint(end[0] + px * half, end[1] + py * half)
            path.AddLineToPoint(end[0] - px * half, end[1] - py * half)
            path.AddLineToPoint(tip[0] + dx * neck - px * half,
                                tip[1] + dy * neck - py * half)
            path.CloseSubpath()
            gc.FillPath(path)

        elif self.icon == 'back':
            gc.SetPen(wx.Pen(colour, max(2, int(radius * 0.12))))
            gc.StrokeLine(cx - radius * 0.36, cy, cx + radius * 0.38, cy)
            gc.SetPen(wx.TRANSPARENT_PEN)
            path = gc.CreatePath()
            path.MoveToPoint(cx - radius * 0.44, cy)
            path.AddLineToPoint(cx - radius * 0.06, cy - radius * 0.28)
            path.AddLineToPoint(cx - radius * 0.06, cy + radius * 0.28)
            path.CloseSubpath()
            gc.FillPath(path)

        elif self.icon == 'reset':
            self.draw_reset(gc, cx, cy, radius, colour)

    def draw_reset(self, gc, cx, cy, radius, colour):
        ring = radius * 0.40
        path = gc.CreatePath()
        path.AddArc(cx, cy, ring, math.radians(300), math.radians(240), True)
        gc.SetBrush(wx.TRANSPARENT_BRUSH)
        gc.SetPen(wx.Pen(colour, max(2, int(radius * 0.12))))
        gc.StrokePath(path)

        angle = math.radians(300)
        x, y = cx + ring * math.cos(angle), cy + ring * math.sin(angle)
        dx, dy = math.sin(angle), -math.cos(angle)
        size = radius * 0.24
        path = gc.CreatePath()
        path.MoveToPoint(x + dx * size, y + dy * size)
        path.AddLineToPoint(x - dy * size * 0.8, y + dx * size * 0.8)
        path.AddLineToPoint(x + dy * size * 0.8, y - dx * size * 0.8)
        path.CloseSubpath()
        gc.SetBrush(wx.Brush(colour))
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.FillPath(path)


def get_pen(gc, colour, width=1):
    return gc.CreatePen(wx.GraphicsPenInfo(wx.Colour(colour)).Width(width))


def get_button_width(text):
    return get_text_width(get_font(BUTTON_FONT), text) + BUTTON_PAD * 2


def get_chip_width(text):
    # from the ink, so both sides keep the same pad
    ink_left, ink_right = get_ink_span(get_font(CHIP_FONT), text)
    return ink_right - ink_left + 1 + CHIP_PAD * 2


def draw_button(gc, theme, rect, text, state='plain', tone=None, chip=False):
    if state == 'lit':
        fill, edge, colour = theme['accent'], theme['accent'], theme['on_accent']
    else:
        fill = {'down': theme['control_down'], 'hover': theme['control_hover']}.get(
            state, theme['control'])
        edge, colour = theme['edge'], theme['text']
        if tone == 'warn':
            edge = colour = theme['warn']
    # the edge as a ring of its own, the fill 1px inside it
    fill_rounded(gc, edge, rect.x, rect.y, rect.width, rect.height, PANEL_RADIUS)
    fill_rounded(gc, fill, rect.x + 1, rect.y + 1, rect.width - 2, rect.height - 2,
                 PANEL_RADIUS - 1)
    if chip:
        # the ink the width came from: one measured on the face colours can miss thin strokes
        font = get_font(CHIP_FONT)
        gc.SetFont(font, wx.Colour(colour))
        gc.DrawText(text, rect.x + CHIP_PAD - get_ink_span(font, text)[0],
                    get_text_top(font, rect.y, rect.height))
    else:
        draw_text_in(gc, text, rect, get_font(BUTTON_FONT), colour, back=fill)


def draw_row_face(gc, theme, width, height, first, last):
    fill = theme['face']
    if last:
        fill_rect(gc, fill, 0, 0, width, height, PANEL_RADIUS)
        fill_rect(gc, fill, 0, 0, width, PANEL_RADIUS)
    else:
        fill_rect(gc, fill, 0, 0, width, height)
    if not first:
        fill_rect(gc, theme['rim'], PANEL_PAD, 0, max(0, width - PANEL_PAD * 2), 1)


class PanelHeader(Pressable):

    TITLE_SIZE = 9
    CHEVRON = 10
    LEFT = 6
    SPACE = 6
    RIGHT = 8
    SUB_GAP = 8
    SUMMARY_GAP = 12

    # summary(gc, width, height) draws a folded panel's contents in place of the subtitle and
    # returns the left edge it took, or None when it drew nothing
    summary = None
    # where the title and subtitle sit when either is cut short, else None
    clipped = None

    def __init__(self, parent, theme, title, subtitle, on_toggle):
        super().__init__(parent, theme, on_toggle)
        self.title = title.upper()
        self.subtitle = subtitle
        self.folded = False
        self.edge = None
        self.update_height()

    def set_folded(self, folded):
        self.folded = folded
        self.update_height()
        self.Refresh()
        self.update_tip()

    # the native tooltip ignores the theme, so Fold and Unfold use the hover tip; a title or
    # subtitle cut short shows in full instead
    def update_tip(self, point=None):
        point = point or wx.GetMousePosition()
        position = self.ScreenToClient(point)
        if self.holding:
            hide_hover_tip(self)
        elif self.clipped and self.clipped.Contains(position):
            lines = [(self.title, 'text')]
            if self.subtitle:
                lines.append((self.subtitle, 'dim'))
            show_hover_tip(self, self.theme, lines, point)
        elif self.get_tip(position):
            show_hover_tip(self, self.theme, [(self.get_tip(position), 'text')], point)
        else:
            hide_hover_tip(self)

    # a header with more to press than its fold names only the fold
    def get_tip(self, position):
        return ('Unfold' if self.folded else 'Fold') if self.hits(position) else None

    def on_track(self, event):
        super().on_track(event)
        self.update_tip(self.ClientToScreen(event.GetPosition()))

    def on_down(self, event):
        hide_hover_tip(self)
        super().on_down(event)

    def on_leave(self, event):
        super().on_leave(event)
        hide_hover_tip(self)

    def set_subtitle(self, subtitle):
        if subtitle != self.subtitle:
            self.subtitle = subtitle
            self.Refresh()

    def update_height(self):
        self.SetMinSize(wx.Size(-1, HEADER_BAND + (0 if self.folded else 1)))

    def get_title_left(self):
        return BAND_INSET + self.LEFT + self.CHEVRON + self.SPACE

    def get_hit(self):
        width = self.GetClientSize()[0]
        right = self.get_title_left() + get_text_width(get_font(self.TITLE_SIZE, True),
                                                       self.title) + self.RIGHT
        limit = width - BAND_INSET if self.edge is None else self.edge
        return wx.Rect(BAND_INSET, BAND_INSET, max(0, min(right, limit) - BAND_INSET),
                       BUTTON_HEIGHT)

    def draw(self, gc, width, height):
        theme = self.theme
        fill_rect(gc, theme['band'], 0, 0, width, HEADER_BAND, PANEL_RADIUS)
        if not self.folded:
            fill_rect(gc, theme['band'], 0, HEADER_BAND - PANEL_RADIUS, width, PANEL_RADIUS)
            fill_rect(gc, theme['rim'], 0, HEADER_BAND, width, 1)
        fill_rect(gc, theme['accent'], 0, 6, 2, HEADER_BAND - 12, 1)

        summing = self.folded and self.summary is not None
        edge = self.summary(gc, width, HEADER_BAND) if summing else None
        self.edge = None if edge is None else edge - self.SUMMARY_GAP
        hit = self.get_hit()
        if self.pressed:
            fill_rect(gc, theme['control_down'], hit.x, hit.y, hit.width, hit.height, PANEL_RADIUS)
        elif self.hovered:
            fill_rect(gc, theme['control_hover'], hit.x, hit.y, hit.width, hit.height, PANEL_RADIUS)
        middle = HEADER_BAND / 2
        draw_chevron(gc, 'right' if self.folded else 'down',
                     BAND_INSET + self.LEFT + self.CHEVRON / 2, middle, self.CHEVRON,
                     theme['text'] if self.hovered else theme['dim'])

        font = get_font(self.TITLE_SIZE, True)
        left = self.get_title_left()
        right = width - PANEL_PAD if self.edge is None else self.edge
        gc.SetFont(font, wx.Colour(theme['text']))
        title = self.fit_text(gc, self.title, max(0, right - left))
        title_top = get_text_top(font, 0, HEADER_BAND)
        gc.DrawText(title, left, title_top)
        cut, text_right = title != self.title, left + gc.GetTextExtent(title)[0]
        # the subtitle explains the rows, so a summing header shows it only while they show
        if self.subtitle and not summing:
            sub_font = get_font(8)
            sub_left = hit.x + hit.width + self.SUB_GAP
            room = width - sub_left - PANEL_PAD
            if room > 12:
                gc.SetFont(sub_font, wx.Colour(theme['dim']))
                baseline = title_top + get_ink(font)[1]
                subtitle = self.fit_text(gc, self.subtitle, room)
                gc.DrawText(subtitle, sub_left, baseline - get_ink(sub_font)[1])
                cut = cut or subtitle != self.subtitle
                text_right = sub_left + gc.GetTextExtent(subtitle)[0]
            else:
                cut = True
        self.clipped = wx.Rect(left, 0, int(text_right - left) + 1, HEADER_BAND) if cut else None


class Panel:

    def __init__(self, parent, theme, key, title, body, folds, on_fold, subtitle='', rows=None,
                 header=None):
        self.key = key
        self.folds = folds
        self.on_fold = on_fold
        if header is None:
            header = PanelHeader(parent, theme, title, subtitle, self.toggle)
        else:
            header.on_toggle = self.toggle
        self.header = header
        self.sizer = wx.BoxSizer(wx.VERTICAL)
        self.sizer.Add(self.header, 0, wx.EXPAND)
        for item in body:
            self.sizer.Add(item, 0, wx.EXPAND)
        self.sizer.AddSpacer(PANEL_GAP)
        self.set_rows(rows if rows is not None else body)
        self.apply_fold()

    @property
    def folded(self):
        return self.key in self.folds

    def set_rows(self, rows):
        rows = list(rows)
        for index, row in enumerate(rows):
            first, last = index == 0, index == len(rows) - 1
            if getattr(row, 'first', None) != first or getattr(row, 'last', None) != last:
                row.first, row.last = first, last
                row.Refresh()

    def toggle(self):
        if self.folded:
            self.folds.discard(self.key)
        else:
            self.folds.add(self.key)
        self.apply_fold()
        if self.on_fold:
            self.on_fold()

    def apply_fold(self):
        folded = self.folded
        self.header.set_folded(folded)
        # wx.SizerItemList cannot be sliced
        for item in list(self.sizer.GetChildren())[1:-1]:
            item.Show(not folded)


class CardBase(Pressable):

    PADDING = PANEL_PAD
    LABEL_GAP = 12
    LINE_GAP = 6
    first = True
    last = True
    # where the label and description sit when either is cut short, else None
    clipped = None
    # 'value' and 'description' copy their text when clicked
    copyable = ()
    copied = None
    # with copyable text beside it, the button lights only under the pointer
    over_control = False

    def __init__(self, parent, theme, label, description, on_change=None):
        super().__init__(parent, theme, self.on_press)
        self.label = label
        self.description = description
        self.on_change = on_change
        self.copy_rects = {}
        self.SetMinSize(wx.Size(-1, CARD_HEIGHT))

    def hits(self, position):
        return super().hits(position) or self.get_copy_key(position) is not None

    def get_copy_key(self, position):
        for key, rect in self.copy_rects.items():
            if key in self.copyable and rect.Contains(position):
                return key
        return None

    def get_copy_text(self, key):
        return self.description if key == 'description' else None

    def on_press(self):
        key = self.get_copy_key(self.up_position)
        if key is None:
            self.activate()
            return
        text = self.get_copy_text(key)
        if text and text != '—' and wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(text))
            # the text stays on the clipboard after the app quits
            wx.TheClipboard.Flush()
            wx.TheClipboard.Close()
            self.copied = key
            wx.CallLater(COPIED_MS, self.clear_copied, key)
            self.Refresh()

    def clear_copied(self, key):
        if self and self.copied == key:
            self.copied = None
            self.Refresh()

    def get_shown(self, key, text):
        return COPIED if self.copied == key else text

    # Copied looks the same wherever it shows: the description's small dim type
    def draw_copied(self, gc, right, height):
        font = get_font(8)
        gc.SetFont(font, wx.Colour(self.theme['dim']))
        width = get_text_width(font, COPIED)
        gc.DrawText(COPIED, right - width, get_text_top(font, 0, height))
        return width

    def on_track(self, event):
        if self.copyable:
            over = self.is_over_control(event.GetPosition())
            if over != self.over_control:
                self.over_control = over
                self.Refresh()
        super().on_track(event)
        self.update_label_tip(self.ClientToScreen(event.GetPosition()))

    def is_over_control(self, position):
        rect = self.get_hit()
        return rect is not None and rect.Contains(position)

    def on_leave(self, event):
        super().on_leave(event)
        hide_hover_tip(self)

    # the full label for a pointer resting on a cut-short one; subclasses with their own
    # readouts call this where they would hide the tip
    def update_label_tip(self, point=None):
        if point is None:
            point = wx.GetMousePosition()
            if wx.FindWindowAtPoint(point) is not self:
                hide_hover_tip(self)
                return
        if not self.clipped or not self.clipped.Contains(self.ScreenToClient(point)):
            hide_hover_tip(self)
            return
        lines = [(self.label, 'text')]
        if self.description:
            lines.append((self.description, 'dim'))
        show_hover_tip(self, self.theme, lines, point)

    def activate(self):
        pass

    def notify(self):
        self.Refresh()
        if self.on_change:
            self.on_change()

    def get_control_rect(self, width, height):
        return wx.Rect()

    def get_button_rect(self, width, height, button_width):
        return wx.Rect(width - self.PADDING - button_width, (height - BUTTON_HEIGHT) // 2,
                       button_width, BUTTON_HEIGHT)

    def get_hit(self):
        width, height = self.GetClientSize()
        return self.get_control_rect(width, height)

    def draw(self, gc, width, height):
        theme = self.theme
        draw_row_face(gc, theme, width, height, self.first, self.last)
        self.copy_rects = {}
        label_right = self.draw_control(gc, width, height) - self.LABEL_GAP
        self.draw_label(gc, self.get_label_band(width, height),
                        max(0, label_right - self.PADDING))

    # the height the label and description centre in; a card with rows below narrows it
    def get_label_band(self, width, height):
        return height

    def draw_label(self, gc, height, limit):
        theme = self.theme
        title_font, note_font = get_font(10), get_font(8)
        title_ink, note_ink = get_ink(title_font), get_ink(note_font)
        title_height = title_ink[1] - title_ink[0] + 1
        note_height = note_ink[1] - note_ink[0] + 1
        if self.description:
            block = title_height + self.LINE_GAP + note_height
        else:
            block = title_height
        top = (height - block) // 2
        gc.SetFont(title_font, wx.Colour(theme['text']))
        label = self.fit_text(gc, self.label, limit)
        gc.DrawText(label, self.PADDING, top - title_ink[0])
        cut = label != self.label
        if self.description:
            gc.SetFont(note_font, wx.Colour(theme['dim']))
            description = self.fit_text(gc, self.description, limit)
            note_top = top + title_height + self.LINE_GAP
            gc.DrawText(self.get_shown('description', description), self.PADDING,
                        note_top - note_ink[0])
            cut = cut or description != self.description
            self.copy_rects['description'] = wx.Rect(
                self.PADDING, note_top - 3, int(gc.GetTextExtent(description)[0]) + 1,
                note_height + 6)
        self.clipped = wx.Rect(self.PADDING, top - 4, int(limit), block + 8) if cut else None

    def get_state(self):
        if self.copyable and not self.is_over_control(
                self.ScreenToClient(wx.GetMousePosition())):
            return 'plain'
        if self.pressed:
            return 'down'
        return 'hover' if self.hovered else 'plain'

    def draw_control(self, gc, width, height):
        return width - self.PADDING


class SettingCard(CardBase):

    SWITCH_WIDTH = 48

    value = False

    def GetValue(self):
        return self.value

    def SetValue(self, value):
        self.value = bool(value)
        self.Refresh()

    def activate(self):
        self.value = not self.value
        self.notify()

    def get_control_rect(self, width, height):
        return self.get_button_rect(width, height, self.SWITCH_WIDTH)

    def draw_control(self, gc, width, height):
        rect = self.get_control_rect(width, height)
        state = 'lit' if self.value else self.get_state()
        if self.value and self.pressed:
            state = 'down'
        draw_button(gc, self.theme, rect, 'ON' if self.value else 'OFF', state)
        return rect.x


class LayoutCard(SettingCard):

    GRIP = 14
    DRAG_SLOP = 4

    def __init__(self, parent, theme, label, description, on_change=None, on_drag=None):
        super().__init__(parent, theme, label, description, on_change)
        self.on_drag = on_drag
        self.press_y = None
        self.dragging = False
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.update_cursor()

    def update_cursor(self):
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND if self.hovered and not self.dragging
                                 else wx.CURSOR_SIZENS))

    def get_screen_y(self, event):
        return self.ClientToScreen(event.GetPosition()).y

    def on_down(self, event):
        self.press_y = self.get_screen_y(event)
        super().on_down(event)
        if not self.HasCapture():
            self.CaptureMouse()

    def on_motion(self, event):
        if self.press_y is not None and event.LeftIsDown():
            y = self.get_screen_y(event)
            if not self.dragging and abs(y - self.press_y) >= self.DRAG_SLOP:
                self.dragging = True
                self.holding = False
                self.pressed = False
                self.update_cursor()
                self.Refresh()
                if self.on_drag:
                    self.on_drag(self, 'start', self.press_y)
            if self.dragging:
                if self.on_drag:
                    self.on_drag(self, 'move', y)
                return
        event.Skip()

    def on_up(self, event):
        self.press_y = None
        if self.dragging:
            if self.HasCapture():
                self.ReleaseMouse()
            self.finish_drag(self.get_screen_y(event))
            return
        super().on_up(event)

    def on_lost(self, event):
        self.press_y = None
        super().on_lost(event)
        if self.dragging:
            self.finish_drag(wx.GetMousePosition().y)

    def finish_drag(self, y):
        self.dragging = False
        self.pressed = False
        self.update_cursor()
        self.Refresh()
        if self.on_drag:
            self.on_drag(self, 'drop', y)

    def draw(self, gc, width, height):
        super().draw(gc, width, height)
        if self.dragging:
            draw_frame(gc, self.theme['accent'], 0, 0, width, height)

    def draw_control(self, gc, width, height):
        theme = self.theme
        left = super().draw_control(gc, width, height)
        grip_left = left - BUTTON_GAP * 3 - self.GRIP
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(wx.Colour(theme['dim'])))
        cy = height // 2
        for column in (0, 6):
            for row in (-5, 0, 5):
                gc.DrawEllipse(grip_left + 4 + column - 1.25, cy + row - 1.25, 2.5, 2.5)
        return grip_left


class ChoiceCard(CardBase):

    marked = -1
    down_index = -1
    # below this much room for the label, the buttons wrap into a grid at the right,
    # beside the label, or keep to one row and shrink to their captions
    LABEL_ROOM = 140

    def __init__(self, parent, theme, label, description, options, on_change=None,
                 tips=None, wraps=True):
        super().__init__(parent, theme, label, description, on_change)
        self.options = options
        self.value = options[0][0]
        # tips: {value: [(text, ink)]}, or a function of the value when the text can change
        # while the app runs
        self.tips = tips or {}
        self.wraps = wraps
        self.widths = [get_button_width(name) for _, name in options]
        self.segment = max(self.widths)
        self.Bind(wx.EVT_SIZE, self.on_size)

    def set_options(self, options, value):
        self.options = options
        self.widths = [get_button_width(name) for _, name in options]
        self.segment = max(self.widths)
        self.value = value if value in [option[0] for option in options] else options[0][0]
        self.marked = -1
        self.SetMinSize(wx.Size(-1, self.get_needed_height(self.GetClientSize()[0])))
        self.relayout()
        self.Refresh()

    def update_label_tip(self, point=None):
        if 0 <= self.marked < len(self.options):
            value = self.options[self.marked][0]
            lines = self.tips(value) if callable(self.tips) else self.tips.get(value)
            if lines:
                show_hover_tip(self, self.theme, lines, point)
                return
        super().update_label_tip(point)

    def get_columns(self, width):
        # None while the buttons keep to one row beside the label
        count = len(self.options)
        room = width - self.PADDING * 2 - self.LABEL_ROOM - self.LABEL_GAP
        if not self.wraps or self.segment * count + BUTTON_GAP * (count - 1) <= room:
            return None
        widest = max(1, min(count, (room + BUTTON_GAP) // (self.segment + BUTTON_GAP)))
        # rows of even length: four buttons in three columns become two and two
        rows = -(-count // widest)
        return -(-count // rows)

    def get_widths(self, width):
        # of the one row: even, until a row that may not wrap runs short of room
        count = len(self.options)
        room = width - self.PADDING * 2 - self.LABEL_ROOM - self.LABEL_GAP
        if self.wraps or self.segment * count + BUTTON_GAP * (count - 1) <= room:
            return [self.segment] * count
        return self.widths

    def get_rows(self, width):
        columns = self.get_columns(width)
        return 1 if columns is None else -(-len(self.options) // columns)

    def get_needed_height(self, width):
        rows = self.get_rows(width)
        # the card keeps its own margin above and below the stacked rows
        return max(CARD_HEIGHT, rows * BUTTON_HEIGHT + (rows - 1) * BUTTON_GAP
                   + CARD_HEIGHT - BUTTON_HEIGHT)

    def on_size(self, event):
        event.Skip()
        needed = self.get_needed_height(event.GetSize()[0])
        if needed != self.GetMinSize()[1]:
            self.SetMinSize(wx.Size(-1, needed))
            wx.CallAfter(self.relayout)

    def relayout(self):
        if not self:
            return
        parent = self.GetParent()
        while parent and not isinstance(parent, ScrollArea):
            parent = parent.GetParent()
        if parent:
            parent.relayout_panels()

    def GetValue(self):
        return self.value

    def SetValue(self, value):
        if value in [option[0] for option in self.options]:
            self.value = value
            self.Refresh()

    def get_cell(self, index, width, height):
        count = len(self.options)
        columns = self.get_columns(width)
        if columns is not None:
            # a grid beside the label, each row at the right edge like the row it wraps from
            row, column = divmod(index, columns)
            in_row = min(columns, count - row * columns)
            rows = self.get_rows(width)
            top = (height - rows * BUTTON_HEIGHT - (rows - 1) * BUTTON_GAP) // 2
            left = width - self.PADDING - self.segment * in_row - BUTTON_GAP * (in_row - 1)
            return wx.Rect(left + (self.segment + BUTTON_GAP) * column,
                           top + (BUTTON_HEIGHT + BUTTON_GAP) * row,
                           self.segment, BUTTON_HEIGHT)
        widths = self.get_widths(width)
        left = width - self.PADDING - sum(widths) - BUTTON_GAP * (count - 1)
        return wx.Rect(left + sum(widths[:index]) + BUTTON_GAP * index,
                       (height - BUTTON_HEIGHT) // 2, widths[index], BUTTON_HEIGHT)

    def get_index(self, position):
        width, height = self.GetClientSize()
        for index in range(len(self.options)):
            if self.get_cell(index, width, height).Contains(position):
                return index
        return -1

    def hits(self, position):
        return self.get_index(position) >= 0

    def on_track(self, event):
        index = self.get_index(event.GetPosition())
        if index != self.marked:
            self.marked = index
            self.Refresh()
        super().on_track(event)

    def on_down(self, event):
        self.down_index = self.get_index(event.GetPosition())
        super().on_down(event)

    def on_leave(self, event):
        if self.marked != -1:
            self.marked = -1
            self.Refresh()
        super().on_leave(event)

    def activate(self):
        index = self.get_index(self.up_position)
        if index < 0 or index != self.down_index or self.options[index][0] == self.value:
            return
        self.value = self.options[index][0]
        self.notify()

    def draw_control(self, gc, width, height):
        for index, (value, name) in enumerate(self.options):
            if value == self.value:
                state = 'lit'
            elif self.pressed and index == self.down_index and index == self.marked:
                state = 'down'
            elif index == self.marked:
                state = 'hover'
            else:
                state = 'plain'
            draw_button(gc, self.theme, self.get_cell(index, width, height), name, state)
        columns = self.get_columns(width)
        if columns is not None:
            # the label ends where the widest row begins
            return width - self.PADDING - self.segment * columns - BUTTON_GAP * (columns - 1)
        return self.get_cell(0, width, height).x


NUMBER = re.compile(r'[-+]?\d+(?:\.\d+)?')
NUMBER_KEYS = '0123456789-+.,'
ENTRY_LIMIT = 12
SELECTION_ALPHA = 90


def parse_number(text):
    found = NUMBER.search((text or '').replace(',', ''))
    return float(found.group(0)) if found else None


def put_clipboard(text):
    if wx.TheClipboard.Open():
        wx.TheClipboard.SetData(wx.TextDataObject(text))
        wx.TheClipboard.Close()


def read_clipboard():
    data = wx.TextDataObject()
    if not wx.TheClipboard.Open():
        return ''
    try:
        return data.GetText() if wx.TheClipboard.GetData(data) else ''
    finally:
        wx.TheClipboard.Close()


class NumberEntry:
    # the card draws the number it edits; a native field on top drew it with GDI over the
    # card's GDI+, so the digits changed face as editing started

    POLL_MS = 40
    entry = None
    entry_geometry = (0, [])

    def bind_entry(self):
        # without WANTS_CHARS the parents' dialog navigation takes Enter, Tab and the arrows
        self.SetWindowStyleFlag(self.GetWindowStyleFlag() | wx.WANTS_CHARS)
        self.entry_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_entry_poll, self.entry_timer)
        self.Bind(wx.EVT_KEY_DOWN, self.on_entry_key)
        self.Bind(wx.EVT_CHAR, self.on_entry_char)
        self.Bind(wx.EVT_KILL_FOCUS, self.on_entry_blur)
        self.Bind(wx.EVT_WINDOW_DESTROY, self.on_entry_destroy)

    def on_entry_destroy(self, event):
        # a poll after the window is gone crashes the app (0xc0000374)
        self.entry_timer.Stop()
        event.Skip()

    def start_entry(self, text):
        self.entry = {'text': text, 'caret': len(text), 'anchor': 0}
        self.entry_timer.Start(self.POLL_MS)
        self.SetFocus()
        self.Refresh()

    def end_entry(self, apply):
        entry, self.entry = self.entry, None
        if entry is None:
            return
        self.entry_timer.Stop()
        self.finish_edit(parse_number(entry['text']) if apply else None)

    def on_entry_poll(self, event):
        # the cards never hold focus for long, so a press elsewhere is watched on the buttons
        state = wx.GetMouseState()
        if ((state.LeftIsDown() or state.RightIsDown() or state.MiddleIsDown())
                and not self.GetScreenRect().Contains(wx.GetMousePosition())):
            self.end_entry(True)

    def on_entry_blur(self, event):
        self.end_entry(True)
        event.Skip()

    def get_selection(self):
        return sorted((self.entry['anchor'], self.entry['caret']))

    def select_entry(self, anchor, caret):
        self.entry['anchor'], self.entry['caret'] = anchor, caret
        self.Refresh()

    def replace_selection(self, text):
        entry = self.entry
        low, high = self.get_selection()
        typed = ''.join(char for char in text if char in NUMBER_KEYS)
        merged = entry['text'][:low] + typed + entry['text'][high:]
        if len(merged) <= ENTRY_LIMIT:
            entry['text'] = merged
            low += len(typed)
        self.select_entry(low, low)

    def on_entry_key(self, event):
        entry = self.entry
        if entry is None:
            event.Skip()
            return
        code, shift, control = event.GetKeyCode(), event.ShiftDown(), event.ControlDown()
        text, caret = entry['text'], entry['caret']
        low, high = self.get_selection()
        collapse = low < high and not shift
        moves = {wx.WXK_LEFT: low if collapse else max(0, caret - 1),
                 wx.WXK_RIGHT: high if collapse else min(len(text), caret + 1),
                 wx.WXK_HOME: 0, wx.WXK_END: len(text)}
        if code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_TAB):
            self.end_entry(True)
        elif code == wx.WXK_ESCAPE:
            self.end_entry(False)
        elif code in moves and not control:
            self.select_entry(entry['anchor'] if shift else moves[code], moves[code])
        elif code == wx.WXK_BACK:
            if low == high and low:
                self.select_entry(low - 1, low)
            self.replace_selection('')
        elif code == wx.WXK_DELETE:
            if low == high and high < len(text):
                self.select_entry(low, low + 1)
            self.replace_selection('')
        elif control and code == ord('A'):
            self.select_entry(0, len(text))
        elif control and code in (ord('C'), ord('X'), wx.WXK_INSERT):
            if low < high:
                put_clipboard(text[low:high])
                if code == ord('X'):
                    self.replace_selection('')
        elif (control and code == ord('V')) or (shift and code == wx.WXK_INSERT):
            self.replace_selection(read_clipboard())
        else:
            event.Skip()

    def on_entry_char(self, event):
        key = event.GetUnicodeKey()
        if (self.entry is None or event.ControlDown() or event.AltDown()
                or not key or chr(key) not in NUMBER_KEYS):
            event.Skip()
            return
        self.replace_selection(chr(key))

    def place_caret(self, x, extend=False):
        origin, offsets = self.entry_geometry
        index = len(offsets)
        for position, edge in enumerate(offsets):
            if x - origin < ((offsets[position - 1] if position else 0) + edge) / 2.0:
                index = position
                break
        self.select_entry(self.entry['anchor'] if extend else index, index)

    def draw_entry(self, gc, draw_text, origin, offsets, top, bottom):
        self.entry_geometry = (origin, offsets)

        def at(index):
            return origin + (offsets[index - 1] if index else 0)
        low, high = self.get_selection()
        if low < high:
            tone = wx.Colour(self.theme['accent'])
            gc.SetPen(wx.TRANSPARENT_PEN)
            gc.SetBrush(wx.Brush(wx.Colour(tone.Red(), tone.Green(), tone.Blue(),
                                           SELECTION_ALPHA)))
            gc.DrawRectangle(at(low), top, at(high) - at(low), bottom - top)
        draw_text()
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(wx.Colour(self.theme['text'])))
        gc.DrawRectangle(round(at(self.entry['caret'])), top, 1, bottom - top)


class SliderCard(NumberEntry, CardBase):

    TRACK_WIDTH = 116
    TRACK_HEIGHT = 2
    THUMB = (8, 14)
    VALUE_SIZE = 9
    # the thumb overhangs the track ends by half its width
    VALUE_GAP = 14
    FINE = 10.0

    def __init__(self, parent, theme, label, description, bounds, on_change=None, default=None):
        super().__init__(parent, theme, label, description, on_change)
        self.low, self.high, self.step, self.digits = bounds
        self.default = default
        self.value = self.low
        self.dragging = False
        self.grab = None
        self.value_width = get_text_width(get_font(self.VALUE_SIZE), '00000')
        self.bind_entry()

    def format(self, value):
        if self.digits == 0:
            return str(int(round(value)))
        return f'{value:.{self.digits}f}'

    def GetValue(self):
        if self.digits == 0:
            return int(round(self.value))
        return round(self.value, self.digits)

    def SetValue(self, value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return
        self.value = min(self.high, max(self.low, value))
        self.Refresh()

    def get_track_left(self, width):
        return width - self.PADDING - self.value_width - self.VALUE_GAP - self.TRACK_WIDTH

    def get_knob_x(self, width):
        span = (self.value - self.low) / float(self.high - self.low)
        return self.get_track_left(width) + self.TRACK_WIDTH * span

    def get_control_rect(self, width, height):
        thumb = self.THUMB[0]
        return wx.Rect(self.get_track_left(width) - thumb, (height - BUTTON_HEIGHT) // 2,
                       self.TRACK_WIDTH + thumb * 2, BUTTON_HEIGHT)

    def update_cursor(self):
        self.SetCursor(wx.Cursor(wx.CURSOR_SIZEWE if self.hovered or self.dragging
                                 else wx.CURSOR_ARROW))

    def get_value_rect(self, width, height):
        return wx.Rect(width - self.PADDING - self.value_width - 10,
                       (height - BUTTON_HEIGHT) // 2, self.value_width + 10, BUTTON_HEIGHT)

    def edit(self):
        if self.entry is None:
            self.start_entry(self.format(self.value))

    def finish_edit(self, value):
        if value is not None:
            self.put(value)
        self.Refresh()

    def put(self, value):
        stepped = self.low + round((value - self.low) / self.step) * self.step
        value = min(self.high, max(self.low, stepped))
        if self.digits:
            value = round(value, self.digits)
        if value != self.value:
            self.value = value
            self.notify()
        else:
            self.Refresh()

    def on_down(self, event):
        position = event.GetPosition()
        over = self.get_value_rect(*self.GetClientSize()).Contains(position)
        if self.entry is not None:
            if over:
                self.place_caret(position.x, event.ShiftDown())
                return
            self.end_entry(True)
        if over:
            self.edit()
            return
        if not self.hits(position):
            event.Skip()
            return
        width = self.GetClientSize()[0]
        knob = self.get_knob_x(width)
        if abs(position.x - knob) > self.THUMB[0] / 2 + 2:
            ratio = (position.x - self.get_track_left(width)) / float(self.TRACK_WIDTH)
            self.put(self.low + min(1.0, max(0.0, ratio)) * (self.high - self.low))
        self.grab = (position.x, self.value, event.ShiftDown())
        self.dragging = True
        self.pressed = True
        if not self.HasCapture():
            self.CaptureMouse()
        self.update_cursor()
        self.Refresh()

    def on_track(self, event):
        if self.dragging and self.grab:
            x, value, fine = self.grab
            shift = event.ShiftDown()
            if shift != fine:
                self.grab = (event.GetPosition().x, self.value, shift)
                return
            per_pixel = (self.high - self.low) / float(self.TRACK_WIDTH)
            if shift:
                per_pixel /= self.FINE
            self.put(value + (event.GetPosition().x - x) * per_pixel)
            return
        super().on_track(event)
        if self.get_value_rect(*self.GetClientSize()).Contains(event.GetPosition()):
            self.SetCursor(wx.Cursor(wx.CURSOR_IBEAM))
        else:
            self.update_cursor()

    def on_up(self, event):
        self.release()
        self.set_hovered(self.hits(event.GetPosition()))

    def on_dclick(self, event):
        if self.get_value_rect(*self.GetClientSize()).Contains(event.GetPosition()):
            if self.entry is not None:
                self.select_entry(0, len(self.entry['text']))
            return
        if not self.hits(event.GetPosition()):
            event.Skip()
            return
        self.release()
        if self.default is not None:
            self.put(self.default)

    def on_lost(self, event):
        self.dragging = False
        self.pressed = False
        self.grab = None
        self.update_cursor()
        self.Refresh()

    def on_leave(self, event):
        if not self.dragging:
            super().on_leave(event)

    def release(self):
        if self.HasCapture():
            self.ReleaseMouse()
        self.dragging = False
        self.pressed = False
        self.grab = None
        self.update_cursor()
        self.Refresh()

    def draw_control(self, gc, width, height):
        theme = self.theme
        left = self.get_track_left(width)
        middle = height // 2
        knob_x = round(self.get_knob_x(width))

        font = get_font(self.VALUE_SIZE)
        value_rect = wx.Rect(width - self.PADDING - self.value_width, 0, self.value_width, height)
        if self.entry is None:
            draw_text_in(gc, self.format(self.value), value_rect, font, theme['text'],
                         align='right')
        else:
            text = self.entry['text']
            # the same right edge draw_text_in gives the ink
            origin = value_rect.x + value_rect.width - 1 - (get_ink_span(font, text)[1]
                                                            if text else 0)
            gc.SetFont(font, wx.Colour(theme['text']))
            offsets = gc.GetPartialTextExtents(text) if text else []
            top = get_text_top(font, 0, height)
            ink_top, ink_bottom = get_ink(font)
            self.draw_entry(gc, lambda: draw_text_in(gc, text, value_rect, font, theme['text'],
                                                     align='right'),
                            origin, offsets, top + ink_top - 2, top + ink_bottom + 3)

        top = middle - self.TRACK_HEIGHT // 2
        fill_rect(gc, theme['track'], left, top, self.TRACK_WIDTH, self.TRACK_HEIGHT, 1)
        if knob_x > left:
            fill_rect(gc, theme['accent'], left, top, knob_x - left, self.TRACK_HEIGHT, 1)

        thumb_width, thumb_height = self.THUMB
        lit = self.hovered or self.dragging
        fill_rect(gc, theme['thumb_hover'] if lit else theme['thumb'],
                  knob_x - thumb_width // 2, middle - thumb_height // 2,
                  thumb_width, thumb_height, 1.5)
        fill_rect(gc, theme['thumb_line'], knob_x, middle - thumb_height // 2 + 2,
                  1, thumb_height - 4)
        return left - thumb_width // 2


class ChipGrid(Pressable):

    PADDING = PANEL_PAD

    marked = -1
    down_index = -1
    first = True
    last = True

    def __init__(self, parent, theme, options, on_change=None, on_layout=None):
        super().__init__(parent, theme, self.choose)
        self.on_change = on_change
        self.on_layout = on_layout
        self.value = ''
        self.chip = 44
        self.set_options(options)
        self.Bind(wx.EVT_SIZE, self.on_size)

    def set_options(self, options):
        self.options = list(options)
        self.chip = max([get_button_width(name) for name in self.options] or [44])
        self.relayout()

    def GetValue(self):
        return self.value

    def SetValue(self, value):
        self.value = value
        self.Refresh()

    def get_columns(self, width):
        usable = width - self.PADDING * 2 + BUTTON_GAP
        return max(1, int(usable // (self.chip + BUTTON_GAP)))

    def get_rows(self, width):
        columns = self.get_columns(width)
        return max(1, (len(self.options) + columns - 1) // columns)

    def get_height(self, width):
        rows = self.get_rows(width)
        return self.PADDING * 2 + rows * BUTTON_HEIGHT + (rows - 1) * BUTTON_GAP

    def relayout(self):
        width = self.GetClientSize()[0]
        if width <= 0:
            return
        height = self.get_height(width)
        if height != self.GetMinSize()[1]:
            self.SetMinSize(wx.Size(-1, height))
            self.GetParent().Layout()
            if self.on_layout:
                self.on_layout()
        self.Refresh()

    def on_size(self, event):
        self.relayout()
        event.Skip()

    def get_chip_rect(self, index, width):
        columns = self.get_columns(width)
        row, column = divmod(index, columns)
        return wx.Rect(self.PADDING + column * (self.chip + BUTTON_GAP),
                       self.PADDING + row * (BUTTON_HEIGHT + BUTTON_GAP),
                       self.chip, BUTTON_HEIGHT)

    def hit_test(self, position):
        width = self.GetClientSize()[0]
        for index in range(len(self.options)):
            if self.get_chip_rect(index, width).Contains(position):
                return index
        return -1

    def hits(self, position):
        return self.hit_test(position) >= 0

    def on_track(self, event):
        index = self.hit_test(event.GetPosition())
        if index != self.marked:
            self.marked = index
            self.Refresh()
        super().on_track(event)

    def on_down(self, event):
        self.down_index = self.hit_test(event.GetPosition())
        super().on_down(event)

    def on_leave(self, event):
        if self.marked != -1:
            self.marked = -1
            self.Refresh()
        super().on_leave(event)

    def choose(self):
        index = self.hit_test(self.up_position)
        if index < 0 or index != self.down_index or self.options[index] == self.value:
            return
        self.value = self.options[index]
        self.Refresh()
        if self.on_change:
            self.on_change()

    def draw(self, gc, width, height):
        draw_row_face(gc, self.theme, width, height, self.first, self.last)
        for index, name in enumerate(self.options):
            if name == self.value:
                state = 'lit'
            elif self.pressed and index == self.down_index and index == self.marked:
                state = 'down'
            elif index == self.marked:
                state = 'hover'
            else:
                state = 'plain'
            draw_button(gc, self.theme, self.get_chip_rect(index, width), name, state)


class ActionCard(CardBase):

    tone = 'plain'

    def __init__(self, parent, theme, label, description, caption, on_click=None):
        super().__init__(parent, theme, label, description)
        self.action = on_click
        self.caption = None
        self.captions = [caption]
        self.set_caption(caption)

    def set_caption(self, caption):
        if caption not in self.captions:
            self.captions.append(caption)
        self.button = max(get_button_width(text) for text in self.captions)
        if caption != self.caption:
            self.caption = caption
            self.Refresh()

    def set_captions(self, *captions):
        for caption in captions:
            if caption not in self.captions:
                self.captions.append(caption)
        self.set_caption(self.caption)

    def set_description(self, description):
        if description != self.description:
            self.description = description
            self.Refresh()

    def set_tone(self, tone):
        if tone != self.tone:
            self.tone = tone
            self.Refresh()

    def activate(self):
        if self.action:
            self.action()

    def get_control_rect(self, width, height):
        return self.get_button_rect(width, height, self.button)

    def draw_control(self, gc, width, height):
        rect = self.get_control_rect(width, height)
        draw_button(gc, self.theme, rect, self.caption, self.get_state(),
                    'warn' if self.tone == 'warn' else None)
        return rect.x


class AboutCard(ActionCard):

    HEIGHT = 72
    LOGO_HEIGHT = 32
    LOGO_GAP = 12
    TEXT_GAP = 5

    def __init__(self, parent, theme, label, lines, caption, on_click, logo):
        super().__init__(parent, theme, label, '', caption, on_click)
        self.lines = lines
        width = round(logo.GetWidth() * self.LOGO_HEIGHT / logo.GetHeight())
        self.source = logo.Scale(width, self.LOGO_HEIGHT, wx.IMAGE_QUALITY_HIGH)
        self.logo = self.paint_logo()
        self.SetMinSize(wx.Size(-1, self.HEIGHT))

    def set_theme(self, theme):
        self.theme = theme
        self.logo = self.paint_logo()
        self.Refresh()

    def paint_logo(self):
        # the white half of the mark takes the text colour so it shows on light themes
        image = self.source.Copy()
        text = wx.Colour(self.theme['text'])
        data = bytearray(image.GetData())
        for index in range(0, len(data), 3):
            if data[index] == 255 and data[index + 1] == 255:
                data[index:index + 3] = bytes((text.Red(), text.Green(), text.Blue()))
        alpha = image.GetAlpha()
        # SetData drops the alpha channel
        image.SetData(bytes(data))
        image.SetAlpha(alpha)
        return image.ConvertToBitmap()

    def draw(self, gc, width, height):
        draw_row_face(gc, self.theme, width, height, self.first, self.last)
        logo_width, logo_height = self.logo.GetWidth(), self.logo.GetHeight()
        gc.DrawBitmap(self.logo, self.PADDING, (height - logo_height) // 2,
                      logo_width, logo_height)
        left = self.PADDING + logo_width + self.LOGO_GAP
        label_right = self.draw_control(gc, width, height) - self.LABEL_GAP
        self.draw_lines(gc, height, left, max(0, label_right - left))

    def draw_lines(self, gc, height, left, limit):
        theme = self.theme
        title_font, note_font = get_font(10), get_font(8)
        title_ink, note_ink = get_ink(title_font), get_ink(note_font)
        title_height = title_ink[1] - title_ink[0] + 1
        note_height = note_ink[1] - note_ink[0] + 1
        block = title_height + (self.LINE_GAP + note_height) + \
            (self.TEXT_GAP + note_height) * (len(self.lines) - 1)
        top = (height - block) // 2
        gc.SetFont(title_font, wx.Colour(theme['text']))
        gc.DrawText(self.fit_text(gc, self.label, limit), left, top - title_ink[0])
        top += title_height + self.LINE_GAP
        gc.SetFont(note_font, wx.Colour(theme['dim']))
        for line in self.lines:
            gc.DrawText(self.fit_text(gc, line, limit), left, top - note_ink[0])
            top += note_height + self.TEXT_GAP


class ScrollBar(Canvas):

    WIDTH = 4
    INSET = 2
    RADIUS = 2
    HOLD = 700
    FADE_MS = 400
    STEP = 16

    def __init__(self, parent, theme):
        super().__init__(parent, theme)
        self.fade = 0.0
        self.span = 0.0
        self.ratio = 1.0
        self.shown_at = 0.0
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_fade)
        self.Bind(wx.EVT_WINDOW_DESTROY, self.on_destroy)

    def on_destroy(self, event):
        # a beat after the window is gone crashes the app (0xc0000374)
        self.timer.Stop()
        event.Skip()

    def set_span(self, ratio, span):
        self.ratio = min(1.0, max(0.0, ratio))
        self.span = min(1.0, max(0.0, span))
        self.Refresh()

    def show(self):
        self.fade = 1.0
        self.shown_at = time.monotonic()
        if not self.timer.IsRunning():
            self.timer.Start(self.STEP)
        self.Refresh()

    def on_fade(self, event):
        elapsed = (time.monotonic() - self.shown_at) * 1000 - self.HOLD
        if elapsed <= 0:
            return
        progress = min(1.0, elapsed / self.FADE_MS)
        self.fade = (1.0 - progress) ** 2
        if progress >= 1.0:
            self.fade = 0.0
            self.timer.Stop()
        self.Refresh()

    def draw(self, gc, width, height):
        if self.fade <= 0 or self.ratio >= 1.0:
            return
        colour = wx.Colour(self.theme['rim'])
        colour = wx.Colour(colour.Red(), colour.Green(), colour.Blue(),
                           int(255 * self.fade))
        thumb = max(24, height * self.ratio)
        top = (height - thumb) * self.span
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(colour))
        gc.DrawRoundedRectangle(self.INSET, top, self.WIDTH, thumb, self.RADIUS)


class ScrollArea(wx.Panel):

    LINE = 42

    def __init__(self, parent, theme):
        super().__init__(parent)
        self.theme = theme
        self.offset = 0
        # not wx.ScrolledWindow: its native bar stays white in the dark theme
        self.content = wx.Panel(self)
        self.content.SetDoubleBuffered(True)
        self.bar = ScrollBar(self, theme)
        apply_clip_siblings(self.content)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.bind_wheel(self)

    def set_theme(self, theme):
        self.theme = theme
        self.SetBackgroundColour(wx.Colour(theme['bg']))
        self.content.SetBackgroundColour(wx.Colour(theme['bg']))
        self.bar.set_theme(theme)

    def bind_wheel(self, window):
        window.Bind(wx.EVT_MOUSEWHEEL, self.on_wheel)

    # wheel events do not bubble up to the parent in wx
    def bind_children(self):
        def walk(window):
            for child in window.GetChildren():
                if child is not self.bar:
                    self.bind_wheel(child)
                    walk(child)
        walk(self.content)

    TWO_COLUMNS = 820
    THREE_COLUMNS = 1240

    groups = None
    columns = 0
    column_gap = 0
    wide_columns = True

    def set_groups(self, top, groups, side=0, bottom=0):
        self.groups = list(groups)
        self.root = wx.BoxSizer(wx.VERTICAL)
        self.root.AddSpacer(top)
        self.row = wx.BoxSizer(wx.HORIZONTAL)
        self.root.Add(self.row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, side)
        if bottom:
            self.root.AddSpacer(bottom)
        self.content.SetSizer(self.root)
        self.columns = 0
        self.arrange()

    def set_panels(self, panels):
        self.column_gap = PANEL_GAP
        self.set_groups(PANEL_MARGIN, [panel.sizer for panel in panels], PANEL_MARGIN,
                        PANEL_MARGIN - PANEL_GAP)

    def relayout_panels(self):
        self.content.Layout()
        self.arrange(force=True)

    def set_wide(self, wide):
        if wide != self.wide_columns:
            self.wide_columns = wide
            self.arrange()

    def get_column_count(self):
        width = self.GetClientSize()[0]
        if not self.wide_columns or width < self.TWO_COLUMNS:
            return 1
        return 3 if width >= self.THREE_COLUMNS else 2

    @staticmethod
    def split_columns(heights, count):
        prefix = [0]
        for height in heights:
            prefix.append(prefix[-1] + height)
        n = len(heights)
        best = {1: prefix[:]}
        cut = {1: [0] * (n + 1)}
        for c in range(2, count + 1):
            best[c], cut[c] = [], []
            for i in range(n + 1):
                choice = min(range(i, -1, -1),
                             key=lambda j: max(best[c - 1][j], prefix[i] - prefix[j]))
                best[c].append(max(best[c - 1][choice], prefix[i] - prefix[choice]))
                cut[c].append(choice)
        starts, end = [], n
        for c in range(count, 0, -1):
            starts.insert(0, cut[c][end])
            end = cut[c][end]
        return starts

    def arrange(self, force=False):
        if not self.groups:
            return
        count = self.get_column_count()
        if count == self.columns and not force:
            return
        self.columns = count
        self.Freeze()
        try:
            self.arrange_columns(count)
        finally:
            self.Thaw()
        self.Refresh()

    def arrange_columns(self, count):
        starts = None
        for _ in range(3):
            heights = [group.CalcMin()[1] for group in self.groups]
            fresh = self.split_columns(heights, count)
            if fresh == starts:
                break
            starts = fresh
            self.fill_columns(starts, count)
            self.content.SetSize(self.GetClientSize()[0], self.content.GetSize()[1])
            self.content.Layout()
        self.fit()

    def fill_columns(self, starts, count):
        for item in list(self.row.GetChildren()):
            column = item.GetSizer()
            if column:
                for group in self.groups:
                    column.Detach(group)
        self.row.Clear(delete_windows=False)
        columns = []
        for index in range(count):
            if index and self.column_gap:
                self.row.AddSpacer(self.column_gap)
            column = wx.BoxSizer(wx.VERTICAL)
            self.row.Add(column, 1, wx.EXPAND)
            columns.append(column)
        for index, group in enumerate(self.groups):
            column = max(c for c, start in enumerate(starts) if index >= start)
            columns[column].Add(group, 0, wx.EXPAND)

    def get_extent(self):
        sizer = self.content.GetSizer()
        return sizer.GetMinSize()[1] if sizer else 0

    def get_limit(self):
        return max(0, self.get_extent() - self.GetClientSize()[1])

    def scroll_to(self, offset):
        offset = min(self.get_limit(), max(0, offset))
        if offset == self.offset:
            return False
        self.offset = offset
        self.content.SetPosition(wx.Point(0, -offset))
        return True

    def on_wheel(self, event):
        limit = self.get_limit()
        if limit <= 0:
            return
        lines = event.GetWheelRotation() / float(event.GetWheelDelta())
        self.scroll_to(self.offset - int(round(lines)) * self.LINE)
        self.update_bar()
        self.bar.show()

    def update_bar(self):
        extent, height = self.get_extent(), self.GetClientSize()[1]
        limit = self.get_limit()
        self.bar.set_span(height / float(extent) if extent else 1.0,
                          self.offset / float(limit) if limit else 0.0)

    def fit(self):
        width, height = self.GetClientSize()
        self.content.SetSize(0, -self.offset, width, max(height, self.get_extent()))
        self.scroll_to(self.offset)
        self.update_bar()

    def on_size(self, event):
        width, height = self.GetClientSize()
        bar_width = ScrollBar.WIDTH + ScrollBar.INSET * 2
        self.arrange()
        self.fit()
        self.bar.SetSize(width - bar_width, 0, bar_width, height)
        self.bar.Raise()
        event.Skip()
