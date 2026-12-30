# Bottom bar: folder on the left, splits in the middle, git on the right. Modes take over both sides
import os
import re
import subprocess
import tempfile
import time
from typing import NamedTuple

from kitty import borders
from kitty.boss import get_boss
from kitty.fast_data_types import (
    DECAWM, GLFW_MOUSE_BUTTON_LEFT, GLFW_PRESS, Screen, add_timer, current_focused_os_window_id,
    redirect_mouse_handling, set_borders_rects, set_window_title_bar_render_data, viewport_for_window, wcswidth,
)
from kitty.tab_bar import as_rgb
from kitty.tabs import TabManager

BAR, PILL, LINE, TEXT, MUTED = 0x1F252E, 0x343C4A, 0x4C566A, 0xFFFFFF, 0xA3ADBF
CAPS = "", ""
SLIDE_SECONDS = 0.16
SWITCH_SECONDS = 0.2
GATHERED = 0.45  # how far into the switch the pill divides
GATHERED_WIDTH = 20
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
KEYBOARD = "󰌌", 0x92B6B4
GREEN, YELLOW, RED, LIGHT = 0x99C291, 0xF0C884, 0xD4878C, 0xC2C8D2
REPO, FILES, COMMIT = "\uf401", "\uf4a5", "\uf417"
CHANGED, NEW, DELETED, RENAMED, CONFLICT = "\uf111", "\uf055", "\uf056", "\uf0a9", "\uf06a"
FETCH_SECONDS = 300
OPEN_FETCH_SECONDS = 10  # the same, when you open the popup
POPUP_WIDTH = 38
POPUP_FILES = 6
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


def get_shortcuts():
    modes = get_boss().mappings.keyboard_mode_stack
    pressed = modes[-1].sequence_keys if modes else None
    if modes and modes[-1].name == "more":
        return MORE_SHORTCUTS
    return SHORTCUTS if pressed and pressed[0].key == ord("b") else []


def get_folder(window):
    folder = window.child.current_cwd or ""
    return "~" if folder == os.path.expanduser("~") else os.path.basename(folder) or folder


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit - 1] + "…"


class File(NamedTuple):
    path: str
    icon: str
    is_staged: bool


class Status(NamedTuple):
    repo: str = ""
    branch: str = ""
    upstream: str = ""
    behind: int = 0
    ahead: int = 0
    files: list = []
    counts: dict = {}  # lines added and removed in each file, only while the popup is open
    commit: str = ""
    fetch_failed: bool = False


# Last git check of each folder: time, status. And when the bar last fetched it
checks, fetches = {}, {}
fetching = set()

# Prints the folder, when the last fetch was and its size (empty if it failed), the status and the last commit
CHECK = """
cd "$0" && root=$(git rev-parse --show-toplevel) && cd "$root" || exit
export GIT_OPTIONAL_LOCKS=0
pwd; printf "\\1"
stat -c "%Y %s" "$(git rev-parse --git-path FETCH_HEAD)" || echo 0 1; printf "\\1"
git status --porcelain --branch -z; printf "\\1"
git log -1 --format="%ct %s"; printf "\\1"
"""
# Lines added and removed, new files need their own diff
COUNT = f"""
git diff HEAD --numstat -z
git ls-files --others --exclude-standard --directory -z | head -z -n {POPUP_FILES} |
    xargs -0 -r -n 1 git -c core.bigFileThreshold=50m diff --no-index --numstat -z -- /dev/null
"""
FETCH = 'timeout 60 git -C "$0" fetch --quiet\n'
NO_PASSWORDS = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "SSH_ASKPASS_REQUIRE": "never"}


def parse_files(entries):
    files = []
    for entry in entries:
        code, path = entry[:2], entry[3:]
        if "U" in code or code in ("AA", "DD"):
            icon = CONFLICT
        elif "D" in code:
            icon = DELETED
        elif code[0] in "?A":
            icon = NEW
        elif "R" in code:
            icon = RENAMED
            next(entries)  # its old name
        else:
            icon = CHANGED
        files.append(File(path, icon, code[0] not in " ?" and code[1] == " " and icon != CONFLICT))
    return sorted(files, key=lambda file: (file.icon != CONFLICT, not file.is_staged))


