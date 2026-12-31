# New Year's night over the city, in pixel art. The people have gone home and three pigeons inherit the party on the roof.
# A golden rocket spells out the new year, then the whole city joins in. One pigeon watches every burst, one picks at the
# popcorn and one sleeps through it all. When you type, a last volley goes up, the sleeper opens an eye and it all sinks away
# Needs numpy. new_year.npz has the city and the roof
from datetime import date, timedelta
from math import cos, dist, pi, sin
from pathlib import Path
from random import Random, random

import numpy as np
from scene_helpers import ease, octant

ARRIVE_SECONDS, LEAVE_SECONDS = 1.6, 3.2
RISE_SECONDS, BURST_SECONDS = 0.6, 2.5
# When the rocket with the year goes up, how long it climbs, and when its sparks start to rain down and are gone
YEAR_LAUNCH, YEAR_RISE, YEAR_RAIN, YEAR_SECONDS = 0.9, 1.1, 2.9, 5.2
# After the year fireworks go up quickly, then now and then: the seconds between them
SHOW_BEGINS, SHOW_COUNT, SHOW_PACE, CALM_PACE = 5.2, 9, 0.55, 5.5
NIGHT = 0x1A1E26
# The size of the picture, how far it goes on to both sides in wide windows, and the horizon
WIDE, HIGH, MORE, HORIZON = 234, 100, 120, 48
CITY, ROOF = 1, 2
# They slide up into the window and sink out of it again: how far, when each begins and how long it takes
SLIDES = {CITY: (84, 0, 1.1, 1.9, 1.2), ROOF: (36, 0.35, 0.85, 1.6, 1.0)}
GOLD, PINK = (0xFFF0B0, 0xFFC04A, 0xE08A2C, 0x8A4A1C), (0xFFE0E8, 0xFF80A8, 0xD8407C, 0x7A2448)
BLUE, TEAL = (0xE8F0FF, 0x88A8FF, 0x4A6CF0, 0x4A6CF0), (0xE8FFF4, 0x78E0C8, 0x2EA69C, 0x2EA69C)
# Reach, rays or 0 for rings of dots, colors from the tips to the heart, and the light it throws
KINDS = [
    (19, 14, PINK, 0xFF7AA8), (17, 0, BLUE, 0x7C98FF), (18, 13, GOLD, 0xFFB860), (15, 0, TEAL, 0x60D8C0),
    (9, 10, GOLD, 0xFFB860), (8, 9, PINK, 0xFF7AA8),
]
SPARKS = 0xF4AC44, 0xFFD468, 0xFFF6D8
EMBER, STAR = 0x7A4420, (0xDFE6FF, 0x93A0CC, 0x5C6890, 0x5C6890, 0x46527A)
# How far fireworks light up the roofs, and the sky
LIGHT_REACH, GLOW_REACH = 85, 120
STAR_SPACE = 150

