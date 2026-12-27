"""Open a page in the user's browser."""

import subprocess
import sys

from .client import ElearnError

_OPEN = "import sys, webbrowser; sys.exit(not webbrowser.open(sys.argv[1]))"


def open_page(url: str) -> None:
    """Use a separate process: a browser that prints to stdout would corrupt the MCP protocol."""
    process = subprocess.Popen([sys.executable, "-c", _OPEN, url], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        failed = process.wait(timeout=10) != 0
    except subprocess.TimeoutExpired:
        failed = False  # Some browsers stay attached to the process that started them.
    if failed:
        raise ElearnError(f"Could not open a browser. Open this address yourself: {url}")
