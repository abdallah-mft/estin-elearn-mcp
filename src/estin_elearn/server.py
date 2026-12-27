"""Local stdio MCP server."""

import subprocess
import sys
import threading
from pathlib import Path
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from typing_extensions import TypedDict

from .browser import open_page
from .client import ElearnClient, ElearnError, course_url

mcp = MCPServer("estin-elearn", instructions="Read-only access to the user's ESTIN Moodle. If a tool says the user is not signed in, call start_login. The site is https://elearn.estin.dz: never guess an address or use another ESTIN site; use the url fields, or open_in_browser. Only access courses and files authorized for the signed-in student.")


def _visible(call, *args):
    """Other exceptions are hidden from the agent; ElearnError text is safe and says what to do."""
    try:
        return call(*args)
    except ElearnError as exc:
        raise ToolError(str(exc)) from exc


CourseId = Annotated[int, Field(description="Course ID from list_courses")]
ResourceId = Annotated[int, Field(description="Resource ID from list_resources or search_files, not a course ID")]


class Course(TypedDict):
    id: int
    name: str
    url: str


class File(TypedDict):
    name: str
    size: int | None


class Resource(TypedDict):
    id: int
    name: str
    section: str
    url: str
    files: list[File]


class FoundResource(Resource):
    course: str


class CourseDownload(TypedDict):
    paths: list[str]
    errors: list[str]


# An absolute path, because MCP clients start servers in arbitrary directories.
DOWNLOADS = Path.home() / "Downloads" / "estin-elearn"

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
def list_courses() -> list[Course]:
    """List the student's courses, with the ID and web address of each."""
    return _visible(ElearnClient().courses)


@mcp.tool()
def list_resources(course_id: CourseId) -> list[Resource]:
    """List the files and folders of one course, with IDs, web addresses, file names and sizes in bytes."""
    return _visible(ElearnClient().resources, course_id)


@mcp.tool()
def search_files(
    query: Annotated[str, Field(description="Words that must all appear in the course, section, resource or file name. Accents and case do not matter.")],
) -> list[FoundResource]:
    """Find files by name in all of the student's courses."""
    return _visible(ElearnClient().search, query)


@mcp.tool()
def download_files(resource_id: ResourceId) -> list[str]:
    """Download all files of one resource or folder to Downloads/estin-elearn/COURSE; returns local paths, not contents."""
    return [str(path) for path in _visible(ElearnClient().download, resource_id, DOWNLOADS)]


@mcp.tool()
def download_course(course_id: CourseId) -> CourseDownload:
    """Download every file of a course to Downloads/estin-elearn/COURSE. Files already there are skipped, so call it again if it times out."""
    paths, errors = _visible(ElearnClient().download_course, course_id, DOWNLOADS)
    return {"paths": [str(path) for path in paths], "errors": errors}


@mcp.tool()
def open_in_browser(
    course_id: Annotated[int | None, Field(description="Course ID, to open the course page")] = None,
    resource_id: Annotated[int | None, Field(description="Resource ID, to open that file or folder page")] = None,
) -> str:
    """Open a course or resource page in the user's browser. Give exactly one ID. The browser may ask the user to sign in."""
    if (course_id is None) == (resource_id is None):
        raise ToolError("Give either course_id or resource_id.")
    url = _visible(course_url, course_id) if resource_id is None else _visible(ElearnClient().resource_url, resource_id)
    _visible(open_page, url)
    return f"Opened {url}"


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
