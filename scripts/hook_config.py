"""Print a Bubble PreToolUse registration for a local Claude Code or Codex project."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import sys


def validate_server(value):
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value)
        or "__" in value
        or value == "codex_apps"
    ):
        raise ValueError(
            "Use a dedicated MCP server name such as bubble-dev. "
            "The shared codex_apps namespace and qualified tool names are not aliases."
        )
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=["claude", "codex"])
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="target workspace (default: current directory)")
    parser.add_argument("--server", help="additional dedicated Bubble MCP server alias")
    args = parser.parse_args()
    try:
        validate_server(args.server)
    except ValueError as error:
        parser.error(str(error))
    if os.name != "posix":
        parser.error("This launcher requires a POSIX shell. Run it in macOS, Linux, or WSL.")
    project = args.project.expanduser().resolve()
    if not project.is_dir():
        parser.error("--project must point to an existing workspace directory")
    checker = Path(__file__).resolve().with_name("bubble_preflight.py")
    if not checker.is_file():
        parser.error(f"Missing checker: {checker}. Keep the skill scripts together.")

    # The connector exposes other apps on the same server: match only its Bubble tools.
    prefixes = ["mcp__bubble__", "mcp__codex_apps__bubble_"]
    command = [os.path.abspath(sys.executable), "-B", str(checker), "hook", "--project", str(project)]
    if args.server and args.server != "bubble":
        prefixes.append(f"mcp__{args.server}__")
        command.extend(["--server", args.server])
    matcher = "^(?:" + "|".join(re.escape(prefix) for prefix in prefixes) + ").+$"
    # A missing interpreter or a crashed checker must also return a blocking exit code.
    handler = {"type": "command", "command": shlex.join(command) + " || exit 2"}
    if args.client == "claude":
        handler["onFailure"] = "block"
    print(json.dumps({"hooks": {"PreToolUse": [{"matcher": matcher, "hooks": [handler]}]}}, indent=2))


if __name__ == "__main__":
    main()
