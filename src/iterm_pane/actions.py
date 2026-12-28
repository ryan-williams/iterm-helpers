"""High-level actions for pane management."""

from typing import Optional

import iterm2

from . import api

PANE_NAME = r"\(currentSession.autoName)"


async def create_stack(
    connection: iterm2.Connection,
    claude_args: Optional[str] = None,
    dev_cmd: Optional[str] = None,
    directory: Optional[str] = None,
    dry_run: bool = False,
):
    """
    Transform current pane into a Claude+shell stack.

    Creates:
    - Top pane: Claude session (larger)
    - Bottom pane: Shell for git/inspection
    - Optional: Dev server pane (bottom-left)

    Args:
        connection: iTerm2 connection
        claude_args: Arguments to pass to claude command (e.g., "-c", "-c --chrome")
        dev_cmd: If provided, create 3-pane stack with dev server
        directory: Working directory (uses current if not specified)
        dry_run: If True, only print what would be done
    """
    _, _, tab, session = await api.get_current_session(connection)

    # Get current directory if not specified
    if directory is None:
        directory = await api.get_session_cwd(connection, session)

    if dry_run:
        print(f"Would create stack in: {directory or 'current directory'}")
        print(f"  Claude args: {claude_args or '(none)'}")
        print(f"  Dev command: {dev_cmd or '(none)'}")
        return

    # Current session becomes the shell (bottom)
    # Split above for Claude (top)
    claude_session = await api.split_pane_horizontal(
        session,
        before=True,  # Claude goes above
        directory=directory,
    )

    # Start Claude in top pane
    claude_cmd = "claude"
    if claude_args:
        claude_cmd = f"claude {claude_args}"
    await api.send_text(claude_session, claude_cmd)

    # If dev command specified, split the bottom pane
    if dev_cmd:
        # Split current session (shell) vertically
        # Dev server goes left, shell stays right
        dev_session = await api.split_pane_vertical(
            session,
            before=True,  # Dev goes left
            directory=directory,
        )
        await api.send_text(dev_session, dev_cmd)

    # Resize: Claude gets ~70% of height
    claude_session.preferred_size = iterm2.Size(80, 35)
    session.preferred_size = iterm2.Size(80, 15)
    await tab.async_update_layout()


async def unstack(connection: iterm2.Connection, dry_run: bool = False):
    """
    Collapse current stack back to single pane.

    Closes all but one pane in the current column.
    """
    _, _, tab, session = await api.get_current_session(connection)

    col_idx, _ = api.find_session_column(tab, session)
    columns = api.get_columns(tab)
    column = columns[col_idx]

    if len(column) <= 1:
        print("Already a single pane")
        return

    if dry_run:
        print(f"Would close {len(column) - 1} pane(s) in column {col_idx}")
        return

    # Keep current session, close others in this column
    for s in column:
        if s.session_id != session.session_id:
            await api.close_session(s)


async def move_column(
    connection: iterm2.Connection,
    direction: int,
    dry_run: bool = False,
):
    """
    Move current column left (-1) or right (+1).

    Note: iTerm2 doesn't have a direct "move pane" API.
    This is implemented by swapping with adjacent column.
    """
    _, _, tab, session = await api.get_current_session(connection)

    col_idx, _ = api.find_session_column(tab, session)
    columns = api.get_columns(tab)
    num_cols = len(columns)

    target_idx = col_idx + direction
    if target_idx < 0 or target_idx >= num_cols:
        print(f"Cannot move {'left' if direction < 0 else 'right'}: already at edge")
        return

    if dry_run:
        print(f"Would swap column {col_idx} with column {target_idx}")
        return

    # iTerm2 doesn't have swap, but we can work around via:
    # 1. Close current column panes
    # 2. Re-create them at new position
    # This is complex and may lose state - for now, print limitation
    print("Column movement requires manual rearrangement (iTerm2 API limitation)")
    print(f"Current position: column {col_idx + 1} of {num_cols}")


