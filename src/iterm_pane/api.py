"""iTerm2 API wrapper providing async operations for pane management."""

from dataclasses import dataclass
from typing import Optional

import iterm2


@dataclass
class PaneInfo:
    """Information about a single pane/session."""

    session_id: str
    name: str
    cwd: Optional[str]
    rows: int
    cols: int


@dataclass
class ColumnInfo:
    """Information about a vertical column (may contain stacked panes)."""

    sessions: list[PaneInfo]
    index: int


@dataclass
class TabLayout:
    """Layout information for a tab."""

    tab_id: str
    columns: list[ColumnInfo]


async def get_app(connection: iterm2.Connection) -> iterm2.App:
    """Get the iTerm2 application object."""
    return await iterm2.async_get_app(connection)


async def get_current_session(connection: iterm2.Connection) -> tuple[iterm2.App, iterm2.Window, iterm2.Tab, iterm2.Session]:
    """Get current app, window, tab, and session."""
    app = await get_app(connection)
    window = app.current_terminal_window
    if window is None:
        raise RuntimeError("No current window")
    tab = window.current_tab
    if tab is None:
        raise RuntimeError("No current tab")
    session = tab.current_session
    if session is None:
        raise RuntimeError("No current session")
    return app, window, tab, session


async def get_session_cwd(connection: iterm2.Connection, session: iterm2.Session) -> Optional[str]:
    """Get working directory of a session (requires shell integration)."""
    try:
        return await session.async_get_variable("path")
    except Exception:
        return None


async def get_pane_info(connection: iterm2.Connection, session: iterm2.Session) -> PaneInfo:
    """Get information about a session/pane."""
    cwd = await get_session_cwd(connection, session)
    grid = session.grid_size
    return PaneInfo(
        session_id=session.session_id,
        name=session.name or "",
        cwd=cwd,
        rows=grid.height,
        cols=grid.width,
    )


def parse_pane_tree(node, depth=0) -> list[dict]:
    """
    Recursively parse the pane tree structure.

    Returns a list of dicts describing the tree structure.
    """
    if isinstance(node, iterm2.Session):
        return [{
            "type": "session",
            "id": node.session_id,
            "name": node.name,
            "depth": depth,
        }]

    # It's a Splitter
    result = [{
        "type": "splitter",
        "vertical": node.vertical,
        "depth": depth,
    }]
    for child in node.children:
        result.extend(parse_pane_tree(child, depth + 1))
    return result


def get_columns(tab: iterm2.Tab) -> list[list[iterm2.Session]]:
    """
    Extract vertical columns from a tab's pane layout.

    A "column" is a group of sessions that share the same horizontal position
    (i.e., stacked vertically within a single column).

    For a 4-column layout where each column has 2 stacked panes:
    ┌────┬────┬────┬────┐
    │ A1 │ B1 │ C1 │ D1 │
    ├────┼────┼────┼────┤
    │ A2 │ B2 │ C2 │ D2 │
    └────┴────┴────┴────┘

    Returns: [[A1,A2], [B1,B2], [C1,C2], [D1,D2]]
    """
    root = tab.root
    if root is None:
        return []

    # Single session (no splits)
    if isinstance(root, iterm2.Session):
        return [[root]]

    # If root is a horizontal splitter (vertical=False), children are stacked
    # If root is a vertical splitter (vertical=True), children are side-by-side columns
    if root.vertical:
        # Children are side-by-side → each child is a column
        columns = []
        for child in root.children:
            columns.append(_collect_sessions(child))
        return columns
    else:
        # Children are stacked → single column
        return [_collect_sessions(root)]


def _collect_sessions(node) -> list[iterm2.Session]:
    """Collect all sessions from a node (Session or Splitter)."""
    if isinstance(node, iterm2.Session):
        return [node]
    sessions = []
    for child in node.children:
        sessions.extend(_collect_sessions(child))
    return sessions


def find_session_column(tab: iterm2.Tab, session: iterm2.Session) -> tuple[int, int]:
    """
    Find which column and position within column a session is in.

    Returns (column_index, position_in_column).
    """
    columns = get_columns(tab)
    for col_idx, col in enumerate(columns):
        for pos, s in enumerate(col):
            if s.session_id == session.session_id:
                return col_idx, pos
    raise ValueError(f"Session {session.session_id} not found in tab")


async def split_pane_horizontal(
    session: iterm2.Session,
    before: bool = False,
    directory: Optional[str] = None,
) -> iterm2.Session:
    """
    Split a pane horizontally (creates stacked panes).

    Args:
        session: The session to split
        before: If True, new pane goes above; if False, below
        directory: Optional initial working directory for new pane
    """
    profile = None
    if directory:
        profile = iterm2.LocalWriteOnlyProfile()
        profile.set_initial_directory_mode(
            iterm2.InitialWorkingDirectory.INITIAL_WORKING_DIRECTORY_CUSTOM
        )
        profile.set_custom_directory(directory)

    return await session.async_split_pane(
        vertical=False,  # horizontal split = stacked
        before=before,
        profile_customizations=profile,
    )


async def split_pane_vertical(
    session: iterm2.Session,
    before: bool = False,
    directory: Optional[str] = None,
) -> iterm2.Session:
    """
    Split a pane vertically (creates side-by-side panes).

    Args:
        session: The session to split
        before: If True, new pane goes left; if False, right
        directory: Optional initial working directory for new pane
    """
    profile = None
    if directory:
        profile = iterm2.LocalWriteOnlyProfile()
        profile.set_initial_directory_mode(
            iterm2.InitialWorkingDirectory.INITIAL_WORKING_DIRECTORY_CUSTOM
        )
        profile.set_custom_directory(directory)

    return await session.async_split_pane(
        vertical=True,  # vertical split = side-by-side
        before=before,
        profile_customizations=profile,
    )


async def send_text(session: iterm2.Session, text: str, newline: bool = True):
    """Send text to a session, optionally with trailing newline."""
    if newline and not text.endswith("\n"):
        text = text + "\n"
    await session.async_send_text(text)


async def close_session(session: iterm2.Session):
    """Close a session/pane."""
    await session.async_close()


def run_async(coro_func):
    """Run an async function with iTerm2 connection."""
    try:
        iterm2.run_until_complete(coro_func, retry=False)
    except Exception as e:
        import sys
        print(f"Error connecting to iTerm2: {e}", file=sys.stderr)
        print("Make sure iTerm2 is running and Python API is enabled:", file=sys.stderr)
        print("  Preferences → Magic → Enable Python API", file=sys.stderr)
        sys.exit(1)
