-- See https://wiki.hypr.land/configuring/core/autostart/
hl.on("hyprland.start", function()
    hl.exec_cmd("PATH=$HOME/.local/bin:$PATH swww-daemon") -- needs swww in PATH to restore the last wallpaper
    hl.exec_cmd("waybar")
    hl.exec_cmd("nm-applet")
    hl.exec_cmd("kitty -1 --start-as=hidden") -- keeps new terminals fast
end)