async def get_layout_info(
    connection: iterm2.Connection,
    as_json: bool = False,
):
    """Get and display current pane layout information."""
    import json

    _, window, tab, session = await api.get_current_session(connection)

    columns = api.get_columns(tab)
    current_col, current_pos = api.find_session_column(tab, session)

    info = {
        "window_id": window.window_id,
        "tab_id": tab.tab_id,
        "current_session": session.session_id,
        "current_column": current_col,
        "current_position": current_pos,
        "num_columns": len(columns),
        "columns": [],
    }

    for col_idx, col in enumerate(columns):
        col_info = {
            "index": col_idx,
            "num_panes": len(col),
            "panes": [],
        }
        for pos, s in enumerate(col):
            pane_info = await api.get_pane_info(connection, s)
            col_info["panes"].append({
                "position": pos,
                "session_id": pane_info.session_id,
                "name": pane_info.name,
                "cwd": pane_info.cwd,
                "size": f"{pane_info.cols}x{pane_info.rows}",
            })
        info["columns"].append(col_info)

    if as_json:
        print(json.dumps(info, indent=2))
    else:
        print(f"Window: {window.window_id}")
        print(f"Tab: {tab.tab_id}")
        print(f"Columns: {len(columns)}")
        print()
        for col_idx, col_info in enumerate(info["columns"]):
            marker = " ←" if col_idx == current_col else ""
            print(f"Column {col_idx + 1}{marker}:")
            for pane in col_info["panes"]:
                pos_marker = " *" if col_idx == current_col and pane["position"] == current_pos else ""
                cwd_str = f" ({pane['cwd']})" if pane["cwd"] else ""
                print(f"  [{pane['position']}] {pane['size']}{cwd_str}{pos_marker}")


async def send_command(
    connection: iterm2.Connection,
    command: str,
    dry_run: bool = False,
):
    """Send a command to the current pane."""
    _, _, _, session = await api.get_current_session(connection)

    if dry_run:
        print(f"Would send: {command}")
        return

    await api.send_text(session, command)


async def change_directory(
    connection: iterm2.Connection,
    directory: str,
    dry_run: bool = False,
):
    """Change directory in current pane."""
    _, _, _, session = await api.get_current_session(connection)

    if dry_run:
        print(f"Would cd to: {directory}")
        return

    await api.send_text(session, f"cd {directory}")


async def focus_column(
    connection: iterm2.Connection,
    index: int,
    dry_run: bool = False,
):
    """Focus the first pane in the specified column (0-indexed)."""
    _, _, tab, _ = await api.get_current_session(connection)

    columns = api.get_columns(tab)
    if index < 0:
        index = len(columns) + index  # Support negative indexing

    if index < 0 or index >= len(columns):
        print(f"Invalid column index: {index} (have {len(columns)} columns)")
        return

    if dry_run:
        print(f"Would focus column {index}")
        return

    target_session = columns[index][0]
    await target_session.async_activate()


async def equalize_columns(
    connection: iterm2.Connection,
    dry_run: bool = False,
):
    """
    Make all top-level columns equal width, and equalize vertical splits within each column.
    """
    import asyncio

    _, window, tab, session = await api.get_current_session(connection)

    columns = api.get_columns(tab)
    num_cols = len(columns)

    if num_cols < 1:
        print("No columns found")
        return

    # Count total panes and panes per column
    total_panes = sum(len(col) for col in columns)

    if dry_run:
        print(f"Would equalize {num_cols} columns ({total_panes} total panes)")
        for i, col in enumerate(columns):
            print(f"  Column {i+1}: {len(col)} panes")
        return

    # Strategy: Set preferred sizes based on equal distribution
    # Width: all columns get equal width
    # Height: all panes in a column get equal height

    # First, set varying sizes to force layout recalculation
    for col_idx, col in enumerate(columns):
        for pane_idx, pane in enumerate(col):
            # Vary by position to force change
            w = 80 + col_idx * 5
            h = 40 + pane_idx * 5
            pane.preferred_size = iterm2.Size(w, h)

    await tab.async_update_layout()
    await asyncio.sleep(0.05)

    # Now set equal sizes
    # All panes get same width (for equal columns)
    # All panes get same height (for equal vertical splits)
    for col in columns:
        for pane in col:
            pane.preferred_size = iterm2.Size(100, 100)

    await tab.async_update_layout()
    print(f"Equalized {num_cols} columns, {total_panes} panes")


async def broadcast_to_column(
    connection: iterm2.Connection,
    enable: bool = True,
    dry_run: bool = False,
):
    """
    Enable or disable broadcast input to all panes in the current column.

    When enabled, typing in any pane of the column will send to all panes in that column.
    """
    _, _, tab, session = await api.get_current_session(connection)

    col_idx, _ = api.find_session_column(tab, session)
    columns = api.get_columns(tab)
    column = columns[col_idx]

    if dry_run:
        action = "Enable" if enable else "Disable"
        print(f"{action} broadcast to column {col_idx + 1} ({len(column)} panes)")
        return

    if enable:
        # Create a broadcast domain with all sessions in this column
        domain = iterm2.BroadcastDomain()
        for pane in column:
            domain.add_session(pane)

        # Set this as the active broadcast domain
        await iterm2.async_set_broadcast_domains(connection, [domain])
        print(f"Broadcasting to column {col_idx + 1} ({len(column)} panes)")
    else:
        # Clear all broadcast domains
        await iterm2.async_set_broadcast_domains(connection, [])
        print("Broadcast disabled")


