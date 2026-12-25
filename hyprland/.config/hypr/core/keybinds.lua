-- See https://wiki.hypr.land/configuring/core/binds/ for more
local constants = require("constants")
local mod = constants.mod

-- Apps
hl.bind(mod .. " + RETURN", hl.dsp.exec_cmd(constants.terminal),     { description = "Open terminal" })
hl.bind(mod .. " + B",      hl.dsp.exec_cmd(constants.browser),      { description = "Open browser" })
hl.bind(mod .. " + E",      hl.dsp.exec_cmd(constants.file_manager), { description = "Open file manager" })
hl.bind(mod .. " + R",      hl.dsp.exec_cmd(constants.menu),         { description = "Open app launcher" })
hl.bind(mod .. " + P",      hl.dsp.exec_cmd("hyprpicker -a"),        { description = "Pick a colour" })

-- Screenshots
hl.bind(mod .. " + SHIFT + S",        hl.dsp.exec_cmd([[grim -g "$(slurp)" - | wl-copy]]), { description = "Screenshot area to clipboard" })
hl.bind(mod .. " + CTRL + SHIFT + S", hl.dsp.exec_cmd([[grim -g "$(slurp)" ~/Pictures/screenshot-$(date +%Y%m%d-%H%M%S).png]]), { description = "Screenshot area to file" })

-- Session and windows
hl.bind(mod .. " + CTRL + Q",  hl.dsp.exit(),                                    { description = "Exit Hyprland" })
hl.bind(mod .. " + C",         hl.dsp.window.close(),                            { description = "Close window" })
hl.bind(mod .. " + M",         hl.dsp.window.fullscreen({ mode = "maximized" }),  { description = "Maximize window" })
hl.bind(mod .. " + F",         hl.dsp.window.fullscreen({ mode = "fullscreen" }), { description = "Fullscreen window" })
hl.bind(mod .. " + SHIFT + V", hl.dsp.window.float({ action = "toggle" }),       { description = "Toggle floating" })

-- Move focus with mod + arrows or HJKL, swap windows with mod + SHIFT + HJKL
for key, direction in pairs({ H = "left", J = "down", K = "up", L = "right" }) do
    hl.bind(mod .. " + " .. direction,        hl.dsp.focus({ direction = direction }),       { description = "Focus " .. direction })
    hl.bind(mod .. " + " .. key,              hl.dsp.focus({ direction = direction }),       { description = "Focus " .. direction })
    hl.bind(mod .. " + SHIFT + " .. key, hl.dsp.window.swap({ direction = direction }), { description = "Swap window " .. direction })
end

-- Switch workspaces with mod + [0-9], move the active window with mod + SHIFT + [0-9]
for workspace = 1, 10 do
    local key = workspace % 10 -- 10 maps to key 0
    hl.bind(mod .. " + " .. key,         hl.dsp.focus({ workspace = workspace }),       { description = "Go to workspace " .. workspace })
    hl.bind(mod .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = workspace }), { description = "Move window to workspace " .. workspace })
end

-- Previous/next workspace
hl.bind(mod .. " + CTRL + H",   hl.dsp.focus({ workspace = "e-1" }), { description = "Previous workspace" })
hl.bind(mod .. " + CTRL + L",   hl.dsp.focus({ workspace = "e+1" }), { description = "Next workspace" })
hl.bind(mod .. " + mouse_up",   hl.dsp.focus({ workspace = "e-1" }), { description = "Previous workspace" })
hl.bind(mod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }), { description = "Next workspace" })

-- Move/resize windows by dragging with left/right mouse button
hl.bind(mod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true, description = "Move window" })
hl.bind(mod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true, description = "Resize window" })

-- Passthrough: send every key to the focused app until pressed again
hl.bind(mod .. " + F10", hl.dsp.submap("passthrough"), { description = "Disable keybinds" })
hl.define_submap("passthrough", function()
    hl.bind(mod .. " + F10", hl.dsp.submap("reset"), { description = "Re-enable keybinds" })
end)

-- Laptop multimedia keys for volume and LCD brightness
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"), { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),      { locked = true, repeating = true })
hl.bind("XF86AudioMute",        hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),     { locked = true, repeating = true })
hl.bind("XF86AudioMicMute",     hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),   { locked = true, repeating = true })
hl.bind("XF86MonBrightnessUp",  hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"),                  { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown",hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"),                  { locked = true, repeating = true })

-- Requires playerctl
hl.bind("XF86AudioNext",  hl.dsp.exec_cmd("playerctl next"),       { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPlay",  hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPrev",  hl.dsp.exec_cmd("playerctl previous"),   { locked = true })
