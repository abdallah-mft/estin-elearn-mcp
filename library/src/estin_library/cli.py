"""Terminal interface for the student libraries."""

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from estin_elearn.cli import show
from estin_elearn.client import ElearnError
from estin_elearn.setup_agents import AGENTS, generic_config, setup as setup_agent
from estin_elearn.update import update

from . import library

NAME = "estin-library"


def main() -> None:
    # Redirected output on Windows is not UTF-8 by default; file names need it.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog=NAME, description="Past exams and lectures from student libraries")
    parser.add_argument("--version", action="version", version=f"{NAME} {version(NAME)}")
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search", help="Find module folders; no words lists them all")
    search.add_argument("words", nargs="*")
    search.add_argument("--year", help="1CP, 2CP, 1CS, 2CS or 3CS")
    listing = commands.add_parser("list", help="List a folder")
    listing.add_argument("id")
    for command in (search, listing):
        command.add_argument("--json", action="store_true", help="print JSON (the default when piped)")
    download = commands.add_parser("download", help="Download a folder, or one file with --file")
    download.add_argument("--file", action="store_true", help="the ID is a file")
    read = commands.add_parser("read", help="Read a file as text")
    read.add_argument("--from-page", type=int, default=1)
    for command in (download, read):
        command.add_argument("id")
        command.add_argument("--directory", type=Path, default=Path("downloads"))
    setup = commands.add_parser("setup", help="Add the MCP server to an AI agent")
    setup.add_argument("agent", nargs="?", choices=AGENTS, help="omit to print a configuration for any other agent")
    commands.add_parser("update", help="Update to the latest release")
    commands.add_parser("serve", help="Run the local stdio MCP server")
    args = parser.parse_args()
    try:
        if args.command == "serve":
            from .server import main as serve
            serve()
        elif args.command == "search":
            show(library.search(" ".join(args.words), args.year), ["id", "library", "year", "group", "name"], args.json)
        elif args.command == "list":
            show(library.folder(args.id), ["id", "type", "name"], args.json)
        elif args.command == "read":
            item = library.read(args.id, args.directory, args.from_page)
            print(item["text"])
            if item["next_page"]:
                print(f"\nContinue with --from-page {item['next_page']}")
        elif args.command == "setup":
            print(setup_agent(args.agent, NAME) if args.agent else generic_config(NAME))
        elif args.command == "update":
            print(update(NAME))
        else:
            paths, errors = ([library.download_file(args.id, args.directory)], []) if args.file else library.download_folder(args.id, args.directory)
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
