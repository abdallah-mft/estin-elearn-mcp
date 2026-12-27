"""Terminal interface for an ESTIN Moodle account."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

from .browser import open_page
from .client import ElearnClient, ElearnError, course_url
from .setup_agents import AGENTS, generic_config, setup as setup_agent


def show(rows: list[dict], columns: list[str], as_json: bool) -> None:
    """A table for people, JSON for scripts and agents."""
    if as_json or not sys.stdout.isatty():
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    if not rows:
        print("Nothing found.")
        return
    table = [[column.upper() for column in columns]]
    for row in rows:
        cells = {**row, "files": ", ".join(f["name"] for f in row.get("files", []))}
        table.append([" ".join(str(cells[column]).split()) for column in columns])
    widths = [min(48, max(len(line[i]) for line in table)) for i in range(len(columns))]
    for line in table:
        cells = [cell if len(cell) <= width else cell[:width - 3] + "..." for cell, width in zip(line, widths)]
        print("  ".join(cell.ljust(width) for cell, width in zip(cells, widths)).rstrip())


def main() -> None:
    # Redirected output on Windows is not UTF-8 by default; course names need it.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="estin-elearn")
    parser.add_argument("--version", action="version", version=f"estin-elearn {version('estin-elearn')}")
    commands = parser.add_subparsers(dest="command", required=True)
    login = commands.add_parser("login", help="Sign in with Google in your browser")
    login.add_argument("--manual", action="store_true",
                       help="Copy and paste the sign-in link yourself; works on any system, including over SSH")
    commands.add_parser("status", help="Show the version and whether you are signed in")
    courses = commands.add_parser("courses", help="List your enrolled courses")
    resources = commands.add_parser("resources", help="List resources in a course")
    resources.add_argument("course_id", type=int)
    search = commands.add_parser("search", help="Find files in all your courses")
    search.add_argument("words", nargs="+")
    for command in (courses, resources, search):
        command.add_argument("--json", action="store_true", help="print JSON (the default when piped)")
    page = commands.add_parser("open", help="Open a course page in your browser")
    page.add_argument("id", type=int, help="course ID, or resource ID with --resource")
    page.add_argument("--resource", action="store_true", help="the ID is a resource")
    download = commands.add_parser("download", help="Download a resource, a folder or a whole course")
    download.add_argument("id", type=int, help="resource ID, or course ID with --course")
    download.add_argument("--course", action="store_true", help="the ID is a course: download all its files")
    download.add_argument("--directory", type=Path, default=Path("downloads"))
    setup = commands.add_parser("setup", help="Add the MCP server to an AI agent")
    setup.add_argument("agent", nargs="?", choices=AGENTS, help="omit to print a configuration for any other agent")
    commands.add_parser("serve", help="Run the local stdio MCP server")
    args = parser.parse_args()
    if args.command == "serve":
        from .server import main as serve
        serve()
        return
    try:
        if args.command == "login":
            if args.manual:
                from .handoff import login_manual
                login_manual()
            else:
                from .handoff import login as browser_login
                browser_login()
            print("Signed in. Your Moodle service token is saved locally.")
        elif args.command == "setup":
            print(setup_agent(args.agent) if args.agent else generic_config())
        elif args.command == "courses":
            show(ElearnClient().courses(), ["id", "name", "url"], args.json)
        elif args.command == "status":
            print(f"estin-elearn {version('estin-elearn')}")
            print(f"Signed in. {len(ElearnClient().courses())} courses.")
        elif args.command == "search":
            show(ElearnClient().search(" ".join(args.words)), ["id", "course", "name", "files"], args.json)
        elif args.command == "open":
            url = ElearnClient().resource_url(args.id) if args.resource else course_url(args.id)
            open_page(url)
            print(f"Opened {url}")
        elif args.command == "resources":
            show(ElearnClient().resources(args.course_id), ["id", "name", "files"], args.json)
        elif args.command == "download":
            if args.course:
                paths, errors = ElearnClient().download_course(args.id, args.directory)
            else:
                paths, errors = ElearnClient().download(args.id, args.directory), []
            for path in paths:
                print(path)
            if errors:
                raise ElearnError("Some files failed:\n" + "\n".join(errors))
    except ElearnError as exc:
        parser.exit(1, f"Error: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Cancelled.\n")


if __name__ == "__main__":
    main()
