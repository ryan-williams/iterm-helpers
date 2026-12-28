# iTerm Pane Management

Python CLI and Hammerspoon integration for managing iTerm2 panes, layouts, and commands.

## Overview

This module provides:
1. **Python CLI** (`iterm-pane` or `itp`) for iTerm2 pane operations via the iTerm2 Python API
2. **Hammerspoon integration** for hotkey-driven pane management
3. **Preset layouts** for common development workflows (Claude + shell stacks)

## Architecture

```
~/.rc/iterm/
├── CLAUDE.md           # This file
├── pyproject.toml      # UV project config
├── src/
│   └── iterm_pane/
│       ├── __init__.py
│       ├── cli.py      # Click CLI entry point
│       ├── api.py      # iTerm2 API wrapper (async)
│       ├── layouts.py  # Preset layout definitions
│       └── actions.py  # High-level action implementations
├── hammerspoon/
│   └── iterm.lua       # HS mode and keybindings (sourced by ~/.rc/hammerspoon/init.lua)
└── README.md
```

## Core Concepts

### Pane Stacks

A "pane stack" is a vertical arrangement within a single iTerm2 pane:

**2-pane stack** (Claude workflow):
```
┌─────────────────┐
│     claude      │  ← Top: Claude session (larger)
├─────────────────┤
│      shell      │  ← Bottom: Shell for git/inspection
└─────────────────┘
```

**3-pane stack** (webapp workflow):
```
┌─────────────────┐
│     claude      │  ← Top: Claude session
├─────────────────┤
│ npm run │ shell │  ← Bottom: dev server + shell
└─────────────────┘
```

### Typical Wide-Monitor Layout

```
┌──────────┬──────────┬──────────┬──────────┐
│  Stack 1 │  Stack 2 │  Stack 3 │  Stack 4 │
│ (repo A) │ (repo B) │ (repo C) │ (repo D) │
└──────────┴──────────┴──────────┴──────────┘
```

Each vertical "column" is a pane stack, typically associated with one project/repo.

## CLI Commands

Package name: `iterm-pane` (executable: `itp`)

### Stack Operations

```bash
# Transform current pane into a 2-pane Claude+shell stack
itp stack [-d DIR] [-c CLAUDE_ARGS]
itp stack                      # Use current dir, run `claude`
itp stack -d ~/project         # Specific directory
itp stack -c "-c"              # Run `claude -c` (continue)
itp stack -c "-c --chrome"     # Run `claude -c --chrome`

# Transform into 3-pane stack with dev server
itp stack --dev [-d DIR] [-c CLAUDE_ARGS] [--dev-cmd CMD]
itp stack --dev                        # Default: `npm run dev`
itp stack --dev --dev-cmd "pnpm dev"   # Custom dev command

# Transform single pane back from stack (close extra panes)
itp unstack
```

### Pane Movement

```bash
# Move current vertical column left/right within tab
itp move-left
itp move-right

# Move current vertical column to another tab
itp move-to-tab [TAB_INDEX]    # 0-indexed, or creates new tab
itp move-to-tab --new          # Always create new tab

# Swap two vertical columns
itp swap [COLUMN_INDEX]        # Swap with specified column
```

### Layout Operations

```bash
# Create N-column layout in current tab
itp layout [N]
itp layout 4                   # 4 vertical columns

# Apply stack preset to all columns
itp layout 4 --stack           # 4 columns, each with 2-pane stack
itp layout 4 --stack --dev     # 4 columns, each with 3-pane stack

# Query current layout
itp info                       # Show current pane tree structure
itp info --json                # JSON output for scripting
```

### Pane Operations

```bash
# Send command to current pane
itp send "npm run dev"

# Change directory in current pane
itp cd /path/to/dir

# Focus specific pane by index or position
itp focus [INDEX]
itp focus --left               # Leftmost pane
itp focus --right              # Rightmost pane
```

### Tab Titles

`itpt` = `itp title` (alias in `.iterm-rc`).

```bash
# Set the tab's title override (same as Window → Tab → Edit Tab Title; saved with arrangements)
itp title hccs                 # Current tab → "hccs - <active pane name>" (follows focus)
itp title -s hccs              # Static: just "hccs"
itp title -t 2 hccs            # Tab by ID
itp title                      # Print current tab's title
itp title -c                   # Clear override (revert to active pane's title)
itp title -l                   # List all tabs: ID, title, (override|auto), * = current
```

The pane name is the session's `autoName`: whatever title the pane last set by escape sequence, falling back to the profile's session name. With tmux `set-titles on` + `set-titles-string '#S'`, that's the tmux session name, so pane titles and the `<tab> - <pane>` suffix both show it.

