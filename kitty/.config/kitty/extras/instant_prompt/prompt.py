# Draws a saved copy of the prompt before fish has started
import subprocess
from pathlib import Path

from kitty.window import Window

SAVED = Path.home() / ".cache/first_prompt"
STARSHIP_CONFIG = Path.home() / ".config/starship.toml"
HIDE_CURSOR = b"\x1b[?25l"

kitty_resize_child = Window.resize_child


def changed_at(path):
    return path.stat().st_mtime if path.exists() else 0


def save_prompt():
    command = 'starship prompt >"$0.tmp" && mv "$0.tmp" "$0"'
    subprocess.Popen(["sh", "-c", command, SAVED], cwd=Path.home())


# kitty calls this just before it lets the shell start
def resize_child(window, size):
    is_fish = Path(window.child.argv[0]).name == "fish"
    if not window.child_is_launched and is_fish and window.child.cwd == str(Path.home()):
        # Show the saved prompt, each line starting at the left edge
        if SAVED.exists():
            prompt = SAVED.read_bytes().replace(b"\n", b"\r\n")
            window.restored_scrollback = prompt + HIDE_CURSOR

        # Save it again if starship's config changed
        if changed_at(SAVED) <= changed_at(STARSHIP_CONFIG):
            save_prompt()

    return kitty_resize_child(window, size)


def on_load(boss, data):
    Window.resize_child = resize_child
