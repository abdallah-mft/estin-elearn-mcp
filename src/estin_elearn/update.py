"""Update this tool from its own GitHub releases."""

import json
import re
import shutil
import subprocess
import sys
import sysconfig
from importlib.metadata import distribution, version
from importlib.util import find_spec
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from .client import ElearnError

REPOSITORY = "https://github.com/abdallah-mft/estin-elearn-mcp"


def _number(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def latest() -> str:
    """The newest release, from the page GitHub redirects to. Its API limit is shared by a whole school network."""
    try:
        with urlopen(Request(REPOSITORY + "/releases/latest", method="HEAD"), timeout=15) as response:
            found = re.fullmatch(re.escape(REPOSITORY) + r"/releases/tag/v(\d+(?:\.\d+)+)", response.url)
    except (URLError, TimeoutError, ConnectionError) as exc:
        raise ElearnError("Could not reach GitHub to check for updates.") from exc
    if not found:
        raise ElearnError("GitHub did not return the latest version.")
    return found[1]


def _editable(package: str) -> bool:
    source = json.loads(distribution(package).read_text("direct_url.json") or "{}")
    return source.get("dir_info", {}).get("editable", False)


def _installer(package: str) -> list[str]:
    program = "uv.exe" if sys.platform == "win32" else "uv"
    # Desktop agents often start servers without the user's full PATH.
    places = [shutil.which("uv"), Path.home() / ".local/bin" / program, Path.home() / ".cargo/bin" / program, "/opt/homebrew/bin/uv"]
    uv = next((str(p) for p in places if p and Path(p).is_file()), None)
    if uv:
        # Not "uv tool install": on Windows it removes the whole tool, then fails, while an agent has it open.
        return [uv, "pip", "install", "--python", sys.executable, "--reinstall-package", package]
    if find_spec("pip"):
        return [sys.executable, "-m", "pip", "install", "--upgrade"]
    raise ElearnError("Neither uv nor pip was found. Run the install command from the README again.")


def _check_not_in_use(package: str) -> None:
    """Windows cannot replace a running program, so stop before anything is changed.

    With uv, agents and terminals run copies kept in another folder, so this is rare.
    """
    if sys.platform != "win32":
        return
    module = package.replace("-", "_")
    for program in Path(sysconfig.get_path("scripts")).glob("estin-*.exe"):
        try:
            program.open("r+b").close()
        except OSError as exc:
            raise ElearnError(f"{program.name} is in use, so Windows cannot replace it. Nothing was changed. "
                              f'Close your agents, then run in a terminal: "{sys.executable}" -m {module}.cli update') from exc


def update(package: str = "estin-elearn") -> str:
    current, newest = version(package), latest()
    if _number(newest) <= _number(current):
        return f"Already up to date: version {current}."
    if _editable(package):
        raise ElearnError(f"Version {newest} is out, but this copy runs from its source folder. Update it with git pull.")
    command = [*_installer(package), f"{package} @ {REPOSITORY}/releases/download/v{newest}/{package}.tar.gz"]
    _check_not_in_use(package)
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        problem = "" if done.returncode == 0 else done.stderr.strip()[-600:] or "unknown error"
    except (OSError, subprocess.TimeoutExpired) as exc:
        problem = str(exc)
    if problem:
        raise ElearnError(f"The update failed: {problem}")
    return f"Updated from {current} to {newest}. Restart your agent to use it."
