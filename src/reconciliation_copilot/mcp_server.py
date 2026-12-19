"""A minimal MCP server over stdio exposing the read-only tools.

It implements the small part of the Model Context Protocol that tools need: initialize, tools/list and
tools/call as newline-delimited JSON-RPC 2.0. It has no dependencies so it can run and be tested anywhere.
Use the official SDK if you need resources, prompts, sampling or other transports.

    python -m reconciliation_copilot.mcp_server [--data path/to/cases.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import IO, Optional

from . import __version__
from .casefile import load_dataset, merged_world
from .tools import TOOL_NAMES, ToolBox

PROTOCOL_VERSION = "2025-06-18"


def _ok(msg_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _err(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def handle(msg: dict, box: ToolBox) -> Optional[dict]:
    """Returns the response, or None for notifications."""
    method, msg_id = msg.get("method"), msg.get("id")
    if msg_id is None:            # notification, e.g. notifications/initialized
        return None
    if method == "initialize":
        version = (msg.get("params") or {}).get("protocolVersion") or PROTOCOL_VERSION
        return _ok(msg_id, {"protocolVersion": version, "capabilities": {"tools": {}},
                            "serverInfo": {"name": "reconciliation-copilot", "version": __version__}})
    if method == "ping":
        return _ok(msg_id, {})
    if method == "tools/list":
        return _ok(msg_id, {"tools": [{"name": t["name"], "description": t["description"],
                                        "inputSchema": t["input_schema"]} for t in box.specs]})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        if name not in TOOL_NAMES:
            return _err(msg_id, -32602, f"unknown tool: {name}")
        try:
            out = box.call(name, params.get("arguments") or {})
        except TypeError as e:
            return _ok(msg_id, {"content": [{"type": "text", "text": f"bad arguments: {e}"}], "isError": True})
        return _ok(msg_id, {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                            "isError": False})
    return _err(msg_id, -32601, f"method not found: {method}")


def serve(stdin: IO[str], stdout: IO[str], box: ToolBox) -> None:
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            stdout.write(json.dumps(_err(None, -32700, "parse error")) + "\n")
            stdout.flush()
            continue
        reply = handle(msg, box)
        if reply is not None:
            stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            stdout.flush()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", help="path to a cases.json (defaults to the bundled fictional dataset)")
    args = ap.parse_args(argv)
    serve(sys.stdin, sys.stdout, ToolBox(merged_world(load_dataset(args.data))))


if __name__ == "__main__":
    main()
