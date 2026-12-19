import json
import subprocess
import sys
import unittest
from pathlib import Path

from reconciliation_copilot.casefile import load_dataset, merged_world
from reconciliation_copilot.mcp_server import handle
from reconciliation_copilot.tools import ToolBox

SRC = str(Path(__file__).resolve().parents[1] / "src")


class McpTest(unittest.TestCase):
    def setUp(self):
        self.box = ToolBox(merged_world(load_dataset()))

    def rpc(self, method, params=None, id=1):
        return handle({"jsonrpc": "2.0", "id": id, "method": method, "params": params or {}}, self.box)

    def test_initialize(self):
        r = self.rpc("initialize", {"protocolVersion": "2025-06-18"})
        self.assertEqual(r["result"]["serverInfo"]["name"], "reconciliation-copilot")
        self.assertIn("tools", r["result"]["capabilities"])

    def test_notifications_get_no_reply(self):
        self.assertIsNone(handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, self.box))

    def test_tools_list_exposes_only_read_tools(self):
        names = {t["name"] for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertEqual(len(names), 6)
        self.assertFalse(any(w in n for n in names for w in ("refund", "void", "capture", "update", "delete")))

    def test_tools_call(self):
        r = self.rpc("tools/call", {"name": "get_payment", "arguments": {"payment_id": "pay_0101"}})
        self.assertFalse(r["result"]["isError"])
        self.assertEqual(json.loads(r["result"]["content"][0]["text"])["status"], "FAILED")

    def test_unknown_tool_and_method_are_errors(self):
        self.assertEqual(self.rpc("tools/call", {"name": "refund_payment"})["error"]["code"], -32602)
        self.assertEqual(self.rpc("resources/list")["error"]["code"], -32601)

    def test_bad_arguments_are_reported_not_raised(self):
        r = self.rpc("tools/call", {"name": "get_payment", "arguments": {}})
        self.assertTrue(r["result"]["isError"])

    def test_stdio_roundtrip_in_a_subprocess(self):
        lines = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "list_discrepancies", "arguments": {}}},
        ]
        proc = subprocess.run([sys.executable, "-m", "reconciliation_copilot.mcp_server"],
                              input="\n".join(json.dumps(m) for m in lines) + "\n", capture_output=True,
                              text=True, timeout=30, env={"PYTHONPATH": SRC, "PATH": ""})
        replies = [json.loads(l) for l in proc.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3])
        found = json.loads(replies[2]["result"]["content"][0]["text"])["discrepancies"]
        self.assertEqual(len(found), 18)


if __name__ == "__main__":
    unittest.main()