# The pigeons, all facing the same way as in the picture. Two blocks by four rows are a cell with two colors at most
FEATHERS = {
    "c": 0x7484A8, "h": 0x56669A, "w": 0xA0AECB, "d": 0x38426A, "b": 0x5C6A90, "g": 0x3C9484, "v": 0x8462B0,
    "l": 0xE07060, "Y": 0xFFA03C, "k": 0x17122A, "p": 0xFFF2CC, "r": 0x8792B8, "s": 0x343E6C,
}  # fmt: skip
WATCHING = """
.........hrrh.......................
........hhhhhh......................
.....YYYhhhhhhr.....................
......YYhhhhhhr.....................
........hhkkhhr.....................
........hhkkhhr.....................
........hhhhhhr.....................
........hhhhhhrr....................
........ggggggggrc..................
........gggvggggcr..................
......vvvvvvvvggccrr................
......vvvvvgvvvvccrrrr..............
......vvvvvvcwwwwwwddwww............
......vvvcvvcwwwwwddwwwwww..........
......vvccvccwwwwwdwwwwdwwrr........
.......vcccccwwwwwdwwwdwwwrr........
.........cccbbccwwdwwwdwwwwwrr......
..........ccbbccbwdwwwdwwwwwwww.....
............bbccbbddbbdwwwwwwwwwdd..
................bbddbbddwwwwwwwwdd..
..............l..l..............dddd
..............ll.ll.................
"""
PICKING = """
................rrrrrr..............
..ddddwwwwwwdwwdwwwwwwrrrr..........
...dddwwwwwddwwdwwwwwwwwvvg.........
......ddwwwddwwdwwwwwwwwvvgg........
......ddwwwwdwwdwwwwwwwwvvgghh......
............ssssssbbbbbbvvgghhhhh...
..............ssssbbbbbbvvgghhhhhh..
................ssbbbbbbvggghhkkhh..
....................bbbbvvgghhkkhhY.
................l..l......g.ssssssYY
...............ll.ll.........ssss..Y
"""
# With its head up, to swallow
SWALLOWING = """
................rrrrrr..............
..ddddwwwwwwdwwdwwwwwwrrrr..hhhhh...
...dddwwwwwddwwdwwwwwwwwvvg.hhhhhh..
......ddwwwddwwdwwwwwwwwvvgghhkkhh..
......ddwwwwdwwdwwwwwwwwvvgghhkkhhY.
............ssssssbbbbbbvvggssssssYY
..............ssssbbbbbbvvgggssss..Y
................ssbbbbbbvggg........
....................bbbbvvgg........
................l..l......g.........
...............ll.ll................
"""
# A piece of popcorn in its beak
HOLDING = SWALLOWING.replace("YY\n", "YYpp\n").replace("..Y\n", "..Ypp\n")
RESTING = """
.......rrrrr........................
......hhhhhhg.......................
....YYhkkkhhgg......................
...YYYhhhhhgggwwrr..................
......hhhhggggwwrrrrrrrr............
.....vgggggggwwwwwwwdwwddww.dd......
.....vvgvvvvcwwwwwwwddwwdwwwwdddd...
.....vvvvvvvcwwwwwwwddwwdwwwwwdddd..
.....vvvvvvvccwwwwwwdwwddwwwdddddd..
......ssssssssssssssssssss..........
........sssssssssssssss.............
"""
# Its back rises a little when it breathes in, and one eye opens for the last volley
BREATHING = RESTING.replace("wwrr......", "wwrrrrrr..")
AWAKE = RESTING.replace("YYhkkkhhgg", "YYhhkkhhgg").replace("YYYhhhhhggg", "YYYhhkkhggg")
# Left and top of each
SPOTS = (136, 68), (106, 83), (170, 83)
CHARACTERS = [octant("".join(str(spot + 1) for spot in range(8) if bits >> spot & 1)) for bits in range(256)]
PAIRS = np.array([(first, second) for first in range(8) for second in range(first + 1, 8)])


def rgb(color):
    return np.array([color >> 16, color >> 8 & 255, color & 255], np.float32)


def mix(first, second, share):
    return first + (second - first) * share


# Points on part of an oval, from one angle to another in half turns, clockwise from the top
def bend(middle, high, wide, tall, start, end):
    steps = [start + (end - start) * step / 24 for step in range(25)]
    return [(middle + wide * sin(pi * turn), high - tall * cos(pi * turn)) for turn in steps]


# The lines each digit is drawn with, from 0 to 1 across and down
DIGITS = {
    "0": bend(0.5, 0.5, 0.5, 0.5, 0, 1.92),
    "1": [(0.15, 0.2), (0.55, 0), (0.55, 1)],
    "2": [*bend(0.5, 0.29, 0.5, 0.29, -0.5, 0.62), (0, 1), (1, 1)],
    "3": [*bend(0.45, 0.25, 0.45, 0.25, -0.5, 0.9), *bend(0.45, 0.74, 0.55, 0.26, 0.1, 1.5)],
    "4": [(0.75, 1), (0.75, 0), (0, 0.68), (1, 0.68)],
    "5": [(0.95, 0), (0.12, 0), (0.05, 0.42), *bend(0.42, 0.68, 0.58, 0.32, -0.2, 1.4)],
    "6": [(0.8, 0), (0.25, 0.35), *bend(0.5, 0.7, 0.5, 0.3, -0.5, 1.4)],
    "7": [(0, 0), (1, 0), (0.62, 0.45), (0.38, 1)],
    "8": [*bend(0.5, 0.25, 0.42, 0.25, 1, -0.9), *bend(0.5, 0.75, 0.5, 0.25, 0.1, 1.9)],
    "9": [*bend(0.5, 0.3, 0.5, 0.3, 0.5, -1.4), (0.95, 0.35), (0.75, 0.7), (0.3, 1)],
}


