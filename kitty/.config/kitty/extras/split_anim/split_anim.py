# Slides new splits open by moving the divider from the edge to its place
from time import monotonic

from kitty.fast_data_types import add_timer, set_window_render_data
from kitty.layout.base import lgd
from kitty.tabs import Tab
from kitty.window import Window

SECONDS = 0.3
FRAME_SECONDS = 0.014

kitty_add_window = Tab._add_window
kitty_set_geometry = Window.set_geometry


def slide(tab, layout, pair, start):
    began, target = monotonic(), pair.bias

    def finish():
        tab.finish_slide = None
        pair.bias = target
        for window in tab:
            window.settled = None

    def step(timer=None):
        if tab.finish_slide is not finish:
            return
        progress = (monotonic() - began) / SECONDS
        is_open = pair.one and pair.two and pair in layout.pairs_root.self_and_descendants()
        if progress < 1 and is_open and tab.current_layout is layout:
            pair.bias = start + (target - start) * (1 - (1 - progress) ** 3)
            add_timer(step, FRAME_SECONDS, False)
        else:
            finish()
        tab.relayout()

    tab.finish_slide = finish
    for window in tab:
        window.settled = window.geometry
    step()


def add_window(tab, window, *args, **kwargs):
    if tab.finish_slide:
        tab.finish_slide()

    # Kitty lays everything out at its final size first, so text and programs only resize once
    kitty_add_window(tab, window, *args, **kwargs)
    layout = tab.current_layout
    group = tab.windows.group_for_window(window)
    if layout.name == "splits" and len(group) == 1:
        pair = layout.pairs_root.pair_for_window(group.id)
        if pair and pair.one and pair.two:
            slide(tab, layout, pair, 0 if pair.one == group.id else 1)


# During a slide only the frame moves, the text inside keeps its final size and offset
def set_geometry(window, geometry):
    settled = window.settled
    if not settled:
        kitty_set_geometry(window, geometry)
        return
    offset, spare = settled.compensatory, geometry.compensatory
    left = geometry.left - spare.left + offset.left
    top = geometry.top - spare.top + offset.top
    right = left + settled.right - settled.left
    bottom = top + settled.bottom - settled.top

    # Squeeze text that doesn't fit yet, unless it only sticks out of the window's right side.
    # Keep at least a pixel, kitty draws empty panes over the whole window
    if geometry.right + geometry.spaces.right < lgd.central.right:
        right = max(left + 1, min(right, geometry.right))
    bottom = max(top + 1, min(bottom, geometry.bottom))
    edges = {"left": left, "top": top, "right": right, "bottom": bottom}
    set_window_render_data(
        window.os_window_id, window.tab_id, window.id, window.screen, *edges.values(), *settled.spaces, *offset
    )

    # The border and the empty space around the text are drawn from this
    wider, taller = geometry.right - right, geometry.bottom - bottom
    window.geometry = settled._replace(
        **edges,
        spaces=settled.spaces._replace(right=geometry.spaces.right + wider, bottom=geometry.spaces.bottom + taller),
        compensatory=offset._replace(right=spare.right + wider, bottom=spare.bottom + taller),
    )


def on_load(boss, data):
    Tab.finish_slide = Window.settled = None
    Tab._add_window = add_window
    Window.set_geometry = set_geometry
