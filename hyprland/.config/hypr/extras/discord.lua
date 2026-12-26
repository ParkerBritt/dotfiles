-- Discord (Vesktop) in its own special workspace, started hidden at login
local mod = require("constants").mod

hl.on("hyprland.start", function()
    hl.exec_cmd("flatpak run dev.vencord.Vesktop")
end)

hl.bind(mod .. " + D",         hl.dsp.workspace.toggle_special("discord"),              { description = "Toggle Discord" })
hl.bind(mod .. " + SHIFT + D", hl.dsp.window.move({ workspace = "special:discord" }), { description = "Move window to Discord workspace" })

-- "silent" stops Vesktop from showing the workspace when it opens
hl.window_rule({
    name = "discord",
    match = { class = "(?i).*vesktop" },
    workspace = "special:discord silent",
})

hl.window_rule({
    name = "discord-border",
    match = { workspace = "special:discord" },
    border_color = "rgb(C78ADA)",
})