# Sparks along the lines of a digit, at even distances
def digit_sparks(digit, left, top):
    points, last = [(left + across * 12, top + down * 21) for across, down in DIGITS[digit]], (-99, -99)
    for start, end in zip(points, points[1:]):
        steps = max(1, round(dist(start, end) * 3))
        for step in range(steps + 1):
            spot = tuple(first + (second - first) * step / steps for first, second in zip(start, end))
            if dist(spot, last) >= 2.9:
                yield spot
                last = spot


# Every spot of a firework at its widest. It shoots out, then goes out from the heart while its sparks sink
class Firework:
    def __init__(self, reach, rays, colors, light, seed):
        self.light, self.colors = rgb(light), np.array([rgb(color) for color in colors])
        chance, spots = Random(seed), []
        if rays:
            for ring, (length, start) in enumerate(((1, 0.3), (0.6, 0.2))):
                for ray in range(rays):
                    turn = 2 * pi * (ray + ring * 0.5) / rays + chance.uniform(-0.05, 0.05)
                    far, late = reach * length * chance.uniform(0.86, 1.08), chance.random()
                    is_thick, is_steep = reach > 15 and not ring, abs(sin(turn)) > 0.7
                    for step in range(int(far * 3)):
                        along = step / 3 / far
                        share = (along - start) / (1 - start)
                        if share >= 0:
                            look = 3 - (share >= 0.18) - (share >= 0.45) - (share >= 0.85)
                            spot = cos(turn) * step / 3 * 1.12, sin(turn) * step / 3
                            sink = 0.16 * reach * along**2.4
                            spots.append((*spot, sink, along, look, late))
                            if share > 0.5 and is_thick:
                                spots.append((spot[0] + is_steep, spot[1] + (not is_steep), sink, along, look, late))
        else:
            for ring, share in enumerate((1, 0.76, 0.52, 0.28)):
                count = max(5, round(reach * share * 1.7))
                for number in range(count):
                    turn, late = 2 * pi * (number + ring * 0.5) / count, chance.random()
                    for back in (0, 1.2) if ring < 2 else (0,):
                        away = reach * share - back
                        look = 2 if back else (0, 1, 2, 1)[ring]
                        spots.append((cos(turn) * away * 1.12, sin(turn) * away, 1.5 * share, share, look, late))
        self.across, self.down, self.sink, self.along, look, self.late = np.array(spots, np.float32).T
        self.look = look.astype(int)

    def at(self, age):
        spread = min(1, (1 - np.exp(-4.5 * age)) / (1 - np.exp(-4.5)))
        gone = 1.15 * ease((age - 1.1) / 1.2)
        # The last sparks twinkle
        twinkle = (self.late * 7 + self.along * 5 + int(age * 8) * 0.618) % 1 > 1.1 * ease((age - 1.5) / 1)
        shown = (self.along > gone + 0.12 * (self.late - 0.5) * (gone > 0)) & twinkle
        down = self.down * spread + self.sink * age**1.5
        color = mix(rgb(0xFFFFFF), self.colors[self.look], ease(age / 0.25))
        color = mix(rgb(NIGHT), color, np.where(age > 1.8 + 0.4 * self.late, 0.55, 1)[:, None])
        return (self.across * spread)[shown], down[shown], color[shown]


