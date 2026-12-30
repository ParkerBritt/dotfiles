# Plays a scene from designs/ around the prompt when a new window opens, not in later tabs and splits.
# scene_dates.py has the days each one plays on
#
# Each design has a Scene(width, height, dot_width), and one of these:
#   SECONDS                         plays through once, even while you type
#   ARRIVE_SECONDS, LEAVE_SECONDS   stays until you type, then plays its exit
# It can return more things, glows: each a color and {(column, row): strength}, a tint behind those cells.
# Two glows can't share a cell
# While one stays it runs at 10 frames a second, or 30 whenever it sets self.is_lively
# The size is in dots, a cell fits 2x4. dot_width is a dot's width compared to its height,
# divide distances across by it to keep circles round. Scene.frame_at(seconds) returns two dicts of what is lit:
#   dots    {(across, down): (strength from 0 to 1, color)}, drawn in braille
#   glyphs  {(column, row): (strength, color, character)}, measured in cells and drawn over the dots.
#           A fourth item, a color, fills the cell behind the character instead of the glow
# If it stays, it's frame_at(seconds, leaving). leaving is 0 until you type, then the seconds since.
# scene_helpers.py has a Canvas that collects both, and more that designs can import
import random
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path
from runpy import run_path
from time import monotonic

from kitty.constants import cache_dir
from kitty.fast_data_types import Color, add_timer, current_focused_os_window_id, get_options
from kitty.tab_bar import as_rgb
from kitty.utils import log_error
from kitty.window import Window

# Kitty can't use the compiled files numpy comes with, so keep our own, or it's compiled again each time kitty starts
sys.pycache_prefix = str(Path(cache_dir()) / "pycache")
sys.path.append(str(Path(__file__).parent))
from scene_dates import scene_on  # noqa: E402
from scene_helpers import blend  # noqa: E402

FRAME_SECONDS = 0.014
LEVELS = 64

# Slower frames save power while a scene stays
STAY_FRAME_SECONDS = 0.1
LIVELY_FRAME_SECONDS = 0.03
SETTLE_SECONDS = 0.5

# How long the cursor must rest before typing counts, and be away from there to count as typing
REST_SECONDS = 0.2
TYPED_SECONDS = 0.1

# The bit for each dot in a braille character, by row then column
BRAILLE = 0x2800
BRAILLE_BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))

# Kitty has room for this many colors that let the desktop through like the background does
SEE_THROUGH = 7

kitty_set_geometry = Window.set_geometry
players = {}
seen_os_windows = set()


# Work each color out once, not every frame. The limit is more than one frame needs
@lru_cache(10000)
def fade(color, level, background):
    return as_rgb(blend(background, color, level / LEVELS))


def pick_scene():
    env = get_options().env
    return env.get("TRY_SCENE") or scene_on(date.today()) or env.get("SCENE", "ripple")


