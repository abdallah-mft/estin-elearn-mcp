"""Local stdio MCP server."""

import subprocess
import sys
import threading
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .client import ElearnClient, ElearnError

mcp = MCPServer("estin-elearn", instructions="Read-only access to the user's ESTIN Moodle. If a tool says the user is not signed in, call start_login. Only access courses and files authorized for the signed-in student.")


def _visible(call, *args):
    """Other exceptions are hidden from the agent; ElearnError text is safe and says what to do."""
    try:
        return call(*args)
    except ElearnError as exc:
        raise ToolError(str(exc)) from exc


_login: subprocess.Popen | None = None
_login_lock = threading.Lock()


@mcp.tool()
def start_login() -> str:
    """Open the ESTIN Google sign-in in the user's browser. Only call this when another tool reports that the user is not signed in."""
    global _login
    waiting = "The sign-in page is open in the user's browser. Ask them to finish within 5 minutes, then retry the earlier tool."
    with _login_lock:
        if _login and _login.poll() is None:
            return waiting
        # A separate process: this one's stdout carries the MCP protocol, and
        # waiting here would exceed the client's tool time limit.
        _login = subprocess.Popen(
            [sys.executable, "-m", "estin_elearn.cli", "login"], stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            # Wait briefly, to report an immediate failure instead of a false promise.
            _, errors = _login.communicate(timeout=4)
        except subprocess.TimeoutExpired:
            return waiting
    if _login.returncode == 0:
        return "Signed in. Retry the earlier tool."
    raise ToolError(errors.strip()[-500:] or "Sign-in failed. Ask the user to run 'estin-elearn login' in a terminal.")


@mcp.tool()
def list_courses() -> list[dict]:
    """List enrolled Moodle courses for the locally signed-in student."""
    return _visible(ElearnClient().courses)


@mcp.tool()
def list_resources(course_id: int) -> list[dict]:
    """List file and folder activities in a Moodle course, with their file names and sizes."""
    return _visible(ElearnClient().resources, course_id)


@mcp.tool()
def download_files(resource_id: int) -> list[str]:
    """Download all files of a Moodle resource or folder activity to Downloads/estin-elearn/COURSE; returns local paths, not contents."""
    # An absolute path, because MCP clients start servers in arbitrary directories.
    return [str(path) for path in _visible(ElearnClient().download, resource_id, Path.home() / "Downloads" / "estin-elearn")]


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
