# Shared by the player and the designs
from functools import cache
from unicodedata import lookup


# 0 to 1 with a soft start and end. For a fade: ease((seconds - start) / length)
def ease(progress):
    progress = min(1, max(0, progress))
    return progress * progress * (3 - 2 * progress)


def blend(first, second, amount):
    channels = [(first >> shift & 255, second >> shift & 255, shift) for shift in (0, 8, 16)]
    return sum(round(start + (end - start) * amount) << shift for start, end, shift in channels)


# Turns a drawing made of text into {(column, row): (character, color)}, with the spaces inside it kept
def read_art(art, colors, color):
    lines = art.strip("\n").split("\n")
    return {
        (column, row): (line[column], colors.get(line[column], color))
        for row, line in enumerate(lines)
        for column in range(len(line) - len(line.lstrip()), len(line))
    }


# What is lit in one frame, in the form the player reads
class Canvas:
    def __init__(self):
        self.dots, self.glyphs = {}, {}

    # The brightest wins where dots overlap
    def light(self, across, down, strength, color):
        spot = round(across), round(down)
        if strength > self.dots.get(spot, (0,))[0]:
            self.dots[spot] = min(1, strength), color

    def write(self, column, row, strength, color, character):
        if strength > 0 and character != " ":
            self.glyphs[column, row] = strength, color, character

    def draw_art(self, art, left, top, strength):
        for (column, row), (character, color) in art.items():
            self.write(left + column, top + row, strength, color, character)


# The solid character that fills these dots of a cell, numbered 1 to 8 by row: octant("1234") is the top half
SHAPES = {
    "": " ", "12345678": "█", "1234": "▀", "5678": "▄", "1357": "▌", "2468": "▐", "13": "▘", "24": "▝", "57": "▖",
    "68": "▗", "1368": "▚", "2457": "▞", "123457": "▛", "123468": "▜", "135678": "▙", "245678": "▟", "78": "▂",
    "345678": "▆", "12": "\U0001FB82", "123456": "\U0001FB85", "1": "\U0001CEA8", "2": "\U0001CEAB",
    "7": "\U0001CEA3", "8": "\U0001CEA0", "35": "\U0001FBE6", "46": "\U0001FBE7",
}


@cache
def octant(spots):
    return SHAPES.get(spots) or lookup(f"BLOCK OCTANT-{spots}")