## Hammerspoon Integration

### iTerm Mode

A new Hammerspoon mode specifically for iTerm pane management, activated from within the existing window management mode or via a dedicated hotkey.

**Mode Entry**: `alt-shift-t` (global) or `T` (within window mgmt mode)

**Mode Indicator**: Distinct visual overlay ("🖥️ iTERM PANE MODE")

### Keybindings (within iTerm mode)

| Key | Action | Description |
|-----|--------|-------------|
| `s` | `itp stack` | Convert to 2-pane Claude stack |
| `S` | `itp stack --dev` | Convert to 3-pane dev stack |
| `u` | `itp unstack` | Collapse stack to single pane |
| `h` / `←` | `itp move-left` | Move column left |
| `l` / `→` | `itp move-right` | Move column right |
| `H` | `itp swap 0` | Swap with leftmost |
| `L` | `itp swap -1` | Swap with rightmost |
| `t` | `itp move-to-tab --new` | Move to new tab |
| `1-9` | `itp focus N` | Focus Nth column |
| `c` | `itp send "claude"` | Start Claude in focused pane |
| `C` | `itp send "claude -c"` | Continue Claude session |
| `d` | `itp send "npm run dev"` | Start dev server |
| `i` | `itp info` | Show pane info |
| `Escape` / mode key | Exit mode | Return to normal |

### Integration with Parent init.lua

The `~/.rc/hammerspoon/init.lua` should source this module:

```lua
-- At end of init.lua
local iterm = require("iterm.hammerspoon.iterm")
iterm.setup()
```

## iTerm2 Python API Notes

### Prerequisites

1. **Enable Python API**: iTerm2 → Preferences → Magic → Enable Python API
2. **Shell Integration**: Install for accurate directory tracking: `curl -L https://iterm2.com/shell_integration/bash -o ~/.iterm2_shell_integration.bash`

### Key API Patterns

```python
import iterm2

async def main(connection):
    app = await iterm2.async_get_app(connection)
    window = app.current_terminal_window
    tab = window.current_tab
    session = tab.current_session

    # Split vertically (side-by-side)
    right = await session.async_split_pane(vertical=True)

    # Split horizontally (stacked)
    bottom = await session.async_split_pane(vertical=False)

    # Send command
    await session.async_send_text("claude\n")

    # Get working directory (requires shell integration)
    cwd = await session.async_get_variable("path")

    # Query pane tree
    root = tab.root  # Splitter object
    # root.children contains Session or Splitter objects

iterm2.run_until_complete(main)
```

### Running from CLI

Scripts can run externally (not just as iTerm2 scripts):
- First run prompts for permission
- Use `retry=True` in `run_until_complete()` to wait for iTerm2

## Development

```bash
cd ~/.rc/iterm
spd                    # Setup direnv + venv
uv sync                # Install dependencies
```

### Testing

```bash
# Run individual commands
itp info
itp stack --dry-run    # Preview without executing

# Test Hammerspoon integration
hs -c 'require("iterm.hammerspoon.iterm").test()'
```

## Dependencies

- Python 3.11+
- `iterm2` - iTerm2 Python API
- `click` - CLI framework
- `utz` - CLI helpers (optional)

## Implementation Notes

### Pane Tree Navigation

iTerm2 represents pane layouts as a tree:
- `Tab.root` → `Splitter` (vertical or horizontal)
- `Splitter.children` → list of `Session` or nested `Splitter`
- `Splitter.vertical` → `True` means children are side-by-side

To identify "columns" (vertical stacks), traverse the tree looking for top-level horizontal splits, then treat each subtree as a column.

### Preferred Size for Resizing

```python
# Set preferred size, then update layout
session.preferred_size = iterm2.Size(width, height)
await tab.async_update_layout()
```

### Profile Customizations for New Panes

```python
from iterm2 import LocalWriteOnlyProfile, InitialWorkingDirectory

profile = LocalWriteOnlyProfile()
profile.set_initial_directory_mode(InitialWorkingDirectory.INITIAL_WORKING_DIRECTORY_CUSTOM)
profile.set_custom_directory("/path/to/dir")

new_session = await session.async_split_pane(
    vertical=False,
    before=True,
    profile_customizations=profile
)
```

## Future Enhancements

- **Omnibar search**: Quick-switch between pane stacks by directory/project name
- **Session persistence**: Save/restore layouts with associated directories and commands
- **Named layouts**: Define and apply named layout presets (e.g., "4-col-claude", "2-col-dev")
- **Auto-detect projects**: Scan for `package.json`, `pyproject.toml`, etc. to auto-configure dev commands
