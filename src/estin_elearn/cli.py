"""Terminal interface for an ESTIN Moodle account."""

import argparse
import json
from pathlib import Path

from .client import ElearnClient, ElearnError


def main() -> None:
    parser = argparse.ArgumentParser(prog="estin-elearn")
    commands = parser.add_subparsers(dest="command", required=True)
    login = commands.add_parser("login", help="Sign in via your OS default browser (Windows/Linux)")
    login.add_argument("--manual", action="store_true",
                       help="Print the sign-in address and wait for the browser callback instead of opening a browser")
    commands.add_parser("courses", help="List your enrolled courses")
    resources = commands.add_parser("resources", help="List resources in a course")
    resources.add_argument("course_id", type=int)
    download = commands.add_parser("download", help="Download all files of a resource or folder by activity ID")
    download.add_argument("resource_id", type=int)
    download.add_argument("--directory", type=Path, default=Path("downloads"))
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
                from .handoff import login_default_browser
                login_default_browser()
            print("Signed in. Your Moodle service token is saved locally.")
        elif args.command == "courses":
            print(json.dumps(ElearnClient().courses(), indent=2, ensure_ascii=False))
        elif args.command == "resources":
            print(json.dumps(ElearnClient().resources(args.course_id), indent=2, ensure_ascii=False))
        elif args.command == "download":
            for path in ElearnClient().download(args.resource_id, args.directory):
                print(path)
    except ElearnError as exc:
        parser.exit(1, f"Error: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Cancelled.\n")
