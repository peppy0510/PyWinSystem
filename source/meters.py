# encoding: utf-8


'''
author: Taehong Kim
email: peppy0510@hotmail.com
'''


import collections
import re
import wx

from controls import ActionCard
from controls import COPIED
from controls import CardBase
from controls import draw_row_face
from hovertip import hide_hover_tip
from hovertip import show_hover_tip
from utilities import fill_rect
from utilities import get_font
from utilities import get_text_top
from utilities import get_text_width
from utilities import mix

SLOT_WIDTH = 200
SLOT_GAP = 14
VALUE_COLUMN = 104
MIN_LABEL = 100
# a quick answer would flip a busy caption on and off in a blink, so it waits this long
BUSY_DELAY = 400
BAR_HEIGHT = 6
BAR_RADIUS = 1
VALUE_FONT = 8.5
# a rate can switch from B/s to KB/s, so rate units sit left-aligned in a column of their own;
# a fixed unit stays put under plain right alignment
UNITS = ('B/s', 'KB/s', 'MB/s', 'GB/s', 'TB/s')
UNIT_PATTERN = '|'.join(re.escape(unit) for unit in sorted(UNITS, key=len, reverse=True))
MEASURE = re.compile(rf'^([\d.,]+)\s*({UNIT_PATTERN})$')
UNIT_GAP = 3
HIGH = 0.9

CORE_HEIGHT = 22


def format_bytes(value):
    value = float(value or 0)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if value < 1024 or unit == 'TB':
            return ('%.0f %s' if unit in ('B', 'KB') else '%.1f %s') % (value, unit)
        value /= 1024


def plural(count, word):
    return f'{count:,} {word}' + ('' if count == 1 else 's')


def get_rate_scale(peak):
    # a row keeps the unit of its graph's top, so readings change unit only when the graph
    # rescales; KB/s is the smallest
    peak = max(float(peak or 0), 1024.0)
    unit, name = 1024.0, 'KB/s'
    for bigger in ('MB/s', 'GB/s', 'TB/s'):
        if peak <= unit * 500:
            break
        unit, name = unit * 1024, bigger
    ceiling = next((unit * step for step in (1, 2, 5, 10, 20, 50, 100, 200, 500)
                    if peak <= unit * step), peak)
    return ceiling, unit, name


def format_rate(value, scale):
    ceiling, unit, name = scale
    digits = 1 if ceiling / unit <= 10 else 0
    return f'{(value or 0) / unit:.{digits}f} {name}'


def get_unit_width():
    font = get_font(VALUE_FONT, bold=True)
    return max(get_text_width(font, unit) for unit in UNITS)


def format_ratio(value):
    return '—' if value is None else f'{round(value * 100)}%'


def format_ago(seconds):
    seconds = int(round(seconds))
    if seconds <= 0:
        return 'Now'
    if seconds < 60:
        return f'{int(seconds)} s ago'
    minutes, rest = divmod(seconds, 60)
    return f'{int(minutes)} min {int(rest)} s ago' if rest else f'{int(minutes)} min ago'


def find_sample(hover, left, width, capacity, length):
    # the newest sample sits on the right edge, as draw_series lays them out
    if hover is None or not length:
        return None
    step = width / float(max(1, capacity - 1))
    start = left + width - step * (length - 1)
    index = int(round((hover - start) / step)) if step else length - 1
    if index < 0:
        return None
    index = min(index, length - 1)
    return index, start + step * index


def get_watt_ceiling(value):
    for step in (25, 50, 100, 200, 300, 500, 750, 1000, 1500, 2000):
        if (value or 0) <= step:
            return step
    return value


def get_series_colour(theme, kind):
    return theme['accent'] if kind == 'area' else mix(theme['accent'], theme['text'], 0.55)


