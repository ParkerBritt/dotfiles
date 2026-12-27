# Bottom bar: folder on the left, splits in the middle, git on the right. Modes take over both sides
import os
import subprocess
import time

from kitty.boss import get_boss
from kitty.fast_data_types import GLFW_MOUSE_BUTTON_LEFT, GLFW_PRESS, add_timer, wcswidth
from kitty.tab_bar import as_rgb
from kitty.tabs import TabManager

BAR, PILL, LINE, TEXT, MUTED = 0x1F252E, 0x343C4A, 0x4C566A, 0xFFFFFF, 0xA3ADBF
CAPS = "", ""
SLIDE_SECONDS = 0.12
ALIASES = {"v": "nvim", "vim": "nvim"}
ICONS = {
    "nvim": "",
    "claude": "󰫢",
    "ssh": "󰒋",
    **dict.fromkeys(["python", "python3", "uv"], "󰌠"),
    **dict.fromkeys(["npm", "bun"], "󰎙"),
    **dict.fromkeys(["podman", "podman-compose", "docker", "distrobox"], "󰡨"),
    **dict.fromkeys(["dnf", "apt", "pacman", "yay", "paru", "zypper", "brew", "flatpak"], "󰏗"),
}
TERMINAL, FOLDER, BRANCH = "", "󰉋", ""
CHANGED = 0xF0C884
FINISHED = ("", 0x99C291)
FAILED = ("", 0xE07A84)
MODES = {
    "resize": ("󰡎", "Resize", 0xF0C884, [("hjkl", "move divider"), ("esc", "done")]),
    "move": ("󰓡", "Move", 0xD3A8C6, [("hjkl", "swap split"), ("esc", "done")]),
}

# Keys shown after ctrl+b, and after ctrl+b ?
SHORTCUTS = [("n", "resize"), ("h", "move"), ("?", "more")]
MORE_SHORTCUTS = [("r/d", "split"), ("x", "close"), ("m", "max"), ("s", "find"), ("c", "copy")]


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


def shortcut_pieces():
    # Pick the keys to show
    modes = get_boss().mappings.keyboard_mode_stack
    pressed = modes[-1].sequence_keys if modes else None
    shortcuts = []
    if modes and modes[-1].name == "more":
        shortcuts = MORE_SHORTCUTS
    elif pressed and pressed[0].key == ord("b"):
        shortcuts = SHORTCUTS

    # Draw keycaps
    pieces = []
    for key, name in shortcuts:
        pieces += [piece(CAPS[0], LINE), piece(key, TEXT, LINE, True), piece(CAPS[1], LINE), piece(f" {name} ")]
    return pieces


def get_folder(window):
    folder = window.child.current_cwd or ""
    return "~" if folder == os.path.expanduser("~") else os.path.basename(folder) or folder


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit - 1] + "…"


# Last git check of each folder: time, branch, has changes
checks = {}


