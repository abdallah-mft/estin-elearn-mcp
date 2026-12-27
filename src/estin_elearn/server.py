"""Local stdio MCP server. Perform interactive login in the CLI first."""

from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .client import ElearnClient, ElearnError

mcp = MCPServer("estin-elearn", instructions="Run 'estin-elearn login' in a terminal before using these read-only tools. Only access courses and files authorized for the signed-in student.")


def _visible(call, *args):
    """Other exceptions are hidden from the agent; ElearnError text is safe and says what to do."""
    try:
        return call(*args)
    except ElearnError as exc:
        raise ToolError(str(exc)) from exc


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