def draw_series(gc, theme, values, kind, rect, capacity, pen=1.5):
    left, top, width, height = rect
    step = width / float(max(1, capacity - 1))
    start = left + width - step * (len(values) - 1)
    runs, run = [], []
    for index, value in enumerate(values):
        if value is None:
            if run:
                runs.append(run)
            run = []
            continue
        run.append((start + step * index, top + height * (1 - max(0.0, min(1.0, value)))))
    if run:
        runs.append(run)
    colour = wx.Colour(get_series_colour(theme, kind))
    for run in runs:
        path = gc.CreatePath()
        path.MoveToPoint(*run[0])
        for point in run[1:]:
            path.AddLineToPoint(*point)
        if kind == 'area':
            area = gc.CreatePath()
            area.MoveToPoint(run[0][0], top + height)
            for point in run:
                area.AddLineToPoint(*point)
            area.AddLineToPoint(run[-1][0], top + height)
            area.CloseSubpath()
            gc.SetPen(wx.TRANSPARENT_PEN)
            gc.SetBrush(wx.Brush(wx.Colour(colour.Red(), colour.Green(), colour.Blue(), 70)))
            gc.FillPath(area)
        gc.SetPen(gc.CreatePen(wx.GraphicsPenInfo(colour).Width(pen)))
        gc.SetBrush(wx.TRANSPARENT_BRUSH)
        gc.StrokePath(path)


class ReadoutCard(CardBase):

    def __init__(self, parent, theme, label, description=''):
        super().__init__(parent, theme, label, description)
        self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))

    def set_text(self, label=None, description=None):
        changed = False
        if label is not None and label != self.label:
            self.label = label
            changed = True
        if description is not None and description != self.description:
            self.description = description
            changed = True
        return changed

    def get_hit(self):
        return wx.Rect()

    def get_grid(self, width):
        right = width - self.PADDING
        value_left = right - VALUE_COLUMN
        slot_right = value_left - SLOT_GAP
        slot_left = max(self.PADDING + MIN_LABEL, slot_right - SLOT_WIDTH)
        return slot_left, slot_right, value_left, right

    def draw_value(self, gc, text, right, middle, ink='text', bold=True):
        font = get_font(VALUE_FONT, bold=bold)
        gc.SetFont(font, wx.Colour(self.theme[ink]))
        top = middle - gc.GetTextExtent(text or '0')[1] / 2
        found = MEASURE.match(text)
        if not found:
            gc.DrawText(text, right - get_text_width(font, text), top)
            return get_text_width(font, text)
        number, unit = found.groups()
        unit_left = right - get_unit_width()
        gc.DrawText(unit, unit_left, top)
        number_right = unit_left - UNIT_GAP
        gc.DrawText(number, number_right - get_text_width(font, number), top)
        return right - number_right + get_text_width(font, number)


class ValueCard(ReadoutCard):

    def __init__(self, parent, theme, label, description='', value='', warn=False):
        super().__init__(parent, theme, label, description)
        self.value = value
        self.warn = warn

    def set_value(self, value, description=None):
        changed = self.set_text(description=description)
        if value != self.value:
            self.value = value
            changed = True
        if changed:
            self.Refresh()

    def get_copy_text(self, key):
        return self.value if key == 'value' else super().get_copy_text(key)

    def draw_control(self, gc, width, height):
        right = width - self.PADDING
        if not self.value:
            return right
        if self.copied == 'value':
            drawn = self.draw_copied(gc, right, height)
        else:
            drawn = self.draw_value(gc, self.value, right, height / 2,
                                    'warn' if self.warn else 'text')
        self.copy_rects['value'] = wx.Rect(int(right - drawn), 0, int(drawn) + 1, height)
        # no picture here, so a long label may run into the empty slot
        return right - drawn

    def draw_summary(self, gc, width, height):
        return self.draw_control(gc, width, height) if self.value else None


