# iTerm Pane Management

Python CLI and Hammerspoon integration for managing iTerm2 panes, layouts, and commands.

## Overview

This module provides:
1. **Python CLI** (`iterm-pane` or `itp`) for iTerm2 pane operations via the iTerm2 Python API
2. **Hammerspoon integration** for hotkey-driven pane management
3. **Pane stacks** for common development workflows (Claude + shell, optionally + dev server)

## Architecture

```
~/.rc/iterm/
├── CLAUDE.md           # This file
├── README.md
├── .iterm-rc           # `itpt` alias
├── pyproject.toml      # UV project config
├── src/
│   └── iterm_pane/
│       ├── __init__.py
│       ├── cli.py      # Click CLI entry point
│       ├── api.py      # iTerm2 API wrapper (async)
│       ├── actions.py  # High-level action implementations
│       └── daemon.py   # Optional background daemon (`itp server`)
└── hammerspoon/
    └── iterm.lua       # HS mode and keybindings (loaded by ~/.rc/hammerspoon/init.lua)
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

### Columns

```bash
itp move-left                  # Move current column left within tab
itp move-right
itp equalize                   # Make all columns equal width
itp focus 0                    # Focus column by index (0-indexed)
itp focus --left               # Leftmost column (also `--right`)
itp switch ~/c/project         # Interrupt all panes in the column, cd them, restart Claude on top
itp switch -N ~/c/project      # Same, without starting Claude
```

### Pane Operations

```bash
itp send "npm run dev"         # Send command to current pane
itp send-column "git status"   # Send text to every pane in the column, once
itp broadcast                  # Mirror typing to every pane in the column (`-O`: off)
itp cd /path/to/dir            # Change directory in current pane
itp info                       # Show current pane layout (`-j`: JSON)
```

Commands that change panes take `-n` / `--dry-run`.

### Daemon

```bash
itp server start|stop|status   # Keeps an iTerm2 connection open, for faster commands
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

`~/.rc/hammerspoon/init.lua` `dofile`s `hammerspoon/iterm.lua` and calls `setup(k)`, where `k` is its window management modal. It runs `itp` from this directory's `.venv`, and starts the daemon on mode entry if needed.

**Mode entry**: `alt-shift-t` (global), or `shift-i` within window management mode (`ctrl-i` there opens the omnibar directly).

| Key | Action |
|-----|--------|
| `s` / `S` | `itp stack` / `itp stack --dev` |
| `u` | `itp unstack` |
| `1`-`9` | Focus Nth column |
| `b` / `B` | Column broadcast on / off |
| `c` / `C` | Send `claude` / `claude -c` |
| `d` | Send `npm run dev` |
| `p` / `P` | Prompt for a directory and `itp switch` (`P`: without Claude) |
| `i` | Show pane info |
| `space` / `/` | Omnibar |
| `?` | Help |
| `Escape` / `alt-shift-t` | Exit mode |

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

# Reload Hammerspoon after editing iterm.lua (or press alt-r); failures print to its console
hs -c 'hs.reload()'
```

## Dependencies

- Python 3.11+
- `iterm2` - iTerm2 Python API
- `click` - CLI framework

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

- **More column operations**: swap two columns, move a column to another tab, create an N-column layout
- **Omnibar search**: Quick-switch between pane stacks by directory/project name
- **Session persistence**: Save/restore layouts with associated directories and commands
- **Named layouts**: Define and apply named layout presets (e.g., "4-col-claude", "2-col-dev")
- **Auto-detect projects**: Scan for `package.json`, `pyproject.toml`, etc. to auto-configure dev commands