def parse_counts(entries):
    counts = {}
    for entry in entries:
        added, removed, path = entry.split("\t", 2)
        if not path:
            next(entries)  # its old name
            path = next(entries)
        counts[path] = None if added == "-" else (int(added), int(removed))  # none for binary files
    return counts


def parse_status(output):
    # Gives the status and when the last fetch was
    if "\1" not in output:
        return Status(), 0  # not a git folder
    folder, fetch, status, commit, counts = output.split("\1")
    fetched, size = map(int, fetch.split())
    branch, *entries = status.split("\0")[:-1]
    names = re.match(r"## (?:No commits yet on )?(.+?)(?:\.\.\.(\S+)|\s|$)", branch)
    behind, ahead = (re.search(rf"{word} (\d+)", branch) for word in ("behind", "ahead"))
    return Status(
        os.path.basename(folder.strip()),
        names[1],
        "" if branch.endswith("[gone]") else names[2] or "",
        int(behind[1]) if behind else 0,
        int(ahead[1]) if ahead else 0,
        parse_files(iter(entries)),
        parse_counts(iter(counts.split("\0")[:-1])),
        commit.strip(),
        not size,
    ), fetched


def check_git(tab, folder, fetch_seconds=FETCH_SECONDS, fetch=False):
    # Run in the background, never asking for a password
    command = (FETCH if fetch else "") + CHECK + (COUNT if tab.id in popups else "")
    output = tempfile.TemporaryFile("w+", errors="replace")
    process = subprocess.Popen(
        ["sh", "-c", command, folder],
        stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL,
        env={**os.environ, **NO_PASSWORDS}, start_new_session=True,
    )

    def collect(timer):
        if process.poll() is None:
            add_timer(collect, 0.05, False)
            return
        output.seek(0)
        status, fetched = parse_status(output.read())
        output.close()
        if fetch:
            fetching.discard(folder)
        elif folder in fetching:
            status = status._replace(fetch_failed=False)  # git empties its record until the fetch is done
        checks[folder] = time.monotonic(), status
        tab.mark_tab_bar_dirty()

        # Fetch if the last one is old, to know about new commits on the remote
        if status.upstream and time.time() - max(fetched, fetches.get(folder, 0)) > fetch_seconds:
            fetches[folder] = time.time()
            fetching.add(folder)
            check_git(tab, folder, fetch=True)

    add_timer(collect, 0.01, False)


def get_status(tab):
    folder = tab.windows.active_group.windows[-1].child.current_cwd
    return checks.get(folder, (0, Status()))[1]


def side_pieces(tab):
    window = tab.windows.active_group.windows[-1]
    folder = window.child.current_cwd
    if not folder:
        return [], []

    # Check git after a command, or if the last check is old
    now = time.monotonic()
    checked, status = checks.get(folder, (0, Status()))
    if checked < max(now - 5, getattr(window, "command_finished", 0)):
        checks[folder] = now, status
        check_git(tab, folder)

    # Folder on the left, branch on the right with arrows for the remote and a dot for your files
    right = [piece(f"{BRANCH} {shorten(status.branch, 20)}")] if status.branch else []
    if status.behind:
        right.append(piece(" ↓", RED))
    if status.ahead:
        right.append(piece(" ↑"))
    if status.files:
        right.append(piece(" ●", GREEN if all(file.is_staged for file in status.files) else YELLOW))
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


# How far each tab is from splits (0) to keys (1), when that was, and its keys
switches = {}


def get_switch(tab):
    now, shortcuts = time.monotonic(), get_shortcuts()
    progress, moved, shown = switches.get(tab.id, (0, None, []))
    target = 1 if shortcuts else 0

    # Turn around from where it is if the keys change halfway
    if progress != target:
        step = (now - (moved or now)) / SWITCH_SECONDS
        progress = min(1, progress + step) if target else max(0, progress - step)
        add_timer(lambda timer: tab.mark_tab_bar_dirty(), 0.014, False)
    switches[tab.id] = progress, now if progress != target else None, shortcuts or shown
    return progress, shortcuts or shown


def lerp(old, new, amount):
    return old + (new - old) * amount