# a value at the right edge like ValueCard's, with a button to its left
class ValueActionCard(ActionCard):

    value = ''

    def set_value(self, value, description=None):
        changed = description is not None and description != self.description
        if changed:
            self.description = description
        if value != self.value:
            self.value = value
            changed = True
        if changed:
            self.Refresh()

    def get_copy_text(self, key):
        return self.value if key == 'value' else super().get_copy_text(key)

    def get_value_width(self):
        if not self.value:
            return 0
        # room for Copied too, so the button stays put while it shows
        return max(get_text_width(get_font(VALUE_FONT, bold=True), self.value),
                   get_text_width(get_font(8), COPIED))

    def get_control_rect(self, width, height):
        rect = super().get_control_rect(width, height)
        reserve = self.get_value_width()
        if reserve:
            rect.x -= reserve + SLOT_GAP
        return rect

    def draw_control(self, gc, width, height):
        left = super().draw_control(gc, width, height)
        if not self.value:
            return left
        right = width - self.PADDING
        if self.copied == 'value':
            text_width = self.draw_copied(gc, right, height)
        else:
            font = get_font(VALUE_FONT, bold=True)
            gc.SetFont(font, wx.Colour(self.theme['text']))
            text_width = get_text_width(font, self.value)
            # centred on the ink like the button text beside it
            gc.DrawText(self.value, right - text_width, get_text_top(font, 0, height))
        self.copy_rects['value'] = wx.Rect(int(right - text_width), 0, int(text_width) + 1,
                                           height)
        return left


class MeterCard(ReadoutCard):

    value = None
    share = None
    hover = False
    BAR_REACH = 8

    def set_value(self, value, description=None, share=None):
        # share marks the part of the bar that belongs to WSL
        changed = self.set_text(description=description)
        if value != self.value or share != self.share:
            self.value, self.share = value, share
            changed = True
        if changed:
            self.Refresh()
            self.update_tip()

    def on_track(self, event):
        width, height = self.GetClientSize()
        left, slot_right, _, _ = self.get_grid(width)
        x, y = event.GetPosition()
        self.hover = left <= x <= slot_right and abs(y - height / 2) <= self.BAR_REACH
        self.update_tip(self.ClientToScreen(event.GetPosition()))
        event.Skip()

    def on_leave(self, event):
        if self.hover:
            self.hover = False
            self.update_tip()
        hide_hover_tip(self)

    def update_tip(self, point=None):
        if not self.hover or self.value is None:
            self.update_label_tip(point)
            return
        lines = [(self.label, 'dim'), (f'Used  {format_ratio(self.value)}', 'text')]
        if self.share is not None:
            lines.append((f'WSL  {format_ratio(self.share)}', 'text'))
        if self.description:
            lines.append((self.description, 'dim'))
        show_hover_tip(self, self.theme, lines, point)

    def draw_control(self, gc, width, height):
        theme = self.theme
        left, slot_right, _, right = self.get_grid(width)
        value = None if self.value is None else max(0.0, min(1.0, self.value))
        high = value is not None and value >= HIGH
        self.draw_value(gc, '—' if value is None else f'{round(value * 100)}%', right,
                        height / 2, 'warn' if high else 'text')
        bar_width = slot_right - left
        top = (height - BAR_HEIGHT) / 2
        fill_rect(gc, theme['grid'], left, top, bar_width, BAR_HEIGHT, BAR_RADIUS)
        fill = theme['warn'] if high else theme['accent']
        # whole pixels: a gap on a fractional x smears into a grey 2 px band and back as the
        # value moves
        start = round(left)
        end = round(left + bar_width * value) if value else start
        if end > start:
            fill_rect(gc, fill, start, top, end - start, BAR_HEIGHT, BAR_RADIUS)
        if value and self.share:
            share = round(left + bar_width * max(0.0, min(value, self.share)))
            if share > start:
                fill_rect(gc, mix(fill, theme['text'], 0.55), start, top, share - start,
                          BAR_HEIGHT, BAR_RADIUS)
            # the two blues are close; a gap marks where the share ends
            if start < share < end - 1:
                fill_rect(gc, theme['face'], share, top, 1, BAR_HEIGHT)
        return left


