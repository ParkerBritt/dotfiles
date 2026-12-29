# Two rings of dots spread from the middle
from math import hypot

from scene_helpers import blend

SECONDS = 0.8
DOT = "•"
BLUE, LIGHT, WHITE = 0x4F95C8, 0x86BBD8, 0xFFFFFF


# From invisible through blue to white
def shade(strength):
    if strength < 0.5:
        return strength / 0.5, BLUE
    if strength < 0.8:
        return 1, blend(BLUE, LIGHT, (strength - 0.5) / 0.3)
    return 1, blend(LIGHT, WHITE, (strength - 0.8) / 0.2)


# 1 on the ring, fading softly to 0 on both sides
def ring(distance, radius, width):
    near = 1 - abs(distance - radius) / width
    return near * near * (3 - 2 * near) if near > 0 else 0


class Scene:
    # Group the dots by their distance from the middle, measured in rows
    def __init__(self, width, height, dot_width):
        columns, lines = width // 2, height // 4
        ratio = dot_width / 2
        middle, centre = columns / 2, (lines - 1) / 2
        self.reach = hypot(middle * ratio, centre) * 1.2
        self.spots = {}
        for row in range(lines):
            for column in range(0, columns, 2):
                distance = round(hypot((column - middle) * ratio, row - centre) * 5) / 5
                self.spots.setdefault(distance, []).append((column, row))

    # The rings slow down and fade as they spread
    def frame_at(self, seconds):
        progress = seconds / SECONDS
        radius, fade = (1 - (1 - progress) ** 2) * self.reach, 1 - progress**3
        glyphs = {}
        for distance, spots in self.spots.items():
            strength = max(ring(distance, radius, 3.4), ring(distance, radius * 0.55, 2.8) / 2) * fade
            if strength > 0:
                glyphs.update(dict.fromkeys(spots, (*shade(strength), DOT)))
        return {}, glyphs
