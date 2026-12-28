-- iTerm Pane Management Mode for Hammerspoon
-- Source this from ~/.rc/hammerspoon/init.lua:
--   local iterm = require("iterm.hammerspoon.iterm")
--   iterm.setup()

local M = {}

-- Configuration
M.config = {
    -- CLI command - use full path to venv
    cli = os.getenv("HOME") .. "/.rc/iterm/.venv/bin/itp",
    -- Mode activation hotkey (global): {modifiers, key}
    mode_hotkey = { {"alt", "shift"}, "t" },
    -- Mode activation from window mgmt mode
    mode_key_in_wm = "T",
}

-- Mode state
local itermMode = nil
local modeIndicators = {}
local itermChooser = nil

-- Command definitions for omnibar
local commands = {
    { text = "Stack (2-pane)", subText = "Claude on top, shell below [s]", cmd = "stack" },
    { text = "Stack (3-pane dev)", subText = "Claude + dev server + shell [S]", cmd = "stack --dev" },
    { text = "Unstack", subText = "Collapse to single pane [u]", cmd = "unstack" },
    { text = "Info", subText = "Show pane layout info [i]", cmd = "info" },
    { text = "Focus Column 1", subText = "Focus leftmost column [1]", cmd = "focus 0" },
    { text = "Focus Column 2", subText = "[2]", cmd = "focus 1" },
    { text = "Focus Column 3", subText = "[3]", cmd = "focus 2" },
    { text = "Focus Column 4", subText = "[4]", cmd = "focus 3" },
    { text = "Broadcast ON", subText = "Input to all panes in column [b]", cmd = "broadcast" },
    { text = "Broadcast OFF", subText = "Disable column broadcast [B]", cmd = "broadcast --off" },
    { text = "Start Claude", subText = "Send 'claude' to pane [c]", cmd = 'send "claude"' },
    { text = "Continue Claude", subText = "Send 'claude -c' to pane [C]", cmd = 'send "claude -c"' },
    { text = "Start Dev Server", subText = "Send 'npm run dev' [d]", cmd = 'send "npm run dev"' },
    { text = "Switch Project", subText = "Switch column to new directory [p]", cmd = "_prompt_switch" },
}

-- Special command handler for prompts
local function handleSpecialCommand(cmd)
    if cmd == "_prompt_switch" then
        local button, dir = hs.dialog.textPrompt(
            "Switch Project",
            "Enter directory path (e.g., ~/c/myproject):",
            "~/c/",
            "Switch", "Cancel"
        )
        if button == "Switch" and dir and dir ~= "" then
            dir = dir:gsub("^~", os.getenv("HOME"))
            return "switch '" .. dir .. "'"
        end
        return nil  -- Cancelled
    end
    return cmd
end

-- Helper: Check if daemon is running
local function daemonRunning()
    local output = hs.execute(M.config.cli .. " server status 2>&1", true)
    return output and output:find("running") ~= nil
end

-- Helper: Ensure daemon is running
local function ensureDaemon()
    if not daemonRunning() then
        -- Start daemon in background
        hs.task.new("/bin/bash", nil, { "-c", M.config.cli .. " server start &" }):start()
        hs.timer.usleep(500000)  -- Wait 500ms for daemon to start
    end
end

-- Helper: Run itp command
local function itp(args)
    local cmd = M.config.cli .. " " .. args
    hs.execute(cmd, true)  -- true = use user's shell
end

-- Helper: Create and show the omnibar/chooser
local function showChooser()
    if itermChooser then
        itermChooser:delete()
    end

    itermChooser = hs.chooser.new(function(choice)
        if choice then
            local cmd = handleSpecialCommand(choice.cmd)
            if cmd then
                itp(cmd)
            end
        end
    end)

    itermChooser:choices(commands)
    itermChooser:placeholderText("Search iTerm commands...")
    itermChooser:searchSubText(true)
    itermChooser:width(40)  -- percentage of screen
    itermChooser:rows(10)
    itermChooser:bgDark(true)
    itermChooser:show()
