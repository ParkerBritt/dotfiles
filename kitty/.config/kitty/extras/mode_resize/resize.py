# Moves the divider next to the current split: map h kitten extras/mode_resize/resize.py left
from kittens.tui.handler import result_handler


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    tab = boss.active_tab
    layout = tab.current_layout
    if layout.name != "splits":
        return

    # Parse direction
    direction = args[1]
    cells = 2 if direction in ("right", "down") else -2
    edge, other_edge = ("right", "left") if direction in ("left", "right") else ("bottom", "top")

    # Find divider
    window_id = tab.active_window.id
    if not layout.pair_for_window_edge(tab.windows, window_id, edge):
        edge = other_edge

    # Move divider
    layout.modify_size_of_window_edge(tab.windows, window_id, edge, cells)
    tab.relayout()
