# Bottom bar: folder on the left, splits in the middle. Modes take over both sides
import os

from kitty.boss import get_boss
from kitty.fast_data_types import wcswidth
from kitty.tab_bar import as_rgb

BAR, PILL, TEXT, MUTED = 0x1F252E, 0x343C4A, 0xFFFFFF, 0xA3ADBF
CAPS = "\ue0b6", "\ue0b4"
ALIASES = {"v": "nvim", "vim": "nvim"}
ICONS = {"nvim": "\ue6ae", "claude": "\U000f0ae2"}
TERMINAL, FOLDER = "\uf489", "\U000f024b"
FINISHED = ("\uf00c", 0x99C291)
FAILED = ("\uf00d", 0xE07A84)
MODES = {
    "resize": ("\U000f084e", "Resize", 0xF0C884, [("hjkl", "move divider"), ("esc", "done")]),
    "move": ("\U000f04e1", "Move", 0xD3A8C6, [("hjkl", "swap split"), ("esc", "done")]),
}


def piece(text, color=MUTED, back=BAR, bold=False):
    return text, color, back, bold


def mode_pieces():
    mode = MODES.get(get_boss().mappings.current_keyboard_mode_name)
    if not mode:
        return [], []
    icon, name, color, keys = mode
    right = []
    for key, action in keys:
        right += [piece(f"  {key}", color, bold=True), piece(f" {action}")]
    return [piece(f"{icon} {name}", color, bold=True)], right


def get_folder(window):
    folder = window.get_cwd_of_child() or ""
    return "~" if folder == os.path.expanduser("~") else os.path.basename(folder) or folder


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit - 1] + "…"


def get_label(window):
    # Folder, if nothing has run yet
    words = window.last_cmd_cmdline.split()
    if not words:
        return TERMINAL, get_folder(window) if window.at_prompt else window.title

    # Title, if the program set its own (fish's starts with the command)
    program = ALIASES.get(words[0], words[0])
    icon = TERMINAL if window.at_prompt else ICONS.get(program, TERMINAL)
    if not window.at_prompt and not window.title.startswith(words[0]):
        return icon, window.title

    # Last command
    return icon, " ".join([program, *words[1:]])


def split_pieces(tab, columns):
    # Fit labels
    groups = tab.windows.groups
    limit = max(4, min(30, columns // len(groups) - 10))
    pieces = []
    for group in groups:
        window = group.windows[-1]
        icon, label = get_label(window)
        current = group is tab.windows.active_group

        # Add icon and label, on a pill if it's the current split
        back = PILL if current else BAR
        left_end, right_end = CAPS if current else "  "
        pieces += [piece(left_end, PILL), piece(f" {icon}  ", back=back)]
        pieces.append(piece(f"{shorten(label, limit)} ", TEXT if current else MUTED, back, current))
        if window.needs_attention:
            mark, color = FAILED if window.last_cmd_exit_status else FINISHED
            pieces.append(piece(f"{mark} ", color, back))
        pieces += [piece(right_end, PILL), piece(" ")]
    return pieces[:-1]


def width(pieces):
    return sum(wcswidth(text) for text, *_ in pieces)


def draw(screen, start, pieces):
    screen.cursor.x = max(0, start)
    screen.cursor.italic = False
    for text, color, back, bold in pieces:
        screen.cursor.fg, screen.cursor.bg, screen.cursor.bold = as_rgb(color), as_rgb(back), bold
        screen.draw(text)


def draw_tab(draw_data, screen, tab_data, before, max_title_length, index, is_last, extra_data):
    tab = get_boss().tab_for_id(tab_data.tab_id)
    if not (tab_data.is_active and tab and tab.windows.groups):
        return screen.cursor.x

    # Fit the splits between the sides
    left, right = mode_pieces()
    if screen.columns - 2 * width(right) < 13 * len(tab.windows.groups):
        right = []  # no room for the mode's keys
    center = split_pieces(tab, screen.columns - 2 * max(width(left), width(right)))
    start = max(0, (screen.columns - width(center)) // 2)

    # Show the folder if there is room
    if not left:
        folder = [piece(f"{FOLDER} {shorten(get_folder(tab.windows.active_group.windows[-1]), 20)}")]
        if start >= width(folder) + 3:
            left = folder

    # Draw
    draw(screen, 1, left)
    draw(screen, start, center)
    draw(screen, screen.columns - width(right) - 1, right)
    return screen.cursor.x