class RateCard(ReadoutCard):

    SPARK_HEIGHT = 26
    LINE_GAP = 8

    hover = None
    interval = 1.0

    def __init__(self, parent, theme, label, description='', names=('R', 'W'), capacity=300):
        super().__init__(parent, theme, label, description)
        self.names = names
        self.pair = None
        self.capacity = capacity
        self.history = (collections.deque(maxlen=capacity), collections.deque(maxlen=capacity))

    def set_rates(self, pair, description=None, interval=None):
        self.set_text(description=description)
        self.pair = pair
        if interval:
            self.interval = interval
        for values, value in zip(self.history, pair or (None, None)):
            values.append(value)
        self.Refresh()
        self.update_tip()

    def get_spark(self, width, height):
        left, slot_right, _, _ = self.get_grid(width)
        return wx.Rect(int(left), int((height - self.SPARK_HEIGHT) / 2), int(slot_right - left),
                       self.SPARK_HEIGHT + 1)

    def get_scale(self):
        peaks = [value for values in self.history for value in values if value]
        return get_rate_scale(max(peaks) if peaks else 0)

    def get_sample(self):
        spark = self.get_spark(*self.GetClientSize())
        return find_sample(self.hover, spark.x, spark.width, self.capacity, len(self.history[0]))

    def on_track(self, event):
        position = event.GetPosition()
        spark = self.get_spark(*self.GetClientSize()).Inflate(0, 4)
        hover = position.x if spark.Contains(position) else None
        if hover != self.hover:
            self.hover = hover
            self.Refresh()
        # a copyable description takes the hand cursor
        self.set_hovered(self.hits(position))
        self.update_tip(self.ClientToScreen(position))
        event.Skip()

    def on_leave(self, event):
        if self.hover is not None:
            self.hover = None
            self.Refresh()
            self.update_tip()
        hide_hover_tip(self)

    def update_tip(self, point=None):
        sample = self.get_sample()
        if sample is None:
            self.update_label_tip(point)
            return
        index, scale = sample[0], self.get_scale()
        lines = [(format_ago((len(self.history[0]) - 1 - index) * self.interval), 'dim')]
        for name, values in zip(self.names, self.history):
            value = values[index]
            lines.append((f'{name}  {"—" if value is None else format_rate(value, scale)}',
                          'text'))
        show_hover_tip(self, self.theme, lines, point)

    def draw_control(self, gc, width, height):
        theme = self.theme
        left, slot_right, value_left, right = self.get_grid(width)
        scale = self.get_scale()
        values = ('—', '—') if self.pair is None else tuple(format_rate(value, scale)
                                                            for value in self.pair)
        for index, middle in enumerate((height / 2 - self.LINE_GAP,
                                        height / 2 + self.LINE_GAP)):
            name_font = get_font(VALUE_FONT)
            gc.SetFont(name_font, wx.Colour(theme['dim']))
            gc.DrawText(self.names[index], value_left,
                        middle - gc.GetTextExtent(self.names[index])[1] / 2)
            self.draw_value(gc, values[index], right, middle)

        top = (height - self.SPARK_HEIGHT) / 2
        spark_width = slot_right - left
        fill_rect(gc, theme['rim'], left, top + self.SPARK_HEIGHT, spark_width, 1)
        ceiling = scale[0]
        for values, kind in zip(self.history, ('area', 'line')):
            draw_series(gc, theme, [None if value is None else value / ceiling
                                    for value in values], kind,
                        (left, top, spark_width, self.SPARK_HEIGHT), self.capacity, 1.2)
        sample = self.get_sample()
        if sample is not None:
            fill_rect(gc, theme['tick'], round(sample[1]), top, 1, self.SPARK_HEIGHT)
        return left