def blend(old, new, amount):
    return sum(round(lerp(old >> shift & 255, new >> shift & 255, amount)) << shift for shift in (16, 8, 0))


def put(row, start, pieces, left=0, right=None):
    right = len(row) if right is None else min(right, len(row))
    for text, color, _, bold in pieces:
        for letter in text:
            # Keep what is behind the letter, skip round ends and double-width letters
            if letter != " " and max(0, left) <= start < right and wcswidth(letter) == 1 and row[start][0] not in CAPS:
                row[start] = piece(letter, color, row[start][2], bold)
            start += wcswidth(letter)


def put_pills(row, pills, color):
    filled = {column for left, right in pills for column in range(max(0, left), min(right, len(row)))}
    for column in filled:
        if column - 1 not in filled:
            row[column] = piece(CAPS[0], color)
        elif column + 1 not in filled:
            row[column] = piece(CAPS[1], color)
        else:
            row[column] = piece(" ", back=color)


def gather_splits(row, center, places, current, gather):
    # Move the pill to the middle
    old_left, old_right = places[current]
    middle = (len(row) - GATHERED_WIDTH + 1) // 2
    left = round(lerp(old_left, middle, gather))
    right = round(lerp(old_right, middle + GATHERED_WIDTH, gather))
    color = blend(PILL, LINE, gather)
    put_pills(row, [(left, right)], color)

    # Slide the other labels in under it
    first, last = places[0][0], places[-1][1]
    put(row, first + left - old_left + round(gather * (old_left - first)), center, right=left)
    put(row, first + right - old_right - round(gather * (last - old_right)), center, left=right)

    # Fade its own label
    label = [piece(text, blend(ink, color, gather), bold=bold) for text, ink, _, bold in center]
    put(row, first + left - old_left, label, left, min(right, left + old_right - old_left) - 2)


