"""Terminal interface for an ESTIN Moodle account."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

from . import content, library
from .browser import open_page
from .client import ElearnClient, ElearnError, course_url
from .setup_agents import AGENTS, generic_config, setup as setup_agent
from .update import latest, update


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
        cells = {key: {None: "-", True: "yes", False: "no"}.get(value, value) if value is None or isinstance(value, bool) else value
                 for key, value in cells.items()}
        table.append([" ".join(str(cells[column]).split()) for column in columns])
    widths = [min(60, max(len(line[i]) for line in table)) for i in range(len(columns))]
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
    page = commands.add_parser("page", help="Read a course page: notes, links and activities")
    page.add_argument("course_id", type=int)
    read = commands.add_parser("read", help="Read a file, page or assignment as text")
    read.add_argument("id", type=int)
    read.add_argument("--file", help="which file, when there are several")
    read.add_argument("--from-page", type=int, default=1)
    read.add_argument("--directory", type=Path, default=Path("downloads"))
    assignments = commands.add_parser("assignments", help="List assignments and whether you submitted them")
    assignments.add_argument("course_id", type=int, nargs="?")
    assignments.add_argument("--all", action="store_true", help="include past ones")
    deadlines = commands.add_parser("deadlines", help="List what is due next")
    announcements = commands.add_parser("announcements", help="List the latest announcements")
    announcements.add_argument("course_id", type=int, nargs="?")
    grades = commands.add_parser("grades", help="List your grades")
    grades.add_argument("course_id", type=int, nargs="?")
    for command in (courses, resources, search, page, read, assignments, deadlines, announcements, grades):
        command.add_argument("--json", action="store_true", help="print JSON (the default when piped)")
    opener = commands.add_parser("open", help="Open a course page in your browser")
    opener.add_argument("id", type=int, help="course ID, or resource ID with --resource")
    opener.add_argument("--resource", action="store_true", help="the ID is a resource")
    download = commands.add_parser("download", help="Download a resource, a folder or a whole course")
    download.add_argument("id", type=int, help="resource ID, or course ID with --course")
    download.add_argument("--course", action="store_true", help="the ID is a course: download all its files")
    download.add_argument("--directory", type=Path, default=Path("downloads"))
    shelf = commands.add_parser("library", help="Past exams and lectures from student libraries; no sign-in needed")
    shelves = shelf.add_subparsers(dest="action", required=True)
    find = shelves.add_parser("search", help="Find module folders; no words lists them all")
    find.add_argument("words", nargs="*")
    find.add_argument("--year", help="1CP, 2CP, 1CS, 2CS or 3CS")
    listing = shelves.add_parser("list", help="List a folder")
    listing.add_argument("id")
    for command in (find, listing):
        command.add_argument("--json", action="store_true", help="print JSON (the default when piped)")
    for name, text in (("download", "Download a folder, or one file with --file"), ("read", "Read a file as text")):
        command = shelves.add_parser(name, help=text)
        command.add_argument("id")
        command.add_argument("--directory", type=Path, default=Path("downloads"))
        if name == "download":
            command.add_argument("--file", action="store_true", help="the ID is a file")
        else:
            command.add_argument("--from-page", type=int, default=1)
    commands.add_parser("update", help="Update to the latest release")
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
            try:
                print(f"Latest release: {latest()}")
            except ElearnError as exc:
                print(exc)
            print(f"Signed in. {len(ElearnClient().courses())} courses.")
        elif args.command == "search":
            show(ElearnClient().search(" ".join(args.words)), ["id", "course", "name", "files"], args.json)
        elif args.command == "page":
            sections = content.course_page(args.course_id)
            if args.json or not sys.stdout.isatty():
                print(json.dumps(sections, indent=2, ensure_ascii=False))
            else:
                for section in sections:
                    print(f"\n== {section['section']}\n{section['text']}".rstrip())
                    for item in section["items"]:
                        print(f"{item['id']}  [{item['type']}] {item['name']}" + (f"  {item['link']}" if item["link"] else ""))
        elif args.command == "read":
            item = content.read(args.id, args.directory, args.file, args.from_page)
            if args.json or not sys.stdout.isatty():
                print(json.dumps(item, indent=2, ensure_ascii=False))
            else:
                print(f"{item['name']}\n\n{item['text']}")
                if item["files"] and "file" not in item:
                    print("Files: " + ", ".join(item["files"]))
                if item.get("next_page"):
                    print(f"\nContinue with --from-page {item['next_page']}")
        elif args.command == "assignments":
            show(content.assignments(args.course_id, args.all), ["id", "due", "submitted", "course", "name"], args.json)
        elif args.command == "deadlines":
            show(content.deadlines(), ["due", "course", "type", "name"], args.json)
        elif args.command == "announcements":
            show(content.announcements(args.course_id), ["date", "course", "title", "author"], args.json)
        elif args.command == "grades":
            show(content.grades(args.course_id), ["course", "item", "grade"], args.json)
        elif args.command == "open":
            url = ElearnClient().resource_url(args.id) if args.resource else course_url(args.id)
            open_page(url)
            print(f"Opened {url}")
        elif args.command == "resources":
            show(ElearnClient().resources(args.course_id), ["id", "name", "files"], args.json)
        elif args.command == "update":
            print(update())
        elif args.command == "library" and args.action == "search":
            show(library.search(" ".join(args.words), args.year), ["id", "library", "year", "group", "name"], args.json)
        elif args.command == "library" and args.action == "list":
            show(library.folder(args.id), ["id", "type", "name"], args.json)
        elif args.command == "library" and args.action == "read":
            item = library.read(args.id, args.directory, args.from_page)
            print(item["text"])
            if item["next_page"]:
                print(f"\nContinue with --from-page {item['next_page']}")
        elif args.command == "library" and args.file:
            print(library.download_file(args.id, args.directory))
        elif args.command in ("download", "library"):
            if args.command == "library":
                paths, errors = library.download_folder(args.id, args.directory)
            elif args.course:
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