class Player:
    def __init__(self, window):
        self.window = window
        self.began = self.left = self.last_step = None
        self.glow_colors = ()
        self.seed = random.random()
        self.design = run_path(str(Path(__file__).parent / f"designs/{pick_scene()}.py"))
        self.stays = "LEAVE_SECONDS" in self.design

    # Set the scene up for the window's size
    def measure(self):
        screen, geometry = self.window.screen, self.window.geometry
        width, height = screen.columns * 2, screen.lines * 4
        dot_width = (geometry.right - geometry.left) / width / ((geometry.bottom - geometry.top) / height)
        # The same random choices each time, so a resize doesn't shuffle the scene
        random.seed(self.seed)
        self.scene = self.design["Scene"](width, height, dot_width)
        random.seed()
        self.cells = {}
        self.measured = monotonic()
        self.rest = self.cursor = self.moved = None

    # Turn a frame into {(row, column): (character, level, color)}
    def cells_at(self, seconds, leaving=0):
        screen = self.window.screen
        dots, glyphs, *glow = self.scene.frame_at(seconds, leaving) if self.stays else self.scene.frame_at(seconds)

        # Each cell has one color, so its brightest dot decides
        found = {}
        for (across, down), (strength, color) in dots.items():
            if strength * LEVELS <= 0.5:
                continue
            place, bit = (down // 4, across // 2), BRAILLE_BITS[down % 4][across % 2]
            cell = found.get(place)
            if cell is None:
                found[place] = [bit, strength, color]
                continue
            cell[0] |= bit
            if strength > cell[1]:
                cell[1:] = strength, color

        cells = {
            place: (chr(BRAILLE + bits), round(strength * LEVELS), color)
            for place, (bits, strength, color) in found.items()
            if 0 <= place[0] < screen.lines and 0 <= place[1] < screen.columns
        }
        filled = {}
        for (column, row), (strength, color, character, *behind) in glyphs.items():
            level = round(strength * LEVELS)
            if level > 0 and 0 <= row < screen.lines and 0 <= column < screen.columns:
                cells[row, column] = character, level, color
                if behind:
                    filled[row, column] = character, level, color, level, behind[0]
        self.see_through(tuple(glow_color for glow_color, _ in glow))
        for glow_color, strengths in glow:
            for (column, row), strength in strengths.items():
                level = round(strength * LEVELS)
                if level > 0 and 0 <= row < screen.lines and 0 <= column < screen.columns:
                    cells[row, column] = *cells.get((row, column), (chr(BRAILLE), 0, 0)), level, glow_color
        return cells | filled

    # A see-through window draws tinted cells solid. Let the faintest tints through too, less with each level,
    # so the glow has no edge. Several glows share the room there is
    def see_through(self, glow_colors=()):
        if glow_colors == self.glow_colors:
            return
        self.glow_colors, options = glow_colors, get_options()
        steps = SEE_THROUGH // max(1, len(glow_colors))
        for step in range(SEE_THROUGH):
            tint, (glow, level) = (), divmod(step, steps)
            if glow < len(glow_colors):
                color = blend(int(options.background), glow_colors[glow], (level + 1) / LEVELS)
                share, opacity = (level + 1) / (steps + 1), options.background_opacity
                tint = Color(color >> 16, color >> 8 & 255, color & 255), opacity + (1 - opacity) * share
            self.window.screen.color_profile.set_transparent_background_color(step, *tint)

    # Scenes can use letters too, so only skip those that are where the scene drew them
    def text_end(self, row):
        line = self.window.screen.line(row)
        for column in reversed(range(self.window.screen.columns)):
            if line[column] not in ("", " ", "\0", self.cells.get((row, column), " ")[0]):
                return column + 1
        return 0

    # Redraw only the cells that changed, or that the shell wiped
    def draw(self, cells):
        screen = self.window.screen
        cursor = screen.cursor
        saved = cursor.x, cursor.y, cursor.fg, cursor.bg
        background = int(get_options().background)

        # On rows with text, start two cells after it. Rows with only our symbols are quick to rule out
        ours = {ord(character): " " for character, *_ in self.cells.values() if not character.isascii()}
        lines = [str(screen.line(row)) for row in range(screen.lines)]
        text_ends = [line.translate(ours).strip() and self.text_end(row) for row, line in enumerate(lines)]
        starts = [end + 2 if end else 0 for end in text_ends]
        cells = {(row, column): cell for (row, column), cell in cells.items() if column >= starts[row]}
        for row, column in self.cells.keys() | cells.keys():
            old, new = self.cells.get((row, column)), cells.get((row, column))
            if old == new and lines[row][column : column + 1] == old[0]:
                continue
            cursor.x, cursor.y = column, row
            cursor.bg = 0
            if new:
                character, level, color, *tint = new
                cursor.fg = fade(color, level, background)
                if tint:
                    cursor.bg = fade(tint[1], tint[0], background)
                screen.draw(character)
            elif old and screen.line(row)[column] == old[0]:
                screen.erase_characters(1)
        cursor.x, cursor.y, cursor.fg, cursor.bg = saved
        self.cells = cells

    def clear(self):
        self.draw({})
        self.see_through()

    # Typing moves the cursor away from where it rests at the prompt.
    # Redrawing the prompt does too, but only for a moment
    def has_typed(self, now):
        screen = self.window.screen
        cursor = screen.cursor.x, screen.cursor.y
        if self.rest is None:
            if cursor != self.cursor or not screen.cursor_at_prompt():
                self.cursor, self.moved = cursor, now
            elif now - self.moved >= REST_SECONDS:
                self.rest, self.moved = cursor, None
            return False
        self.moved = None if cursor == self.rest else self.moved or now
        return self.moved is not None and now - self.moved >= TYPED_SECONDS

    # Kitty's own window.is_focused can be wrong for the first window
    def is_in_use(self):
        return current_focused_os_window_id() == self.window.os_window_id and self.window.is_active

    def step(self, timer=None):
        if self.window.destroyed or players.get(self.window.id) is not self:
            return
        now = monotonic()
        self.began = self.began or now
        if self.stays and self.left is None and self.has_typed(now):
            self.left = now
        is_staying = self.stays and self.left is None and now - self.began >= self.design["ARRIVE_SECONDS"]

        delay = STAY_FRAME_SECONDS if is_staying else FRAME_SECONDS

        # Only the window in use keeps moving. After a resize, wait for the shell to redraw first
        if is_staying and now - self.measured > SETTLE_SECONDS and not self.is_in_use():
            self.began += now - self.last_step
        else:
            seconds, leaving = now - self.began, now - self.left if self.left else 0
            if leaving >= self.design["LEAVE_SECONDS"] if self.stays else seconds >= self.design["SECONDS"]:
                self.stop()
                return
            self.draw(self.cells_at(seconds, leaving))
            if is_staying and getattr(self.scene, "is_lively", False):
                delay = LIVELY_FRAME_SECONDS
        self.last_step = now
        add_timer(self.step, delay, False)

    def stop(self):
        players.pop(self.window.id, None)
        self.clear()


def set_geometry(window, geometry):
    is_new = window.os_window_id not in seen_os_windows and Path(window.child.argv[0]).name == "fish"
    seen_os_windows.add(window.os_window_id)

    # Remove the scene before a resize, so it doesn't wrap onto new lines
    if window.id in players:
        players[window.id].clear()
    kitty_set_geometry(window, geometry)

    # Start in a new window, or carry on at the new size. Kitty wouldn't open if a broken scene raised an error here
    try:
        if is_new:
            players[window.id] = Player(window)
            add_timer(players[window.id].step, 0, False)
        if window.id in players:
            players[window.id].measure()
    except Exception as error:
        players.pop(window.id, None)
        log_error(f"The scene {pick_scene()} failed: {error!r}")


def on_load(boss, data):
    Window.set_geometry = set_geometry


# Stop before a command prints anything
def on_cmd_startstop(boss, window, data):
    if data["is_start"] and window.id in players:
        players[window.id].stop()


def on_close(boss, window, data):
    players.pop(window.id, None)
