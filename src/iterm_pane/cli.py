"""CLI for iTerm2 pane management."""

import click

from . import api, actions, daemon


def run_command(cmd: str, args: dict = None, async_func=None):
    """Run command via daemon if available, otherwise direct connection."""
    args = args or {}

    if daemon.daemon_running():
        # Use daemon (fast!)
        result = daemon.send_command_sync(cmd, args)
        if result:
            print(result, end="")
    else:
        # Fall back to direct connection (slow)
        if async_func:
            api.run_async(async_func)


@click.group()
@click.version_option()
def main():
    """iTerm2 pane management CLI."""


@main.group()
def server():
    """Daemon management commands."""


@server.command("start")
def daemon_start():
    """Start the background daemon for faster commands."""
    daemon.start_daemon()


@server.command("stop")
def daemon_stop():
    """Stop the background daemon."""
    daemon.stop_daemon()


@server.command("status")
def daemon_status():
    """Check if daemon is running."""
    if daemon.daemon_running():
        print("Daemon is running")
    else:
        print("Daemon is not running")


@main.command()
@click.option('-c', '--claude-args', help='Arguments to pass to claude (e.g., "-c", "-c --chrome")')
@click.option('-d', '--directory', help='Working directory (default: current)')
@click.option('-D', '--dev', is_flag=True, help='Create 3-pane stack with dev server')
@click.option('-e', '--dev-cmd', default='npm run dev', help='Dev server command (default: npm run dev)')
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
def stack(claude_args, dev, dev_cmd, directory, dry_run):
    """Transform current pane into a Claude+shell stack.

    Creates a 2-pane stack (Claude on top, shell below), or a 3-pane stack
    with --dev (Claude on top, dev server bottom-left, shell bottom-right).
    """
    async def run(connection):
        await actions.create_stack(
            connection,
            claude_args=claude_args,
            dev_cmd=dev_cmd if dev else None,
            directory=directory,
            dry_run=dry_run,
        )

    run_command("stack", {
        "claude_args": claude_args,
        "dev_cmd": dev_cmd if dev else None,
        "directory": directory,
        "dry_run": dry_run,
    }, run)


@main.command()
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
def unstack(dry_run):
    """Collapse stack back to single pane."""
    async def run(connection):
        await actions.unstack(connection, dry_run=dry_run)

    run_command("unstack", {"dry_run": dry_run}, run)


@main.command('move-left')
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
def move_left(dry_run):
    """Move current column left."""
    async def run(connection):
        await actions.move_column(connection, -1, dry_run=dry_run)
    api.run_async(run)


@main.command('move-right')
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
def move_right(dry_run):
    """Move current column right."""
    async def run(connection):
        await actions.move_column(connection, 1, dry_run=dry_run)
    api.run_async(run)


@main.command()
@click.option('-j', '--json', 'as_json', is_flag=True, help='Output as JSON')
def info(as_json):
    """Show current pane layout information."""
    async def run(connection):
        await actions.get_layout_info(connection, as_json=as_json)

    run_command("info", {"json": as_json}, run)


@main.command()
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.argument('command')
def send(command, dry_run):
    """Send a command to the current pane."""
    async def run(connection):
        await actions.send_command(connection, command, dry_run=dry_run)

    run_command("send", {"command": command, "dry_run": dry_run}, run)


@main.command()
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.argument('directory')
def cd(directory, dry_run):
    """Change directory in current pane."""
    async def run(connection):
        await actions.change_directory(connection, directory, dry_run=dry_run)

    run_command("cd", {"directory": directory, "dry_run": dry_run}, run)


