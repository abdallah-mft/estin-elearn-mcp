"""Terminal interface for an ESTIN Moodle account."""

import argparse
import json
import sys
from pathlib import Path

from .client import ElearnClient, ElearnError
from .setup_agents import AGENTS, generic_config, setup as setup_agent


def main() -> None:
    # Redirected output on Windows is not UTF-8 by default; course names need it.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="estin-elearn")
    commands = parser.add_subparsers(dest="command", required=True)
    login = commands.add_parser("login", help="Sign in with Google in your browser")
    login.add_argument("--manual", action="store_true",
                       help="Copy and paste the sign-in link yourself; works on any system, including over SSH")
    commands.add_parser("courses", help="List your enrolled courses")
    resources = commands.add_parser("resources", help="List resources in a course")
    resources.add_argument("course_id", type=int)
    download = commands.add_parser("download", help="Download all files of a resource or folder by activity ID")
    download.add_argument("resource_id", type=int)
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


if __name__ == "__main__":
    main()
