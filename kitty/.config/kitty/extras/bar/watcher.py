from time import monotonic

from kitty.fast_data_types import current_focused_os_window_id


# Marks a split you aren't in when its command finishes. kitty clears the mark on focus
def on_cmd_startstop(boss, window, data):
    window.last_cmd_exit_status = data["exit_status"]
    if not data["is_start"]:
        window.on_bell()
        window.command_finished = monotonic()  # tells the bar to check git
    window.tabref().mark_tab_bar_dirty()


# Ends resize and move mode when you go to another terminal, kitty shares one mode between them all
def on_focus_change(boss, window, data):
    if window.os_window_id != current_focused_os_window_id():
        boss.mappings.clear_keyboard_modes()