# The year inside a ring of strokes, around its own middle. Its sparks fly out, hold, then rain down one after the other
class Year:
    light = rgb(0xFFB860)

    def __init__(self):
        chance, sparks, ring = Random(4), [], []
        for place, digit in enumerate(str((date.today() + timedelta(days=182)).year)):
            sparks += digit_sparks(digit, place * 17 - 31.5, -11)
        self.sparks = np.round(np.array(sparks, np.float32))
        for ray in range(34):
            turn, far = 2 * pi * (ray + chance.uniform(-0.2, 0.2)) / 34, chance.uniform(0.96, 1.08)
            for step in range(30):
                along = step / 30
                reach, look = far * (0.9 + 0.22 * along), (along >= 0.3) + (along >= 0.75)
                ring.append((cos(turn) * 45 * reach, sin(turn) * 20 * reach + 2.5 * along**2, along, look, ray / 34))
        *self.ring, look, self.ray = np.array(ring, np.float32).T
        self.ring_colors = np.array([rgb(color) for color in (EMBER, 0xD07A28, 0xFFC860)])[look.astype(int)]
        self.colors = np.array([rgb(color) for color in SPARKS])
        dice = np.random.default_rng(4)
        self.late, self.pace, self.bright = dice.random((3, len(sparks)))
        self.scatter = dice.uniform(-9, 9, (2, len(sparks)))

    def at(self, age, rain):
        spread = 1 - np.exp(-6 * age)
        across, down, along = self.ring
        # The ring stays as long as the digits, then goes out towards its tips
        shown = along > 1.2 * ease((age - rain) / 1.4) + 0.1 * self.ray * (age > rain)
        parts = [(across[shown] * spread, down[shown] * spread + 0.5 * age + 1.5 * max(0, age - rain) ** 2, self.ring_colors[shown])]
        # They fall slowly at first, each with a tail of embers
        falling = np.maximum(0, age - rain - 0.7 * self.late)
        sink = (12 + 14 * self.pace) * falling**2
        glimmer = (self.bright + np.floor(age * 5 + self.pace * 9) * 0.618) % 1
        look = np.where(glimmer > 0.6, 2, np.where(glimmer > 0.15, 1, 0))
        dim = np.clip(1.25 - falling / 1.5, 0, 1)
        color = mix(rgb(NIGHT), mix(rgb(0xFFFFFF), self.colors[look], ease((age - 0.15) / 0.4)), dim[:, None])
        there = (dim > 0.2) & ((falling < 0.9) | (glimmer > 0.45))
        across, down = np.round(self.sparks.T * (1 - np.exp(-(3.2 + 5 * self.pace) * age)) + self.scatter * np.exp(-4 * age))
        for behind in (3, 2):
            tail = there & (falling > 0.25)
            parts.append((across[tail], (down + sink - behind)[tail], mix(rgb(NIGHT), rgb(EMBER), dim[tail, None])))
        for right in (0, 1):
            for below in (0, 1):
                kept = there & ((falling < 0.8) | (right + below == 0))
                parts.append((across[kept] + right, (down + sink)[kept] + below, color[kept]))
        return [np.concatenate(each) for each in zip(*parts)]


# {(across, down): letter} of a drawing
def read_bird(drawing):
    lines = drawing.strip("\n").split("\n")
    return {(across, down): letter for down, line in enumerate(lines) for across, letter in enumerate(line) if letter != "."}


