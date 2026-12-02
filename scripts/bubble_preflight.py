"""Check a proposed Bubble MCP change locally, then admit its exact tool call once."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import re
import sys
import time

from hook_config import validate_server


RULES_FILE = Path(__file__).resolve().parents[1] / "references" / "bubble-write-rules.json"
TTL_SECONDS = 3600
PROBE_NAME = "bubble-preflight-hook-check"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def field(mapping, name):
    value = mapping.get(name)
    require(isinstance(value, str) and value.strip(), f"Supply a nonempty {name} field.")
    return value


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, "Duplicate JSON keys are ambiguous.")
        obj[key] = value
    return obj


def invalid_number(_):
    raise ValueError("Use finite JSON numbers.")


def read_input():
    payload = json.load(sys.stdin, object_pairs_hook=unique_object, parse_constant=invalid_number)
    require(isinstance(payload, dict), "Expected a JSON object.")
    return payload


def tool_operation(name, server):
    prefixes = ["mcp__bubble__", "mcp__codex_apps__bubble_"]
    if server:
        prefixes.append(f"mcp__{server}__")
    for prefix in prefixes:
        if name.startswith(prefix):
            return name[len(prefix):]
    return None


def operations(tool, args, rules):
    """Use the connected catalog's exact names, including its narrower batch surface."""
    known = any(tool in names for names in rules["writes"].values())
    require(known, "Unclassified Bubble tool. Check its published schema and update the rules.")
    if tool != "apply_changes":
        return [(tool, args)]
    batch = args.get("operations")
    require(isinstance(batch, list) and batch, "apply_changes requires a nonempty operations array.")
    result = []
    for item in batch:
        require(isinstance(item, dict) and item.get("op") in rules["batch"],
                "Unclassified or malformed operation inside apply_changes.")
        require(not ({"appname", "appVersion"} & item.keys()),
                "Set the app and branch on the batch, not a nested operation.")
        result.append((item["op"], item))
    return result


def review_call(call, target, mode, checks, rules, server):
    require(isinstance(call, dict), "Each proposed call must be an object.")
    name = field(call, "tool_name")
    tool = tool_operation(name, server)
    args = call.get("tool_input")
    require(tool is not None and tool not in rules["read"], "Prepare only Bubble writes.")
    require(isinstance(args, dict), "Supply the exact tool_input object.")
    app = args.get("name") if tool == "create_app" else args.get("appname")
    version = "test" if tool == "create_app" else args.get("appVersion", "test")
    require((app, version) == (target["appname"], target["appVersion"]),
            "The proposed tool call targets a different app or branch.")
    required = set()
    if version == "live":
        required.add("live")
    if tool == "create_branch":
        require(target.get("sourceBranch") == args.get("from", "test"),
                "target.sourceBranch must match the branch being copied (default: test).")
    if tool == "delete_branch":
        require(field(target, "deleteBranch") == args.get("name"),
                "target.deleteBranch must match the branch being deleted.")
        if args["name"] == "live":
            required.add("live")
    for op, values in operations(tool, args, rules):
        required.update(key for key, names in rules["writes"].items() if op in names and key != "ordinary")
        if op in ("create_action", "change_workflow_item_type"):
            action_type = values.get("type" if op == "create_action" else "newType")
            byok = rules["byok"]
            pattern = re.escape(byok["plugin"]) + r"(?:_[\w.-]+)?-(\w+)"
            action = re.fullmatch(pattern, action_type) if isinstance(action_type, str) else None
            if action:
                action_id = action.group(1)
                if mode == "showcase":
                    require(action_id not in byok["maySubmit"] + byok["refreshOrCancel"],
                            "A read-only showcase cannot submit, refresh, or cancel a fal job.")
                if action_id in byok["maySubmit"]:
                    required.add("generation")
    if "workflow" in required and mode != "general":
        required.remove("workflow")
        required.add("showcase" if mode == "showcase" else "generation")
    for key in sorted(required):
        field(checks, key)
    return name, args


def fingerprint(name, args, policy):
    encoded = json.dumps([name, args], sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(policy + b"\0" + encoded.encode("utf-8")).hexdigest()


@contextmanager
def permit_lock(folder):
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def prepare(review, folder, rules, policy, server):
    target = review.get("target")
    require(isinstance(target, dict), "Specify the reviewed target.")
    for key in ("appname", "appVersion"):
        field(target, key)
    for key in ("intent", "before", "verify"):
        field(review, key)
    mode = field(review, "mode")
    require(mode in ("general", "showcase", "live-generation"), "Select a documented mode.")
    checks = review.get("checks", {})
    require(isinstance(checks, dict), "checks must be an object containing review evidence.")
    calls = review.get("calls")
    require(isinstance(calls, list) and calls, "Provide at least one exact Bubble write.")
    permits = set()
    for call in calls:
        name, args = review_call(call, target, mode, checks, rules, server)
        digest = fingerprint(name, args, policy)
        require(digest not in permits, "Duplicate call in one review. Reconcile before retrying.")
        permits.add(digest)
    # Validate the entire review before issuing any permits. The empty files store no payload.
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with permit_lock(folder):
        for digest in permits:
            (folder / digest).touch(mode=0o600)
    print(f"Checked {len(permits)} Bubble write(s). Each can run once within 60 minutes.")


def hook(event, folder, rules, policy, server):
    require(event.get("hook_event_name") == "PreToolUse", "Expected a PreToolUse event.")
    name = field(event, "tool_name")
    tool = tool_operation(name, server)
    if tool is None:
        return
    args = event.get("tool_input")
    require(isinstance(args, dict), "Missing or invalid Bubble tool_input.")
    if tool in rules["read"]:
        if tool == "check_app_name" and args.get("name") == PROBE_NAME:
            raise ValueError("Probe intercepted. The Bubble pre-change hook is active.")
        return
    operations(tool, args, rules)
    permit = folder / fingerprint(name, args, policy)
    try:
        with permit_lock(folder):
            modified = permit.stat().st_mtime
            permit.unlink()
    except FileNotFoundError:
        raise ValueError("No matching preflight. Review this exact call and run prepare first.") from None
    require(0 <= time.time() - modified < TTL_SECONDS,
            "Preflight expired. Reinspect the target and prepare the current change.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "hook"])
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--server", help="additional dedicated Bubble MCP server alias")
    args = parser.parse_args()
    try:
        server = validate_server(args.server)
        require(args.project.is_dir(), "Select an existing project directory.")
        folder = args.project.resolve() / ".fal-bubble" / "preflight"
        policy = RULES_FILE.read_bytes()
        rules = json.loads(policy)
        payload = read_input()
        if args.command == "prepare":
            prepare(payload, folder, rules, policy, server)
        else:
            hook(payload, folder, rules, policy, server)
    except (ValueError, OSError, RecursionError) as error:
        print(f"Bubble preflight: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