@main.command()
@click.option('-l', '--left', 'position', flag_value='left', help='Focus leftmost column')
@click.option('-r', '--right', 'position', flag_value='right', help='Focus rightmost column')
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.argument('index', type=int, required=False)
def focus(index, position, dry_run):
    """Focus a specific column by index (0-indexed) or position."""
    if position == 'left':
        idx = 0
    elif position == 'right':
        idx = -1
    elif index is not None:
        idx = index
    else:
        raise click.UsageError("Specify column index or use --left/--right")

    async def run(connection):
        await actions.focus_column(connection, idx, dry_run=dry_run)

    run_command("focus", {"index": idx, "dry_run": dry_run}, run)


@main.command()
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.option('-O', '--off', is_flag=True, help='Disable broadcast')
def broadcast(off, dry_run):
    """Toggle broadcast input to all panes in current column.

    When enabled, typing in any pane sends to all panes in the column.
    """
    async def run(connection):
        await actions.broadcast_to_column(connection, enable=not off, dry_run=dry_run)

    run_command("broadcast", {"enable": not off, "dry_run": dry_run}, run)


@main.command("send-column")
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.argument('text')
def send_column(text, dry_run):
    """Send text to all panes in current column (one-shot)."""
    async def run(connection):
        await actions.send_to_column(connection, text, dry_run=dry_run)

    run_command("send_column", {"text": text, "dry_run": dry_run}, run)


@main.command()
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
def equalize(dry_run):
    """Make all columns equal width."""
    async def run(connection):
        await actions.equalize_columns(connection, dry_run=dry_run)

    run_command("equalize", {"dry_run": dry_run}, run)


@main.command()
@click.option('-c', '--claude-args', help='Arguments to pass to claude (e.g., "-c")')
@click.option('-C', '--column', type=int, help='Column index to switch (default: current)')
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.option('-N', '--no-claude', is_flag=True, help='Do not start claude after switching')
@click.argument('directory')
def switch(directory, claude_args, column, dry_run, no_claude):
    """Switch a column to a new project directory.

    Sends Ctrl+C to kill running processes in all panes of the column,
    cd's all panes to DIRECTORY, and starts claude in the top pane.
    """
    async def run(connection):
        await actions.switch_project(
            connection,
            directory=directory,
            column_index=column,
            start_claude=not no_claude,
            claude_args=claude_args,
            dry_run=dry_run,
        )

    run_command("switch", {
        "directory": directory,
        "column": column,
        "start_claude": not no_claude,
        "claude_args": claude_args,
        "dry_run": dry_run,
    }, run)


@main.command()
@click.option('-c', '--clear', is_flag=True, help='Clear the title override (revert to the active pane\'s title)')
@click.option('-l', '--list', 'list_tabs', is_flag=True, help='List all tabs: ID, title, and whether it is overridden')
@click.option('-n', '--dry-run', is_flag=True, help='Show what would be done')
@click.option('-s', '--static', is_flag=True, help='Use TITLE as-is (don\'t append " - <active pane name>")')
@click.option('-t', '--tab', 'tab_id', help='Tab ID (from `itp title -l`; default: current tab)')
@click.argument('title', required=False)
def title(clear, list_tabs, dry_run, static, tab_id, title):
    """Get, set, or clear a tab's title.

    Sets the same override as iTerm's Window → Tab → Edit Tab Title, so it persists
    across pane focus changes, and is saved with window arrangements. By default the
    title is "TITLE - <active pane name>", where the pane name tracks focus (with tmux
    `set-titles on` + `set-titles-string '#S'`, that's the tmux session name).
    With no TITLE, prints the tab's current title.
    """
    if clear and title is not None:
        raise click.UsageError("Pass TITLE or --clear, not both")

    async def run(connection):
        await actions.tab_title(
            connection,
            title=title,
            tab_id=tab_id,
            clear=clear,
            list_tabs=list_tabs,
            static=static,
            dry_run=dry_run,
        )

    run_command("title", {
        "title": title,
        "tab_id": tab_id,
        "clear": clear,
        "list_tabs": list_tabs,
        "static": static,
        "dry_run": dry_run,
    }, run)

if __name__ == '__main__':
    main()