class Scene:
    def __init__(self, width, height, dot_width):
        self.width, self.height = width, height
        self.columns, self.lines = width // 2, height // 4
        # What doesn't fit is cut from the sky. Narrow windows show the pigeons
        self.top = height - HIGH
        self.left = round((width - WIDE) / 4) * 2 if width >= WIDE else max(width - WIDE, min(0, round((width / 2 - 157) / 2) * 2))
        self.load_city()
        self.shift = random()
        self.year_place = width / 2 // 2 * 2, max(self.top, -4) + 23
        self.year, self.fireworks = Year(), [Firework(*kind, seed) for seed, kind in enumerate(KINDS)]
        self.place_stars()
        down, across = np.mgrid[0 : self.lines, 0 : self.columns].astype(np.float32)
        self.cell_down, self.cell_across = down * 4 + 2, across * 2 + 1
        self.poses, self.light_moment = {}, None
        self.glyphs, self.is_lively = {}, True
        self.shown = np.zeros((self.lines, self.columns, 8, 4), np.uint8)

    def load_city(self):
        art = np.load(Path(__file__).with_suffix(".npz"))
        rows = np.arange(self.height) - self.top
        columns = np.clip(np.arange(self.width) - self.left + MORE, 0, WIDE + 2 * MORE - 1)
        inside = (rows >= 0)[:, None]
        place = np.ix_(np.clip(rows, 0, HIGH - 1), columns)
        self.kind = art["kind"][place] * inside
        self.look = np.where(self.kind[..., None] > 0, art["look"][place], rgb(NIGHT)).astype(np.float32)
        self.city = art["city"][place].astype(np.float32)
        self.shine = (art["shine"][place] * inside / 100).astype(np.float32)
        self.catches = np.nonzero(self.shine)
        self.shines = self.shine[self.catches][:, None]
        # The city has something in all of its blocks, also behind the roof
        self.is_city = self.city.any(axis=2) & inside

    # Stars keep away from each other and from the prompt
    def place_stars(self):
        chance, stars, taken = np.random.default_rng(int(self.shift * 1e6) + 1), [], set()
        middle, high = self.year_place
        for number in range(self.width * max(0, self.top + HORIZON) // STAR_SPACE):
            across, down = int(chance.integers(self.width)), int((self.top + HORIZON) * chance.random() ** 1.15)
            near = {(across // 2 + right, down // 4 + below) for right in (-1, 0, 1) for below in (-1, 0, 1)}
            if self.kind[down, across] == 0 and (across > 34 or down > 9) and not near & taken:
                taken.add((across // 2, down // 4))
                # Those where the year goes wait until it is gone
                is_there = abs(across - middle) < 40 and abs(down - high) < 16
                enters = YEAR_LAUNCH + YEAR_RISE + YEAR_SECONDS if is_there else 0.2
                stars.append((across, down, number % 5, enters + chance.random(), chance.uniform(0.4, 1.2), 7 * chance.random()))
        across, down, look, self.star_enters, self.star_pace, self.star_phase = np.array(stars).reshape(-1, 6).T
        self.star_spots = down.astype(int), across.astype(int)
        self.star_looks = np.array([rgb(color) for color in STAR])[look.astype(int)]

    # The show after the year, as when each firework goes up, which one, where, how high
    def show(self, number):
        if number < SHOW_COUNT:
            launch = SHOW_BEGINS + number * SHOW_PACE
        else:
            launch = SHOW_BEGINS + SHOW_COUNT * SHOW_PACE + 2 + (number - SHOW_COUNT) * CALM_PACE
        chance = Random(f"{self.shift}{number}")
        launch += chance.uniform(0, 0.25 if number < SHOW_COUNT else 2.5)
        # Each on another side than the one before
        across = 0.1 + 0.8 * ((number * 0.618 + self.shift + chance.uniform(-0.05, 0.05)) % 1)
        kind = (number + int(self.shift * 6)) % 4 if chance.random() < 0.7 else 4 + number % 2
        return launch, kind, across * self.width, self.top + chance.uniform(20, 29) + 5 * (kind > 3)

    # Which fireworks are in the air: each with its seconds since it burst, and where
    def bursts_at(self, seconds, leaving):
        typed = seconds - leaving
        calm = SHOW_BEGINS + SHOW_COUNT * SHOW_PACE + 2
        latest = max(0, int((seconds - calm) / CALM_PACE)) + SHOW_COUNT if seconds > calm else SHOW_COUNT - 1
        shows = [self.show(number) for number in range(0 if seconds < calm + 5 else latest - 1, latest + 1)]
        if leaving:
            shows = [show for show in shows if show[0] < typed]
            volley = (0, 0.8, 20), (2, 0.17, 24), (1, 0.5, 19), (4, 0.36, 33), (3, 0.05, 27), (5, 0.63, 35), (2, 0.95, 30)
            for order, (kind, across, high) in enumerate(volley):
                shows.append((typed + 0.1 * order, kind, across * self.width, self.top + high))
        for launch, kind, middle, high in shows:
            age = seconds - launch - RISE_SECONDS
            # The volley is quicker, so it ends in time
            if leaving and launch >= typed and age > 0:
                age *= 1.25
            if -RISE_SECONDS < age < BURST_SECONDS:
                yield self.fireworks[kind], age, middle // 1, max(high, 8) // 1

    def paint(self, picture, solid, across, down, color, allowed=None):
        across, down = np.floor(across).astype(int), np.floor(down).astype(int)
        inside = (across >= 0) & (across < self.width) & (down >= 0) & (down < self.height)
        if allowed is not None:
            inside[inside] = allowed[down[inside], across[inside]]
        spots = down[inside], across[inside]
        picture[spots], solid[spots] = color[inside], True

    # climbed is how far it is, from 0 to 1. Its tail follows the same way, sparks dropping off its end
    def rocket(self, climbed, middle, high, aside=0):
        tail = np.arange(0, 16, 0.5)
        ground = max(self.top + HORIZON, high) + 8
        way = climbed - tail / (ground - high + abs(aside)) * (1.3 - climbed)
        way, tail = way[way > 0][::-1], tail[way > 0][::-1]
        color = mix(rgb(0xFFF0B0), rgb(EMBER), tail[:, None] / 16)
        across, down = middle - aside * (1 - way) ** 1.5, ground - (ground - high) * way
        yield across, down, color
        if aside:
            yield across[tail < 7] + 1, down[tail < 7], color[tail < 7]

    # Everything in the air as parts to paint, and the light it throws
    def sky_at(self, seconds, leaving):
        typed, parts, lights = seconds - leaving, [], []
        # The year. If you type while it shows, it rains down at once. If you type before, it doesn't go up
        age, rain = seconds - YEAR_LAUNCH - YEAR_RISE, YEAR_RAIN
        if leaving:
            rain = min(rain, max(0.3, typed - YEAR_LAUNCH - YEAR_RISE + 0.2))
        middle, high = self.year_place
        if -YEAR_RISE < age < YEAR_SECONDS and typed > YEAR_LAUNCH:
            if age < 0:
                parts += self.rocket(1 - (age / YEAR_RISE) ** 2, middle, high, 50 * min(1, self.width / WIDE))
            else:
                across, down, color = self.year.at(age, rain)
                parts.append((across + middle, down + high, color))
                strength = ease(age / 0.15) * (1.25 - 0.25 * ease(age / 0.6)) * (1 - ease((age - rain) / 1.6))
                lights.append((self.year.light, middle, high, strength))
        for firework, age, middle, high in self.bursts_at(seconds, leaving):
            if age < 0:
                parts += self.rocket(1 - (age / RISE_SECONDS) ** 2, middle, high)
                continue
            across, down, color = firework.at(age)
            parts.append((across + middle, down + high, color))
            size = min(1, firework.across.max() / 18)
            lights.append((firework.light, middle, high, size * ease(age / 0.12) * (1 - ease((age - 0.6) / 1.7))))
        return parts, lights

    # How many blocks the city or the roof is below its place
    def slide_at(self, layer, seconds, leaving):
        far, enters, entering, leaves, going = SLIDES[layer]
        still_to_go = 1 - min(1, max(0, (seconds - enters) / entering))
        gone = min(1, max(0, (leaving - leaves) / going))
        return round(far * max(still_to_go**3, gone**2.2))

    def frame_at(self, seconds, leaving):
        parts, lights = self.sky_at(seconds, leaving)
        self.is_lively = bool(parts)
        self.light_up(seconds, lights)
        picture, solid = self.look.copy(), self.kind > 0
        spots, across = self.catches, self.catches[1]
        picture[spots] = mix(picture[spots], self.light[across], self.shines * self.bright[across])
        city, roof = (self.slide_at(layer, seconds, leaving) for layer in (CITY, ROOF))
        is_roof = self.kind == ROOF
        for number, pose in enumerate(self.poses_at(seconds, leaving)):
            self.paint_bird(picture, is_roof, number, pose, bool(city or roof))
        if city or roof:
            behind = np.where((self.kind == CITY)[..., None] & ~is_roof[..., None], picture, self.city)
            picture, solid = self.slide(((behind, self.is_city, city), (picture, is_roof, roof)))
        is_sky = ~solid
        for part in parts:
            self.paint(picture, solid, *part, is_sky)
        self.paint_stars(picture, solid, seconds, leaving)
        picture[~solid] = 0
        self.update_cells(picture, solid)
        return {}, self.glyphs, self.sky_glow(lights)

    # Each layer moved down by so many blocks, one in front of the other
    def slide(self, layers):
        picture, solid = np.zeros_like(self.look), np.zeros(self.kind.shape, bool)
        for look, is_there, below in layers:
            shown = is_there[: max(0, self.height - below)]
            picture[below:][shown] = look[: len(shown)][shown]
            solid[below:] |= shown
        return picture, solid

    # Only in cells without a spark, each slowly brighter and dimmer
    def paint_stars(self, picture, solid, seconds, leaving):
        down, across = self.star_spots
        busy = solid.reshape(self.lines, 4, self.columns, 2).any(axis=(1, 3))[down // 4, across // 2]
        level = np.clip((seconds - self.star_enters) / 0.6, 0, 1) * np.clip((3 - leaving) / 0.5, 0, 1)
        level = np.round(level * (0.75 + 0.25 * np.sin(self.star_pace * seconds + self.star_phase)) * 12) / 12
        shown = ~busy & (level > 0)
        picture[down[shown], across[shown]] = mix(rgb(NIGHT), self.star_looks, level[:, None])[shown]
        solid[down[shown], across[shown]] = True

    # How bright each column is and in which color, a few times a second as it changes many cells
    def light_up(self, seconds, lights):
        moment = int(seconds * 15)
        if moment == self.light_moment:
            return
        self.light_moment = moment
        total, color = np.full(self.columns, 1e-6, np.float32), np.zeros((self.columns, 3), np.float32)
        for look, middle, _, strength in lights:
            near = strength * np.maximum(0.3, 1.25 - np.abs(np.arange(self.columns) * 2 + 1 - middle) / LIGHT_REACH)
            total += near
            color += near[:, None] * look
        self.light = np.round(color / total[:, None] / 8).repeat(2, axis=0) * 8
        self.bright = np.round(np.minimum(1, total) * 12).repeat(2)[:, None] / 12

    # What each pigeon does now, and whether it blinks
    def poses_at(self, seconds, leaving):
        # The hungry one eats, each time it looks up it has a piece in its beak, the last one it swallows
        turn = seconds % 6.2
        is_up = turn > 4.4 or 0.9 < turn < 1.15 or 1.8 < turn < 2.05 or 3.1 < turn < 3.4
        return (
            ("watching", seconds % 4.7 < 0.15),
            ("swallowing" if turn > 5 else "holding" if is_up else "picking", 5.2 < turn < 5.35),
            ("awake" if leaving > 0.35 else "breathing" if seconds % 3.8 < 1.7 else "resting", False),
        )

    # A pigeon with a calm tone behind its edges, so they stay clear: rows, columns, colors and how much light each catches
    def prepare(self, number, pose):
        name, blinks = pose
        drawings = {
            "watching": WATCHING, "picking": PICKING, "swallowing": SWALLOWING, "holding": HOLDING,
            "resting": RESTING, "breathing": BREATHING, "awake": AWAKE,
        }  # fmt: skip
        bird = read_bird(drawings[name])
        if blinks:
            lowest = max(down for (_, down), letter in bird.items() if letter == "k")
            bird = {spot: "h" if letter == "k" and spot[1] < lowest else letter for spot, letter in bird.items()}
        left, top = SPOTS[number][0] + self.left, SPOTS[number][1] + self.top
        bird = {(left + across, top + down): letter for (across, down), letter in bird.items()}
        spots = []
        for column, row in {(across // 2, down // 4) for across, down in bird}:
            cell = [(column * 2 + side, row * 4 + low) for low in range(4) for side in (0, 1)]
            cell = [spot for spot in cell if 0 <= spot[0] < self.width and 0 <= spot[1] < self.height]
            behind = [spot for spot in cell if spot not in bird and self.kind[spot[1], spot[0]]]
            if behind:
                # The most common tone there, darker if it's the city
                looks = [tuple(self.look[down, across]) for across, down in behind]
                tone = max(looks, key=looks.count)
                across, down = behind[looks.index(tone)]
                is_snow, tone = self.kind[down, across] == ROOF, np.array(tone, np.float32)
                tone = tone if is_snow else mix(tone, rgb(0x1C1A38), 0.4)
                spots += [(low, side, *tone, self.shine[down, across] * is_snow, 0) for side, low in behind]
            for across, down in cell:
                if (across, down) in bird:
                    letter = bird[across, down]
                    spots.append((down, across, *rgb(FEATHERS[letter]), 0.95 if letter == "r" else 0, 1))
        down, across, red, green, blue, shine, is_bird = np.array(spots, np.float32).reshape(-1, 7).T
        return down.astype(int), across.astype(int), np.stack([red, green, blue], axis=1), shine[:, None], is_bird > 0

    # While it slides, the city moves behind it, so then only its own blocks go along
    def paint_bird(self, picture, is_roof, number, pose, is_sliding):
        if (number, pose) not in self.poses:
            self.poses[number, pose] = self.prepare(number, pose)
        down, across, look, shine, is_bird = self.poses[number, pose]
        look = mix(look, self.light[across], shine * self.bright[across])
        if is_sliding:
            down, across, look = down[is_bird], across[is_bird], look[is_bird]
        picture[down, across] = look
        is_roof[down, across] = True

    # Kitty can show two colors in a full cell and one beside empty blocks. Only what changed is worked out again
    def update_cells(self, picture, solid):
        blocks = np.concatenate([np.round(picture), solid[..., None]], axis=2).astype(np.uint8)
        blocks = blocks.reshape(self.lines, 4, self.columns, 2, 4).transpose(0, 2, 1, 3, 4).reshape(self.lines, self.columns, 8, 4)
        rows, columns = np.nonzero((blocks != self.shown).any(axis=(2, 3)))
        self.shown = blocks
        if not len(rows):
            return
        looks, lit = blocks[rows, columns, :, :3].astype(np.float32), blocks[rows, columns, :, 3] > 0
        apart = np.sqrt(((looks[:, :, None] - looks[:, None]) ** 2).sum(axis=3))
        full, everyone = lit.all(axis=1), np.arange(len(rows))
        pair = PAIRS[np.minimum(apart[:, PAIRS[:, 0]], apart[:, PAIRS[:, 1]]).sum(axis=2).argmin(axis=1)]
        alone = np.where(lit, (apart * lit[:, None]).sum(axis=2), 1e9).argmin(axis=1)
        first = np.where(full, pair[:, 0], alone)
        filled = np.where(full[:, None], apart[everyone, pair[:, 1]] < apart[everyone, pair[:, 0]], lit)
        packed = (looks @ np.array([65536, 256, 1], np.float32)).astype(int)
        front = np.where(full, packed[everyone, pair[:, 1]], packed[everyone, first])
        bits = filled @ (1 << np.arange(8))
        for column, row, is_full, some, color, behind in zip(
            columns.tolist(), rows.tolist(), full.tolist(), bits.tolist(), front.tolist(), packed[everyone, first].tolist()
        ):
            if is_full:
                self.glyphs[column, row] = 1, color, CHARACTERS[some], behind
            elif some:
                self.glyphs[column, row] = 1, color, CHARACTERS[some]
            else:
                self.glyphs.pop((column, row), None)

    # Fireworks tint the whole sky, faintly and in one color, led by the brightest. Separate glows would have a seam
    def sky_glow(self, lights):
        glow, color, shares = np.zeros((self.lines, self.columns), np.float32), np.zeros(3), 1e-9
        for look, middle, high, strength in lights:
            away = np.hypot(self.cell_across - middle, (self.cell_down - high) * 1.2) / GLOW_REACH
            glow = np.hypot(glow, 0.24 * strength * np.maximum(0, 1 - away) ** 1.6)
            color += strength**2 * look
            shares += strength**2
        glow = np.round(glow * 64) / 64
        glow[(self.shown[..., 3] > 0).all(axis=2)] = 0
        rows, columns = np.nonzero(glow)
        # Kept vivid, as a plain mix of colors is gray
        mixed = color / shares
        mixed = np.clip(255 - (mixed.max() - mixed) * min(2, 150 / max(1, np.ptp(mixed))), 0, 255)
        red, green, blue = mixed.astype(int).tolist()
        return red << 16 | green << 8 | blue, dict(zip(zip(columns.tolist(), rows.tolist()), glow[rows, columns].tolist()))