end

-- Helper: Create mode indicator on each screen
local function showModeIndicator()
    local daemonStatus = daemonRunning() and "●" or "○"
    local statusColor = daemonRunning() and { green = 0.8, red = 0.2, blue = 0.2 } or { white = 0.5 }

    for _, screen in ipairs(hs.screen.allScreens()) do
        local frame = screen:frame()
        local canvas = hs.canvas.new({
            x = frame.x + frame.w / 2 - 175,
            y = frame.y + 50,
            w = 350,
            h = 70,
        })
        canvas:appendElements({
            {
                type = "rectangle",
                fillColor = { red = 0.1, green = 0.3, blue = 0.5, alpha = 0.9 },
                roundedRectRadii = { xRadius = 10, yRadius = 10 },
            },
            {
                type = "text",
                text = "🖥️ iTERM PANE MODE",
                textColor = { white = 1 },
                textSize = 18,
                textAlignment = "center",
                frame = { x = 0, y = "5%", w = "100%", h = "50%" },
            },
            {
                type = "text",
                text = "s stack  p switch  b broadcast  ? help  ␣ search",
                textColor = { white = 0.7 },
                textSize = 11,
                textAlignment = "center",
                frame = { x = 0, y = "55%", w = "100%", h = "40%" },
            },
        })
        canvas:show()
        table.insert(modeIndicators, canvas)
    end
end

local function hideModeIndicator()
    for _, canvas in ipairs(modeIndicators) do
        canvas:delete()
    end
    modeIndicators = {}
end

