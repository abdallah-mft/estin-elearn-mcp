"""Add the local MCP server to an AI agent's own configuration."""

import json
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

from .client import ElearnError

NAME = "estin-elearn"
# Agents with a command of their own: it knows its current config format, we do not.
COMMANDS = {
    "claude-code": ("claude", ["mcp", "add", "--scope", "user", "NAME", "--"]),
    "codex": ("codex", ["mcp", "add", "NAME", "--"]),
    "gemini": ("gemini", ["mcp", "add", "--scope", "user", "NAME"]),
    "opencode": ("opencode", ["mcp", "add", "NAME", "--global", "--"]),
}
FILES = ("antigravity", "claude-desktop", "cursor", "vscode")
AGENTS = sorted([*COMMANDS, *FILES])


def server_command(server: str = NAME) -> str:
    """Absolute path, because desktop apps often do not see the terminal's PATH."""
    name = f"{server}-mcp" + (".exe" if sys.platform == "win32" else "")
    for directory in (Path(sys.argv[0]).parent, Path(sysconfig.get_path("scripts")), Path(sys.executable).parent):
        if (directory / name).is_file():
            return str((directory / name).absolute())
    found = shutil.which(f"{server}-mcp")
    if not found:
        raise ElearnError(f"Could not find the {server}-mcp command. Reinstall {server}.")
    return str(Path(found).absolute())


def generic_config(server: str = NAME) -> str:
    return json.dumps({"mcpServers": {server: {"command": server_command(server)}}}, indent=2)


def config_file(agent: str, server: str = NAME) -> tuple[Path, str, dict]:
    if sys.platform == "win32":
        apps = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        apps = Path.home() / "Library" / "Application Support"
    else:
        apps = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    entry = {"command": server_command(server)}
    if agent == "cursor":
        return Path.home() / ".cursor" / "mcp.json", "mcpServers", entry
    if agent == "antigravity":  # The app and its "agy" command share this file.
        return Path.home() / ".gemini" / "config" / "mcp_config.json", "mcpServers", entry
    if agent == "claude-desktop":
        return apps / "Claude" / "claude_desktop_config.json", "mcpServers", entry
    return apps / "Code" / "User" / "mcp.json", "servers", {"type": "stdio", **entry}


def add_to_file(path: Path, key: str, entry: dict, server: str = NAME) -> None:
    """Add one entry and keep the rest. A file we cannot parse is left untouched."""
    manual = f"Add this under \"{key}\" yourself:\n" + json.dumps({server: entry}, indent=2)
    path = path.resolve()  # Write through a symlinked dotfile instead of replacing it.
    try:
        text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
        data = json.loads(text) if text.strip() else {}
        if not isinstance(data, dict) or not isinstance(data.setdefault(key, {}), dict):
            raise ValueError()
    except ValueError as exc:
        raise ElearnError(f"{path} is not plain JSON (it may contain comments), so it was not changed. {manual}") from exc
    data[key][server] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2, ensure_ascii=False)
            output.write("\n")
        if path.exists():
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def setup(agent: str, server: str = NAME) -> str:
    if agent in FILES:
        path, key, entry = config_file(agent, server)
        add_to_file(path, key, entry, server)
        return f"Added to {path}. Restart {agent} to load it."
    program, arguments = COMMANDS[agent]
    arguments = [server if part == "NAME" else part for part in arguments]
    executable = shutil.which(program)
    if not executable:
        raise ElearnError(f"The '{program}' command was not found. Install {agent} first.")

    def run(args: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run([executable, *args], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60)

    try:
        if agent == "claude-code":  # It refuses to add a name that exists, so allow a rerun.
            run(["mcp", "remove", "--scope", "user", server])
        result = run([*arguments, server_command(server)])
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ElearnError(f"'{program} mcp add' did not finish. Add the server by hand:\n{generic_config(server)}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-500:]
        raise ElearnError(f"'{program} mcp add' failed: {detail}\nServer command: {server_command(server)}")
    return f"Added to {agent}. Start a new session to load it."