class CoreCard(ReadoutCard):

    hover = None

    def __init__(self, parent, theme, label, description=''):
        super().__init__(parent, theme, label, description)
        self.values = []

    def get_columns(self, width, height):
        left, slot_right, _, _ = self.get_grid(width)
        step = (slot_right - left - BAR_HEIGHT) / float(max(1, len(self.values) - 1))
        return left, step, (height - CORE_HEIGHT) / 2

    def on_track(self, event):
        width, height = self.GetClientSize()
        left, step, top = self.get_columns(width, height)
        x, y = event.GetPosition()
        index = int(round((x - left - BAR_HEIGHT / 2.0) / step)) if step > 0 else 0
        inside = (self.values and 0 <= index < len(self.values)
                  and abs(x - (left + index * step + BAR_HEIGHT / 2.0)) <= max(step, BAR_HEIGHT)
                  and top - 4 <= y <= top + CORE_HEIGHT + 4)
        hover = index if inside else None
        if hover != self.hover:
            self.hover = hover
            self.Refresh()
        self.update_tip(self.ClientToScreen(event.GetPosition()))
        event.Skip()

    def on_leave(self, event):
        if self.hover is not None:
            self.hover = None
            self.Refresh()
            self.update_tip()
        hide_hover_tip(self)

    def set_values(self, values):
        values = [round(value) for value in values]
        if values != self.values:
            self.values = values
            self.Refresh()
            self.update_tip()

    def update_tip(self, point=None):
        if self.hover is None or self.hover >= len(self.values):
            self.update_label_tip(point)
            return
        show_hover_tip(self, self.theme, [(f'Processor {int(self.hover)}', 'dim'),
                                          (f'Load  {int(self.values[self.hover])}%', 'text')],
                       point)

    def draw_control(self, gc, width, height):
        theme = self.theme
        count = len(self.values)
        left, slot_right, _, right = self.get_grid(width)
        if not count:
            return left
        column = BAR_HEIGHT
        left, step, top = self.get_columns(width, height)
        for index, value in enumerate(self.values):
            x = left + index * step
            fill_rect(gc, theme['grid'], x, top, column, CORE_HEIGHT, BAR_RADIUS)
            if value > 0:
                level = CORE_HEIGHT * min(100, value) / 100.0
                colour = theme['warn'] if value >= HIGH * 100 else theme['accent']
                fill_rect(gc, colour, x, top + CORE_HEIGHT - level, column, level, BAR_RADIUS)
        if self.hover is not None and self.hover < count:
            fill_rect(gc, theme['tick'], left + self.hover * step, top + CORE_HEIGHT + 3,
                      column, 1)
        return left


GRAPH_HEIGHT = 100
GRAPH_PAD = 12
LEGEND_SWATCH = 10
LEGEND_LINE = 18
SUMMARY_PAD = 6
SUMMARY_LINE = 12