-- Setup the modal hotkey mode
function M.setup(windowMgmtMode)
    itermMode = hs.hotkey.modal.new(table.unpack(M.config.mode_hotkey))

    function itermMode:entered()
        showModeIndicator()
        -- Start daemon in background if not running (don't block mode entry)
        if not daemonRunning() then
            hs.alert.show("Starting iTerm daemon...", 1.5)
            -- Run daemon in background with nohup, detached from this process
            hs.execute("nohup " .. M.config.cli .. " server start >/dev/null 2>&1 &", true)
            -- Check periodically if it's ready
            hs.timer.doAfter(0.5, function()
                if daemonRunning() then
                    hs.alert.show("Daemon ready ✓", 1)
                end
            end)
            hs.timer.doAfter(1.5, function()
                if daemonRunning() then
                    hs.alert.show("Daemon ready ✓", 1)
                end
            end)
        end
    end

    function itermMode:exited()
        hideModeIndicator()
    end

    -- Exit mode
    itermMode:bind("", "escape", function() itermMode:exit() end)
    itermMode:bind({"alt", "shift"}, "t", function() itermMode:exit() end)

    -- Stack operations
    itermMode:bind("", "s", function()
        itp("stack")
        itermMode:exit()
    end)
    itermMode:bind({"shift"}, "s", function()
        itp("stack --dev")
        itermMode:exit()
    end)
    itermMode:bind("", "u", function()
        itp("unstack")
        itermMode:exit()
    end)

    -- Column focus (1-9)
    for i = 1, 9 do
        itermMode:bind("", tostring(i), function()
            itp("focus " .. (i - 1))  -- 0-indexed
        end)
    end

    -- Broadcast to column (toggle)
    itermMode:bind("", "b", function()
        itp("broadcast")
        hs.alert.show("Broadcast ON (column)", 2)
    end)
    itermMode:bind({"shift"}, "b", function()
        itp("broadcast --off")
        hs.alert.show("Broadcast OFF", 2)
    end)

    -- Quick commands
    itermMode:bind("", "c", function()
        itp('send "claude"')
        itermMode:exit()
    end)
    itermMode:bind({"shift"}, "c", function()
        itp('send "claude -c"')
        itermMode:exit()
    end)
    itermMode:bind("", "d", function()
        itp('send "npm run dev"')
        itermMode:exit()
    end)

    -- Info (async to avoid blocking)
    itermMode:bind("", "i", function()
        itermMode:exit()
        hs.alert.show("Fetching pane info...", 1)
        -- Run async to avoid blocking Hammerspoon
        hs.task.new("/bin/bash", function(exitCode, stdOut, stdErr)
            if exitCode == 0 then
                hs.alert.show(stdOut, 8)
            else
                hs.alert.show("Error: " .. (stdErr or "unknown"), 5)
            end
        end, { "-c", M.config.cli .. " info" }):start()
    end)

    -- Omnibar/Chooser (space or / to open searchable command list)
    itermMode:bind("", "space", function()
        itermMode:exit()
        showChooser()
    end)
    itermMode:bind("", "/", function()
        itermMode:exit()
        showChooser()
    end)

    -- Switch project: prompt for directory
    itermMode:bind("", "p", function()
        itermMode:exit()
        -- Prompt for directory
        local button, dir = hs.dialog.textPrompt(
            "Switch Project",
            "Enter directory path (e.g., ~/c/myproject):",
            "~/c/",
            "Switch", "Cancel"
        )
        if button == "Switch" and dir and dir ~= "" then
            -- Expand ~ to home directory
            dir = dir:gsub("^~", os.getenv("HOME"))
            hs.task.new("/bin/bash", function(exitCode, stdOut, stdErr)
                if exitCode == 0 then
                    hs.alert.show("Switched to: " .. dir, 3)
                else
                    hs.alert.show("Error: " .. (stdErr or "unknown"), 5)
                end
            end, { "-c", M.config.cli .. " switch '" .. dir .. "'" }):start()
        end
    end)

    -- Switch project without starting claude
    itermMode:bind({"shift"}, "p", function()
        itermMode:exit()
        local button, dir = hs.dialog.textPrompt(
            "Switch Project (no claude)",
            "Enter directory path:",
            "~/c/",
            "Switch", "Cancel"
        )
        if button == "Switch" and dir and dir ~= "" then
            dir = dir:gsub("^~", os.getenv("HOME"))
            hs.task.new("/bin/bash", function(exitCode, stdOut, stdErr)
                if exitCode == 0 then
                    hs.alert.show("Switched to: " .. dir, 3)
                else
                    hs.alert.show("Error: " .. (stdErr or "unknown"), 5)
                end
            end, { "-c", M.config.cli .. " switch --no-claude '" .. dir .. "'" }):start()
        end
    end)

    -- Help: show available commands (shift+/ = ?)
    itermMode:bind({"shift"}, "/", function()
        local help = [[iTerm Pane Mode:
s     Stack (2-pane)
S     Stack (3-pane dev)
u     Unstack
1-9   Focus column
b     Broadcast ON (column)
B     Broadcast OFF
c     Start claude
C     Continue claude
d     npm run dev
p     Switch project
P     Switch (no claude)
i     Pane info
space Omnibar search
?     This help
Esc   Exit]]
        hs.alert.show(help, 8)
    end)

    -- If a window management mode is passed, add binding to enter iTerm mode from it
    if windowMgmtMode then
        -- shift-I: enter iTerm mode (I for iTerm; shift-T is taken for throw-left)
        windowMgmtMode:bind({"shift"}, "i", function()
            windowMgmtMode:exit()
            itermMode:enter()
        end)
        -- ctrl-I: open iTerm omnibar directly
        windowMgmtMode:bind({"ctrl"}, "i", function()
            windowMgmtMode:exit()
            showChooser()
        end)
    end

    -- Also expose chooser as a module function for direct binding
    M.showChooser = showChooser

    return itermMode
end

-- Test function for debugging
function M.test()
    print("iTerm mode module loaded")
    print("CLI command: " .. M.config.cli)
    return true
end

return M
