-- See https://wiki.hypr.land/configuring/core/monitors/

-- Laptop screen
hl.monitor({ output = "eDP-1", mode = "preferred", position = "0x0", scale = 1.2 })

-- Legacy: XWayland scaling. I removed these for now but add back if X11 apps look blurry or small.
-- hl.config({ xwayland = { force_zero_scaling = true } })
-- hl.env("GDK_SCALE", "2")
