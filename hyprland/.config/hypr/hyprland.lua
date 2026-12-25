-- Loads every module in core/, then extras/. Modules can require("constants"), but never each other.
local config_dir = debug.getinfo(1, "S").source:match("^@(.*)/")

for path in io.popen('cd "' .. config_dir .. '" && ls core/*.lua extras/*.lua 2>/dev/null'):lines() do
    require((path:gsub("%.lua$", ""):gsub("/", ".")))
end
