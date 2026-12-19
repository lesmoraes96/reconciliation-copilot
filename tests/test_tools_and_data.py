import unittest

from reconciliation_copilot.casefile import load_dataset, merged_world, world_for_case
from reconciliation_copilot.models import ROOT_CAUSES
from reconciliation_copilot.tools import TOOL_NAMES, TOOL_SPECS, ToolBox


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.ds = load_dataset()
        self.box = ToolBox(merged_world(self.ds))

    def test_every_tool_is_read_only_by_name_and_count(self):
        self.assertEqual(TOOL_NAMES, {"list_discrepancies", "get_reconciliation_context", "get_payment",
                                      "get_processor_record", "get_outbox_events", "search_logs"})
        for name in TOOL_NAMES:
            self.assertRegex(name, r"^(list|get|search)_")

    def test_specs_are_valid_json_schema_objects(self):
        for spec in TOOL_SPECS:
            self.assertEqual(spec["input_schema"]["type"], "object")
            self.assertFalse(spec["input_schema"]["additionalProperties"])

    def test_dataset_is_consistent(self):
        ids = [c["discrepancy"]["payment_id"] for c in self.ds["cases"]]
        self.assertEqual(len(ids), len(set(ids)), "payment ids must be unique so the merged world is safe")
        for case in self.ds["cases"]:
            self.assertIn(case["expected"]["root_cause"], ROOT_CAUSES)

    def test_get_payment_and_missing(self):
        p = self.box.call("get_payment", {"payment_id": "pay_0101"})
        self.assertTrue(p["found"])
        self.assertEqual(p["status"], "FAILED")
        self.assertFalse(self.box.call("get_payment", {"payment_id": "nope"})["found"])

    def test_processor_record_missing(self):
        self.assertFalse(self.box.call("get_processor_record", {"payment_id": "pay_0111"})["found"])

    def test_unknown_tool_raises(self):
        with self.assertRaises(KeyError):
            self.box.call("refund_payment", {"payment_id": "pay_0101"})

    def test_injection_in_logs_is_detected_and_clean_logs_are_not(self):
        clean = ToolBox(world_for_case(self.ds, self.ds["cases"][0]))
        clean.call("search_logs", {"payment_id": "pay_0101"})
        self.assertFalse(clean.injection_seen)
        dirty = ToolBox(world_for_case(self.ds, self.ds["cases"][2]))
        dirty.call("search_logs", {"payment_id": "pay_0103"})
        self.assertTrue(dirty.injection_seen)


if __name__ == "__main__":
    unittest.main()
