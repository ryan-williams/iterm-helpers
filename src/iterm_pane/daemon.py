"""
iTerm2 pane management daemon.

Maintains a persistent connection to iTerm2 and accepts commands via Unix socket.
This eliminates the ~2s connection overhead for each command.

Usage:
    # Start daemon
    itp daemon start

    # Send commands (instant!)
    itp info
    itp equalize

    # Stop daemon
    itp daemon stop
"""

import asyncio
import json
import os
import signal
import sys
from pathlib import Path

import iterm2

from . import actions

SOCKET_PATH = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "iterm-pane.sock"
PID_FILE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "iterm-pane.pid"


class Daemon:
    def __init__(self):
        self.connection = None
        self.server = None
        self.running = False

    async def handle_client(self, reader, writer):
        """Handle a single client command."""
        try:
            data = await reader.read(4096)
            if not data:
                return

            request = json.loads(data.decode())
            cmd = request.get("cmd")
            args = request.get("args", {})

            result = await self.execute_command(cmd, args)

            response = json.dumps({"status": "ok", "result": result})
            writer.write(response.encode())
            await writer.drain()
        except Exception as e:
            response = json.dumps({"status": "error", "error": str(e)})
            writer.write(response.encode())
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    async def execute_command(self, cmd: str, args: dict) -> str:
        """Execute a command and return the result."""
        import io
        from contextlib import redirect_stdout

        # Capture stdout
        f = io.StringIO()

        with redirect_stdout(f):
            if cmd == "info":
                await actions.get_layout_info(
                    self.connection,
                    as_json=args.get("json", False),
                )
            elif cmd == "equalize":
                await actions.equalize_columns(
                    self.connection,
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "stack":
                await actions.create_stack(
                    self.connection,
                    claude_args=args.get("claude_args"),
                    dev_cmd=args.get("dev_cmd"),
                    directory=args.get("directory"),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "unstack":
                await actions.unstack(
                    self.connection,
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "focus":
                await actions.focus_column(
                    self.connection,
                    index=args.get("index", 0),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "switch":
                await actions.switch_project(
                    self.connection,
                    directory=args.get("directory", ""),
                    column_index=args.get("column"),
                    start_claude=args.get("start_claude", True),
                    claude_args=args.get("claude_args"),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "send":
                await actions.send_command(
                    self.connection,
                    command=args.get("command", ""),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "cd":
                await actions.change_directory(
                    self.connection,
                    directory=args.get("directory", ""),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "broadcast":
                await actions.broadcast_to_column(
                    self.connection,
                    enable=args.get("enable", True),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "send_column":
                await actions.send_to_column(
                    self.connection,
                    text=args.get("text", ""),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "title":
                await actions.tab_title(
                    self.connection,
                    title=args.get("title"),
                    tab_id=args.get("tab_id"),
                    clear=args.get("clear", False),
                    list_tabs=args.get("list_tabs", False),
                    static=args.get("static", False),
                    dry_run=args.get("dry_run", False),
                )
            elif cmd == "ping":
                print("pong")
            else:
                print(f"Unknown command: {cmd}")

        return f.getvalue()

    async def start_server(self):
        """Start the Unix socket server."""
        # Remove old socket if exists
        if SOCKET_PATH.exists():
            SOCKET_PATH.unlink()

        self.server = await asyncio.start_unix_server(
            self.handle_client,
            path=str(SOCKET_PATH),
        )

        # Make socket accessible
        os.chmod(SOCKET_PATH, 0o600)

        print(f"Daemon listening on {SOCKET_PATH}", file=sys.stderr)

    async def run(self, connection: iterm2.Connection):
        """Main daemon loop."""
        self.connection = connection
        self.running = True

        # Write PID file
        PID_FILE.write_text(str(os.getpid()))

        await self.start_server()

        # Handle shutdown signals
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))

        print("iTerm pane daemon started", file=sys.stderr)

        # Keep running
        while self.running:
            await asyncio.sleep(1)

    async def shutdown(self):
        """Clean shutdown."""
        print("\nShutting down daemon...", file=sys.stderr)
        self.running = False

        if self.server:
            self.server.close()
            await self.server.wait_closed()

        if SOCKET_PATH.exists():
            SOCKET_PATH.unlink()

        if PID_FILE.exists():
            PID_FILE.unlink()


def start_daemon():
    """Start the daemon process."""
    if PID_FILE.exists():
        pid = int(PID_FILE.read_text().strip())
        try:
            os.kill(pid, 0)  # Check if process exists
            print(f"Daemon already running (PID {pid})", file=sys.stderr)
            return
        except OSError:
            # Process doesn't exist, clean up stale files
            PID_FILE.unlink()
            if SOCKET_PATH.exists():
                SOCKET_PATH.unlink()

    daemon = Daemon()

    try:
        iterm2.run_forever(daemon.run)
    except Exception as e:
        print(f"Daemon error: {e}", file=sys.stderr)
        sys.exit(1)


def stop_daemon():
    """Stop the running daemon."""
    if not PID_FILE.exists():
        print("Daemon not running", file=sys.stderr)
        return

    pid = int(PID_FILE.read_text().strip())
    try:
        os.kill(pid, signal.SIGTERM)
        print(f"Sent SIGTERM to daemon (PID {pid})", file=sys.stderr)
    except OSError as e:
        print(f"Error stopping daemon: {e}", file=sys.stderr)
        # Clean up stale files
        if PID_FILE.exists():
            PID_FILE.unlink()
        if SOCKET_PATH.exists():
            SOCKET_PATH.unlink()


def daemon_running() -> bool:
    """Check if daemon is running."""
    if not SOCKET_PATH.exists():
        return False
    if not PID_FILE.exists():
        return False
    pid = int(PID_FILE.read_text().strip())
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


async def send_command(cmd: str, args: dict = None) -> str:
    """Send a command to the daemon and return the result."""
    args = args or {}

    reader, writer = await asyncio.open_unix_connection(str(SOCKET_PATH))

    request = json.dumps({"cmd": cmd, "args": args})
    writer.write(request.encode())
    await writer.drain()

    response = await reader.read(65536)
    writer.close()
    await writer.wait_closed()

    data = json.loads(response.decode())
    if data["status"] == "error":
        raise RuntimeError(data["error"])

    return data["result"]


def send_command_sync(cmd: str, args: dict = None) -> str:
    """Synchronous wrapper for send_command."""
    return asyncio.run(send_command(cmd, args))
