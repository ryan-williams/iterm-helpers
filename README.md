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

`itp --help` lists everything. [`hammerspoon/iterm.lua`] has optional [Hammerspoon] keybindings; load it from your `init.lua` to enable them.

[iTerm2]: https://iterm2.com/
[Hammerspoon]: https://www.hammerspoon.org/
[`hammerspoon/iterm.lua`]: hammerspoon/iterm.lua
[runsascoded/.rc]: https://github.com/runsascoded/.rc
