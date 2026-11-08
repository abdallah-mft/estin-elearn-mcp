"""Terminal commands: login, courses, resources, download, serve."""

import argparse
import json
import sys
from pathlib import Path

from .client import ElearnError, open_client


def main() -> None:
    parser = argparse.ArgumentParser(prog="estin-elearn")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("login", help="Sign in yourself in an isolated browser window")
    commands.add_parser("courses", help="List your enrolled courses")
    resources = commands.add_parser("resources", help="List file resources in a course")
    resources.add_argument("course_id", type=int)
    download = commands.add_parser("download", help="Download a PDF resource by activity ID")
    download.add_argument("resource_id", type=int)
    download.add_argument("--directory", type=Path, default=Path("downloads"))
    commands.add_parser("serve", help="Run a local stdio MCP server")
    args = parser.parse_args()
    if args.command == "serve":
        from .server import main as serve
        serve()
        return
    try:
        with open_client() as client:
            if args.command == "login":
                print("Sign in using Google in the opened browser window. Waiting up to 5 minutes...", file=sys.stderr)
                client.login()
                print("Signed in. Your session stays in the separate local browser profile.")
            elif args.command == "courses":
                print(json.dumps(client.courses(), indent=2, ensure_ascii=False))
            elif args.command == "resources":
                print(json.dumps(client.resources(args.course_id), indent=2, ensure_ascii=False))
            elif args.command == "download":
                print(client.download_pdf(args.resource_id, args.directory))
    except ElearnError as exc:
        parser.exit(1, f"Error: {exc}\n")
