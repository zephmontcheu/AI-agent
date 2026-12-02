#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 -c '
import datetime
import json
import os
import sys

try:
    payload = json.load(sys.stdin)
except Exception:
    print("{}")
    sys.exit(0)

tool_call = payload.get("toolCall") or {}
tool_name = tool_call.get("name") or ""
args = tool_call.get("args") or {}
error = payload.get("error") or ""

is_second_cerveau = (
    (tool_name == "call_mcp_tool" and args.get("ServerName") == "second-cerveau")
    or "second-cerveau" in tool_name
)

if is_second_cerveau and error:
    mcp_tool = args.get("ToolName") or tool_name or "inconnu"
    ts = datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec="seconds")
    log_dir = os.path.join(sys.argv[1], "..", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "second-cerveau-mcp-errors.log")

    lines = []
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()

    lines.append(f"{ts} | {mcp_tool} | echec")
    lines = lines[-100:]
    with open(log_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

print("{}")
' "$SCRIPT_DIR"