async def send_to_column(
    connection: iterm2.Connection,
    text: str,
    dry_run: bool = False,
):
    """
    Send text to all panes in the current column (one-shot, no persistent broadcast).
    """
    _, _, tab, session = await api.get_current_session(connection)

    col_idx, _ = api.find_session_column(tab, session)
    columns = api.get_columns(tab)
    column = columns[col_idx]

    if dry_run:
        print(f"Would send to {len(column)} panes in column {col_idx + 1}: {text}")
        return

    for pane in column:
        await api.send_text(pane, text)

    print(f"Sent to {len(column)} panes")


async def switch_project(
    connection: iterm2.Connection,
    directory: str,
    column_index: Optional[int] = None,
    start_claude: bool = True,
    claude_args: Optional[str] = None,
    dry_run: bool = False,
):
    """
    Switch a column to a new project directory.

    Sends Ctrl+C to kill running processes, cd's all panes to the new directory,
    and optionally starts claude in the top pane.

    Args:
        connection: iTerm2 connection
        directory: Target directory to switch to
        column_index: Column to switch (default: current column)
        start_claude: Whether to start claude in top pane
        claude_args: Arguments to pass to claude (e.g., "-c")
        dry_run: If True, only print what would be done
    """
    _, _, tab, session = await api.get_current_session(connection)

    columns = api.get_columns(tab)

    # Determine which column to operate on
    if column_index is None:
        column_index, _ = api.find_session_column(tab, session)
    elif column_index < 0:
        column_index = len(columns) + column_index

    if column_index < 0 or column_index >= len(columns):
        print(f"Invalid column index: {column_index} (have {len(columns)} columns)")
        return

    column = columns[column_index]

    if dry_run:
        print(f"Would switch column {column_index + 1} ({len(column)} panes) to: {directory}")
        print(f"  - Send Ctrl+C to all panes")
        print(f"  - cd to {directory}")
        if start_claude:
            claude_cmd = "claude" + (f" {claude_args}" if claude_args else "")
            print(f"  - Start '{claude_cmd}' in top pane")
        return

    # Send Ctrl+C to all panes to kill running processes
    # Send it multiple times to handle nested processes (claude, dev server, etc.)
    for pane in column:
        # Ctrl+C is \x03
        await pane.async_send_text("\x03")
        await pane.async_send_text("\x03")

    # Small delay to let processes terminate
    import asyncio
    await asyncio.sleep(0.3)

    # cd all panes to new directory
    for pane in column:
        await api.send_text(pane, f"cd {directory}")

    # Start claude in top pane if requested
    if start_claude and len(column) > 0:
        top_pane = column[0]
        await asyncio.sleep(0.2)  # Let cd complete
        claude_cmd = "claude"
        if claude_args:
            claude_cmd = f"claude {claude_args}"
        await api.send_text(top_pane, claude_cmd)

    print(f"Switched column {column_index + 1} to {directory}")


async def tab_title(
    connection: iterm2.Connection,
    title: Optional[str] = None,
    tab_id: Optional[str] = None,
    clear: bool = False,
    list_tabs: bool = False,
    static: bool = False,
    dry_run: bool = False,
):
    """Get, set, or clear a tab's title override (same as iTerm's "Edit Tab Title").

    Unless `static`, TITLE gets " - <active pane's name>" appended, as an iTerm interpolated
    string, so it follows pane focus. The pane name is `autoName`: the title set by escape
    sequence (e.g. tmux `set-titles`), falling back to the profile's session name.
    """
    app = await api.get_app(connection)

    if list_tabs:
        current = app.current_terminal_window.current_tab if app.current_terminal_window else None
        for window in app.terminal_windows:
            for t in window.tabs:
                tab_title_ = await t.async_get_variable("title")
                override = await t.async_get_variable("titleOverride")
                marker = " *" if current is not None and t.tab_id == current.tab_id else ""
                kind = "override" if override else "auto"
                print(f"{t.tab_id}\t{tab_title_}\t({kind}){marker}")
        return

    if tab_id is None:
        _, _, tab, _ = await api.get_current_session(connection)
    else:
        tab = app.get_tab_by_id(tab_id)
        if tab is None:
            raise ValueError(f"No tab with ID {tab_id}")

    if clear:
        if dry_run:
            print(f"Would clear title override of tab {tab.tab_id}")
            return
        await tab.async_set_title("")
    elif title is None:
        print(await tab.async_get_variable("title"))
    else:
        fmt = title if static else f"{title} - {PANE_NAME}"
        if dry_run:
            print(f"Would set title of tab {tab.tab_id} to: {fmt}")
            return
        await tab.async_set_title(fmt)