class GraphCard(ReadoutCard):

    def __init__(self, parent, theme, label, capacity):
        super().__init__(parent, theme, label)
        self.SetMinSize(wx.Size(-1, GRAPH_HEIGHT))
        self.capacity = capacity
        self.series = []
        self.span = ''
        self.scale = ''
        self.interval = 1.0
        self.hover = None

    def set_series(self, series, span, scale='', interval=None):
        # series: [(name, values 0..1 or None, 'area' or 'line', latest value as text,
        # optionally a function that turns one 0..1 value back into its unit)]
        self.series = series
        self.span = span
        self.scale = scale
        if interval:
            self.interval = interval
        self.Refresh()
        self.update_tip()

    def get_plot(self, width, height):
        left, slot_right, _, _ = self.get_grid(width)
        return wx.Rect(int(left), GRAPH_PAD, int(slot_right - left), height - GRAPH_PAD * 2)

    def on_track(self, event):
        position = event.GetPosition()
        hover = position.x if self.get_plot(*self.GetClientSize()).Contains(position) else None
        if hover != self.hover:
            self.hover = hover
            self.Refresh()
        self.update_tip(self.ClientToScreen(position))
        event.Skip()

    def on_leave(self, event):
        if self.hover is not None:
            self.hover = None
            self.Refresh()
            self.update_tip()
        hide_hover_tip(self)

    def get_sample(self, plot):
        if not self.series:
            return None
        return find_sample(self.hover, plot.x, plot.width, self.capacity, len(self.series[0][1]))

    def update_tip(self, point=None):
        sample = self.get_sample(self.get_plot(*self.GetClientSize()))
        if sample is None:
            self.update_label_tip(point)
            return
        index, length = sample[0], len(self.series[0][1])
        lines = [(format_ago((length - 1 - index) * self.interval), 'dim')]
        for item in self.series:
            values = item[1]
            value = values[index] if index < len(values) else None
            form = item[4] if len(item) > 4 else format_ratio
            lines.append((f'{item[0]}  {"—" if value is None else form(value)}', 'text'))
        show_hover_tip(self, self.theme, lines, point)

    def draw_hover(self, gc, plot):
        sample = self.get_sample(plot)
        if sample is not None:
            fill_rect(gc, self.theme['tick'], round(sample[1]), plot.y, 1, plot.height)

    def draw_legend(self, gc, value_left, right, height, line):
        theme = self.theme
        middle = height / 2 - (len(self.series) - 1) * line / 2
        note = get_font(VALUE_FONT)
        for index, (name, _, kind, text) in enumerate(item[:4] for item in self.series):
            y = middle + index * line
            colour = get_series_colour(theme, kind)
            if kind == 'area':
                fill_rect(gc, colour, value_left, y - 3, LEGEND_SWATCH, 7, 1)
            else:
                fill_rect(gc, colour, value_left, y - 1, LEGEND_SWATCH, 2)
            gc.SetFont(note, wx.Colour(theme['dim']))
            gc.DrawText(name, value_left + LEGEND_SWATCH + 5, y - gc.GetTextExtent(name)[1] / 2)
            self.draw_value(gc, text, right, y)

    def draw_summary(self, gc, width, height):
        # a folded panel's header: the same plot and legend squeezed into the band
        theme = self.theme
        left, slot_right, value_left, right = self.get_grid(width)
        self.draw_legend(gc, value_left, right, height, SUMMARY_LINE)
        top = SUMMARY_PAD
        plot_width, plot_height = slot_right - left, height - SUMMARY_PAD * 2
        fill_rect(gc, theme['rim'], left, top + plot_height, plot_width, 1)
        for item in self.series:
            draw_series(gc, theme, item[1], item[2], (left, top, plot_width, plot_height),
                        self.capacity, 1.2)
        return left

    def draw(self, gc, width, height):
        theme = self.theme
        draw_row_face(gc, theme, width, height, self.first, self.last)
        left, slot_right, value_left, right = self.get_grid(width)
        self.draw_label(gc, height, left - self.PADDING - self.LABEL_GAP)
        self.draw_legend(gc, value_left, right, height, LEGEND_LINE)

        top = GRAPH_PAD
        plot_width, plot_height = slot_right - left, height - GRAPH_PAD * 2
        for level in (0.0, 0.5, 1.0):
            fill_rect(gc, theme['rim'], left, top + plot_height * (1 - level), plot_width, 1)
        gc.SetFont(get_font(7.5), wx.Colour(theme['dim']))
        if self.scale:
            gc.DrawText(self.scale, left + 2, top + 2)
        span_width = get_text_width(get_font(7.5), self.span)
        gc.DrawText(self.span, slot_right - span_width - 2, top + 2)
        for item in self.series:
            draw_series(gc, theme, item[1], item[2], (left, top, plot_width, plot_height),
                        self.capacity)
        self.draw_hover(gc, self.get_plot(width, height))
