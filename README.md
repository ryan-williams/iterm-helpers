# iterm helpers

`itp`: a CLI for managing [iTerm2] panes, columns and tab titles, via iTerm2's Python API. Mac-only submodule of [runsascoded/.rc].

## Install

Enable the Python API in iTerm2's settings, then:
```bash
uv tool install -e ~/.rc/iterm
```

## Usage

```bash
itp stack                # Split current pane into Claude (top) + shell (bottom)
itp stack --dev          # Same, plus a dev server pane
itp switch ~/c/project   # Point current column at another project
itp unstack              # Collapse back to one pane
itp move-left            # Move current column (also `move-right`)
itp equalize             # Make columns equal width
itp title hccs           # Set tab title (alias: `itpt`)
itp info                 # Show pane layout
itp server start         # Optional daemon, makes commands faster
```

`itp --help` lists everything. [`hammerspoon/iterm.lua`] adds a [Hammerspoon] mode for these (`alt-shift-t`, then `?` for help); [hammerspoon-files] loads it if this module is checked out. It runs `itp` from `~/.rc/iterm/.venv`, so run `uv sync` here first.

[iTerm2]: https://iterm2.com/
[Hammerspoon]: https://www.hammerspoon.org/
[hammerspoon-files]: https://github.com/ryan-williams/hammerspoon-files
[`hammerspoon/iterm.lua`]: hammerspoon/iterm.lua
[runsascoded/.rc]: https://github.com/runsascoded/.rc
