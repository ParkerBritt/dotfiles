# Plays a ripple of dots around the prompt when a terminal opens
from functools import cache
from math import hypot
from pathlib import Path
from time import monotonic

from kitty.fast_data_types import add_timer, get_options
from kitty.tab_bar import as_rgb
from kitty.window import Window

SECONDS = 0.8
FRAME_SECONDS = 0.014
LEVELS = 64
DOT = "•"
BLUE, LIGHT, WHITE = 0x4F95C8, 0x86BBD8, 0xFFFFFF

kitty_set_geometry = Window.set_geometry
ripples = {}
seen_os_windows = set()


def blend(first, second, amount):
    channels = [(first >> shift & 255, second >> shift & 255, shift) for shift in (0, 8, 16)]
    return sum(round(start + (end - start) * amount) << shift for start, end, shift in channels)


# From invisible through blue to white
def color_at(strength, background):
    if strength < 0.5:
        return blend(background, BLUE, strength / 0.5)
    if strength < 0.8:
        return blend(BLUE, LIGHT, (strength - 0.5) / 0.3)
    return blend(LIGHT, WHITE, (strength - 0.8) / 0.2)


# Work the colors out once, not every frame
@cache
def make_colors(background):
    return [as_rgb(color_at(level / LEVELS, background)) for level in range(LEVELS + 1)]


# 1 on the ring, fading softly to 0 on both sides
def ring(distance, radius, width):
    near = 1 - abs(distance - radius) / width
    return near * near * (3 - 2 * near) if near > 0 else 0


class Ripple:
    def __init__(self, window):
        self.window = window
        self.began = None
        self.colors = make_colors(int(get_options().background))

    # Group the dots by their distance from the middle, measured in rows
    def measure(self):
        screen, geometry = self.window.screen, self.window.geometry
        cell_width = (geometry.right - geometry.left) / screen.columns
        cell_height = (geometry.bottom - geometry.top) / screen.lines
        ratio = cell_width / cell_height
        middle, centre = screen.columns / 2, (screen.lines - 1) / 2
        self.reach = hypot(middle * ratio, centre) * 1.2
        self.dots, self.levels = {}, {}
        for row in range(screen.lines):
            for column in range(0, screen.columns, 2):
                distance = round(hypot((column - middle) * ratio, row - centre) * 5) / 5
                self.dots.setdefault(distance, []).append((row, column))

    # Redraw only the dots whose brightness changed, 0 removes them
    def draw(self, levels):
        screen = self.window.screen
        cursor = screen.cursor
        saved = cursor.x, cursor.y, cursor.fg, cursor.bg
        cursor.bg = 0

        # On rows with text, start two cells after it
        text_ends = [len(str(screen.line(row)).replace(DOT, " ").rstrip()) for row in range(screen.lines)]
        starts = [end and end + 2 for end in text_ends]
        for distance, level in levels.items():
            if level == self.levels.get(distance, 0):
                continue
            cursor.fg = self.colors[level]
            for row, column in self.dots[distance]:
                if level and column >= starts[row]:
                    cursor.x, cursor.y = column, row
                    screen.draw(DOT)
                elif screen.line(row)[column] == DOT:
                    cursor.x, cursor.y = column, row
                    screen.erase_characters(1)
        cursor.x, cursor.y, cursor.fg, cursor.bg = saved
        self.levels = levels

    def clear(self):
        self.draw(dict.fromkeys(self.dots, 0))

    def step(self, timer=None):
        if self.window.destroyed or self.window.id not in ripples:
            ripples.pop(self.window.id, None)
            return
        self.began = self.began or monotonic()
        progress = (monotonic() - self.began) / SECONDS
        if progress >= 1:
            self.stop()
            return

        # Two rings that slow down and fade as they spread
        radius, fade = (1 - (1 - progress) ** 2) * self.reach, 1 - progress**3
        levels = {}
        for distance in self.dots:
            strength = max(ring(distance, radius, 3.4), ring(distance, radius * 0.55, 2.8) / 2) * fade
            levels[distance] = round(strength * LEVELS)
        self.draw(levels)
        add_timer(self.step, FRAME_SECONDS, False)

    def stop(self):
        ripples.pop(self.window.id, None)
        self.clear()


def set_geometry(window, geometry):
    # Remove the dots before a resize, so they don't wrap onto new lines
    is_new = window.geometry.xnum == 0 and Path(window.child.argv[0]).name == "fish"
    if window.os_window_id in seen_os_windows and get_options().env.get("RIPPLE") == "window":
        is_new = False
    seen_os_windows.add(window.os_window_id)
    if window.id in ripples:
        ripples[window.id].clear()
    kitty_set_geometry(window, geometry)

    # Start in a new window, or carry on at the new size
    if is_new:
        ripples[window.id] = Ripple(window)
        add_timer(ripples[window.id].step, 0, False)
    if window.id in ripples:
        ripples[window.id].measure()


def on_load(boss, data):
    Window.set_geometry = set_geometry


# Stop before a command prints anything
def on_cmd_startstop(boss, window, data):
    if data["is_start"] and window.id in ripples:
        ripples[window.id].stop()
