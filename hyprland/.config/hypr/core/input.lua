-- See https://wiki.hypr.land/configuring/core/config-options/
hl.config({
    input = {
        kb_layout = "us",
        repeat_rate = 40, -- repeats per second
        repeat_delay = 250, -- ms before repeating starts

        follow_mouse = 1,
        sensitivity = 0.66, -- -1.0 - 1.0, 0 means no modification
        accel_profile = "flat",

        touchpad = {
            natural_scroll = true,
            scroll_factor = 0.2,
        },
    },

    gestures = {
        workspace_swipe_forever = true, -- one swipe can cross several workspaces
    },
})

-- See https://wiki.hypr.land/configuring/core/binds/gestures/
hl.gesture({
    fingers = 3,
    direction = "horizontal",
    action = "workspace",
})