def fan_keys(row, shortcuts, fan):
    # Divide the pill into keycaps
    middle = (len(row) - GATHERED_WIDTH + 1) // 2
    column = (len(row) - sum(len(key) + len(name) + 4 for key, name in shortcuts)) // 2
    share = GATHERED_WIDTH / len(shortcuts)
    keycaps = []
    for index, (key, name) in enumerate(shortcuts):
        size = len(key) + 2
        left = round(lerp(middle + share * index, column, fan))
        keycaps.append((left, left + round(lerp(max(size, share), size, min(1, fan * 2)))))
        column += size + len(name) + 2
    put_pills(row, keycaps, LINE)

    # Unroll the names from them
    ends = [left - 1 for left, _ in keycaps[1:]] + [len(row)]
    for (key, name), (left, right), end in zip(shortcuts, keycaps, ends):
        put(row, left + (right - left - len(key)) // 2, [piece(key, blend(LINE, TEXT, fan), bold=True)])
        put(row, right + 1, [piece(name)], right=min(end, right + 1 + round(len(name) * fan)))


def switch_pieces(columns, left, center, right, places, current, shortcuts, progress):
    # Splits gather in the middle, then keys fan out
    row = [piece(" ")] * columns
    if progress < GATHERED:
        gather_splits(row, center, places, current, (progress / GATHERED) ** 2)
    else:
        fan_keys(row, shortcuts, 1 - ((1 - progress) / (1 - GATHERED)) ** 3)

    # Sides slide out, then the keyboard slides in
    away = min(1, progress * 2) ** 2
    put(row, 1 - round(away * (width(left) + 1)), left)
    put(row, columns - width(right) - 1 + round(away * (width(right) + 1)), right)
    if progress > 0.5:
        icon, color = KEYBOARD
        put(row, round(lerp(1, -2, (2 - 2 * progress) ** 3)), [piece(icon, color, bold=True)])
    return row


def get_age(seconds):
    minutes = int(time.time() - seconds) // 60
    for size, name in ((1440, "d"), (60, "h"), (1, "min")):
        if minutes >= size:
            return f"{minutes // size} {name} ago"
    return "just now"


def count_columns(files, counts):
    # Lines added and removed in two left aligned columns, or a note over both
    lines = [counts.get(file.path, (0, 0)) for file in files]
    added = [f"+{pair[0]}" if pair and pair[0] else "" for pair in lines]
    removed = [f"-{pair[1]}" if pair and pair[1] else "" for pair in lines]
    added_width = max(map(len, added))
    if added_width and any(removed):
        added_width += 1  # gap

    columns = []
    for file, pair, more, less in zip(files, lines, added, removed):
        if file.icon == CONFLICT:
            columns.append([piece("conflict", RED)])
        elif pair is None:
            columns.append([piece("binary")])
        else:
            columns.append([piece(more.ljust(added_width), GREEN), piece(less, RED)])
    widest = max(map(width, columns))
    return [[*pieces, piece(" " * (widest - width(pieces)))] for pieces in columns]


def file_row(file, right):
    # Only the name, folders keep their slash
    color = RED if file.icon == CONFLICT else GREEN if file.is_staged else YELLOW
    name = re.search(r"[^/]*/?$", file.path)[0]
    return [piece(f"{file.icon} ", color), piece(shorten(name, POPUP_WIDTH - 7 - width(right)), LIGHT)], right


def popup_rows(status, limit):
    # Each row has a left and a right side
    space = POPUP_WIDTH - 6
    branch = shorten(status.branch, space - 8)
    rows = [
        ([piece(f"{BRANCH} {branch}", TEXT, bold=True)], [piece(shorten(status.repo, space - len(branch) - 1))]),
        (
            [piece(f"{REPO} {shorten(status.upstream or 'not on a remote', space - 13)}")],
            [piece("fetch failed", RED)] if status.upstream and status.fetch_failed else [],
        ),
    ]

    # What there is to do
    remote = [("↓ To pull", status.behind, RED), ("↑ To push", status.ahead, TEXT)]
    remote = [
        ([piece(label)], [piece(f"{number} commit{'s' * (number > 1)}", color)])
        for label, number, color in remote if number
    ]
    if remote:
        rows += [([], []), *remote]
    files = status.files
    if files:
        staged = sum(file.is_staged for file in files)
        header = [piece(f"{FILES} "), piece("Files", TEXT)]
        shown = files if len(files) <= limit else files[:limit - 1]
        rows += [
            ([], []),
            (header, [piece(f"{staged} / {len(files)} staged", GREEN if staged == len(files) else MUTED)]),
            ([piece("─" * (POPUP_WIDTH - 4), LINE)], []),
            *map(file_row, shown, count_columns(shown, status.counts)),
        ]
        if len(shown) < len(files):
            rows.append(([piece(f"+ {len(files) - len(shown)} more")], []))

    # Otherwise the last commit
    if not remote and not files and status.commit:
        seconds, _, subject = status.commit.partition(" ")
        rows += [
            ([], []),
            ([piece(f"{COMMIT} "), piece("Last commit", TEXT)], [piece(get_age(int(seconds)))]),
            ([piece(shorten(subject, POPUP_WIDTH - 4), LIGHT)], []),
        ]
    return [([], []), *rows, ([], [])]


# The open popup of each tab: the split that draws it, its screen and its edges
popups = {}


def update_popup(tab, is_open):
    # Remove the old one
    was_open = tab.id in popups
    if was_open:
        window_id, screen, _ = popups.pop(tab.id)
        set_window_title_bar_render_data(tab.os_window_id, tab.id, window_id, screen, 0, 0, 0, 0)

    # Place it above the git status, if it fits
    central, _, _, _, cell_width, cell_height = viewport_for_window(tab.os_window_id)
    lines = (central.bottom - central.top) // cell_height
    rows = popup_rows(get_status(tab), max(2, min(POPUP_FILES, lines - 11)))
    right, bottom = central.right - cell_width, central.bottom - cell_height // 2
    left, top = right - POPUP_WIDTH * cell_width, bottom - len(rows) * cell_height
    is_open = is_open and left > central.left and top > central.top
    if is_open:
        screen = Screen(None, len(rows), POPUP_WIDTH, 0, cell_width, cell_height)
        screen.reset_mode(DECAWM)
        for index, (start, end) in enumerate(rows):
            screen.cursor.y = index
            draw(screen, 0, [piece(" " * POPUP_WIDTH)])
            draw(screen, 2, start)
            draw(screen, POPUP_WIDTH - 2 - width(end), end)

        # Kitty has no floating windows, so use the title bar of the newest split, which is drawn last
        window_id = max(group.active_window_id for group in tab.windows.iter_visible_groups())
        edges = left, top, right, bottom
        set_window_title_bar_render_data(tab.os_window_id, tab.id, window_id, screen, *edges)
        popups[tab.id] = window_id, screen, edges

        # Get the newest status when it opens
        if not was_open:
            check_git(tab, tab.windows.active_group.windows[-1].child.current_cwd, OPEN_FETCH_SECONDS)

    # Any click closes it
    redirect_mouse_handling(is_open)
    get_boss().mouse_handler = close_popup if is_open else None
    tab.relayout_borders()


def close_popup(event):
    mappings = get_boss().mappings
    if event.button >= 0 and event.action == GLFW_PRESS or mappings.current_keyboard_mode_name != "git":
        mappings.pop_keyboard_mode_if_is("git")
        redirect_mouse_handling(False)


def set_borders(os_window_id, tab_id, rects):
    if tab_id in popups:
        # Rounded borders are drawn over everything, so make the ones that cross the popup square
        left, top, right, bottom = popups[tab_id][2]
        for index, rect in enumerate(rects):
            overlaps = rect.left < right and rect.right > left and rect.top < bottom and rect.bottom > top
            around = rect.left < left and rect.right > right and rect.top < top and rect.bottom > bottom
            if rect.radius and overlaps and not around:
                rects[index - 4:index + 1] = [*(edge._replace(render=True) for edge in rects[index - 4:index]), rect._replace(radius=0, thickness=0)]

        # Add the popup's own
        color = LINE << 8 | borders.BorderColor.window_bg
        rects.append(borders.Border(left - 1, top - 1, right + 1, bottom + 1, color, render=False, radius=14, thickness=2))
    set_borders_rects(os_window_id, tab_id, rects)


borders.set_borders_rects = set_borders


# Replaces kitty's own clicks: left click goes to a split or opens the git popup, the rest do nothing
click_places = {}


def click_bar(manager, x, y, button, modifiers, action):
    if button != GLFW_MOUSE_BUTTON_LEFT or action != GLFW_PRESS:
        return
    bar, boss = manager.tab_bar, get_boss()
    column = (x - bar.window_geometry.left) // bar.cell_width
    for left, right, window_id in click_places.get(manager.active_tab.id, []):
        if left <= column < right and window_id is None:
            boss.mappings.push_keyboard_mode("git")
        elif left <= column < right:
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
    center, places = split_pieces(tab, screen.columns - 2 * max(width(left), width(right)))
    start = max(0, (screen.columns - width(center)) // 2)
    places = [(start + first, start + last, window_id) for first, last, window_id in places]

    # Show folder and git if there is room
    if not left:
        left, right = side_pieces(tab)
        if start < max(width(left), width(right)) + 3:
            left, right = [], []
        elif right:
            places.append((screen.columns - width(right) - 2, screen.columns, None))

    # Show the popup in git mode
    is_open = get_boss().mappings.current_keyboard_mode_name == "git" and bool(get_status(tab).branch)
    is_open = is_open and tab.os_window_id == current_focused_os_window_id()
    if is_open or tab.id in popups:
        update_popup(tab, is_open)

    # Draw the switch to the keys and back
    current = tab.windows.groups.index(tab.windows.active_group)
    progress, shortcuts = get_switch(tab)
    click_places[tab.id] = [] if progress else places
    if progress:
        pills.pop(tab.id, None)
        spots = [place[:2] for place in places if place[2]]
        draw(screen, 0, switch_pieces(screen.columns, left, center, right, spots, current, shortcuts, progress))
        return screen.cursor.x

    # Draw
    pill = [edge - start for edge in slide_pill(tab, places[current][:2])]
    draw(screen, 1, left)
    draw(screen, start, add_pill(center, *pill))
    if tab.id in popups:
        right = add_pill([piece(" "), *right, piece(" ")], 0, width(right) + 2)
        draw(screen, screen.columns - width(right), right)
    else:
        draw(screen, screen.columns - width(right) - 1, right)
    return screen.cursor.x