def check_git(tab, folder):
    # Run in the background
    command = 'git --no-optional-locks -C "$0" status --porcelain --branch | head -2'
    process = subprocess.Popen(["sh", "-c", command, folder], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def collect(timer):
        if process.poll() is None:
            add_timer(collect, 0.05, False)
            return

        # First line is the branch, a second one means changes
        branch, *changes = process.communicate()[0].splitlines() or [""]
        branch = branch[3:].removeprefix("No commits yet on ").split("...")[0].split(" ")[0]
        checks[folder] = time.monotonic(), branch, bool(changes)
        tab.mark_tab_bar_dirty()

    add_timer(collect, 0.01, False)


def side_pieces(tab):
    window = tab.windows.active_group.windows[-1]
    folder = window.child.current_cwd
    if not folder:
        return [], []

    # Check git after a command, or if the last check is old
    now = time.monotonic()
    checked, branch, changed = checks.get(folder, (0, "", False))
    if checked < max(now - 5, getattr(window, "command_finished", 0)):
        checks[folder] = now, branch, changed
        check_git(tab, folder)

    # Folder on the left, branch on the right
    right = [piece(f"{BRANCH} {shorten(branch, 20)}")] if branch else []
    if changed:
        right.append(piece(" ●", CHANGED))
    return [piece(f"{FOLDER} {shorten(get_folder(window), 20)}")], right


def get_label(window):
    # Folder, if nothing has run yet
    words = window.last_cmd_cmdline.split()
    if not words:
        return TERMINAL, get_folder(window) if window.at_prompt else window.title

    # Title, if the program set its own (fish's starts with the command)
    program = ALIASES.get(words[0], words[0])
    name = " ".join(words).removeprefix("sudo ").split()[0]
    icon = TERMINAL if window.at_prompt else ICONS.get(ALIASES.get(name, name), TERMINAL)
    if not window.at_prompt and not window.title.startswith(words[0]):
        return icon, window.title

    # Last command
    return icon, " ".join([program, *words[1:]])


def split_pieces(tab, columns):
    # Fit labels
    groups = tab.windows.groups
    limit = max(4, min(30, columns // len(groups) - 10))
    pieces, places = [], []
    for group in groups:
        window = group.windows[-1]
        icon, label = get_label(window)
        current = group is tab.windows.active_group

        # Add icon and label
        left = width(pieces)
        pieces += [piece(f"  {icon}  "), piece(f"{shorten(label, limit)} ", TEXT if current else MUTED, bold=current)]
        if window.needs_attention:
            mark, color = FAILED if window.last_cmd_exit_status else FINISHED
            pieces.append(piece(f"{mark} ", color))
        pieces.append(piece(" "))
        places.append((left, width(pieces), window.id))

        # Add gap
        pieces.append(piece(" "))
    return pieces[:-1], places


# Where the pill is now, on its way to the current split
pills = {}


def slide_pill(tab, target):
    # Start a move when the split changes
    now = time.monotonic()
    group = tab.windows.active_group.id
    old_group, start, began, shown = pills.get(tab.id, (group, target, 0, target))
    if group != old_group:
        start, began = shown, now

    # Ease towards the target
    progress = min(1, (now - began) / SLIDE_SECONDS)
    eased = 1 - (1 - progress) ** 3
    shown = [old + (new - old) * eased for old, new in zip(start, target)]
    pills[tab.id] = group, start, began, shown

    # Ask for the next frame
    if progress < 1:
        add_timer(lambda timer: tab.mark_tab_bar_dirty(), 0.014, False)
    return [round(edge) for edge in shown]


def add_pill(pieces, left, right):
    result, column = [], 0
    for text, color, back, bold in pieces:
        for letter in text:
            # Round the ends, unless they are over a letter
            if column in (left, right - 1) and letter == " ":
                result.append(piece(CAPS[column != left], PILL))
            else:
                result.append(piece(letter, color, PILL if left <= column < right else back, bold))
            column += wcswidth(letter)
    return result


# Replaces kitty's own clicks: left click goes to a split, the rest do nothing
click_places = {}


def click_bar(manager, x, y, button, modifiers, action):
    if button != GLFW_MOUSE_BUTTON_LEFT or action != GLFW_PRESS:
        return
    bar, boss = manager.tab_bar, get_boss()
    column = (x - bar.window_geometry.left) // bar.cell_width
    for left, right, window_id in click_places.get(manager.active_tab.id, []):
        if left <= column < right:
            boss.set_active_window(boss.window_id_map[window_id])


TabManager.handle_tab_bar_mouse = click_bar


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
    center, places = shortcut_pieces(), []
    if not center:
        center, places = split_pieces(tab, screen.columns - 2 * max(width(left), width(right)))
        current = tab.windows.groups.index(tab.windows.active_group)
        center = add_pill(center, *slide_pill(tab, places[current][:2]))
    start = max(0, (screen.columns - width(center)) // 2)
    click_places[tab.id] = [(start + first, start + last, window_id) for first, last, window_id in places]

    # Show folder and git if there is room
    if places and not left:
        left, right = side_pieces(tab)
        if start < max(width(left), width(right)) + 3:
            left, right = [], []

    # Draw
    draw(screen, 1, left)
    draw(screen, start, center)
    draw(screen, screen.columns - width(right) - 1, right)
    return screen.cursor.x
