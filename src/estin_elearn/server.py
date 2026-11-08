"""Local stdio MCP server. Perform interactive login in the CLI first."""

from pathlib import Path

from mcp.server import MCPServer

from .client import open_client

mcp = MCPServer("estin-elearn", instructions="Run 'estin-elearn login' in a terminal before using these read-only tools. Only access courses and files authorized for the signed-in student.")


@mcp.tool()
def list_courses() -> list[dict]:
    """List enrolled Moodle courses for the locally signed-in student."""
    with open_client() as client:
        return client.courses()


@mcp.tool()
def list_resources(course_id: int) -> list[dict]:
    """List file resource activities in a Moodle course (includes non-PDF files)."""
    with open_client() as client:
        return client.resources(course_id)


@mcp.tool()
def download_pdf(resource_id: int) -> str:
    """Download a Moodle PDF activity to the local downloads directory; returns its path, not its contents."""
    with open_client() as client:
        return str(client.download_pdf(resource_id, Path("downloads")))


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
