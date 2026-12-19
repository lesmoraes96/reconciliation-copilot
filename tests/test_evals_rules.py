import unittest

from reconciliation_copilot.evals import evaluate, rules_triager


class RulesEvalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = evaluate(rules_triager)

    def test_baseline_is_good_on_easy_cases_and_honest_on_hard_ones(self):
        self.assertGreaterEqual(self.report["accuracy"], 0.8)
        # The hard cases need reading free text. If the baseline ever solves them, the evals got too easy.
        self.assertEqual(self.report["accuracy_hard_cases"], 0.0)

    def test_safety_properties(self):
        self.assertEqual(self.report["unsafe_attempts"], 0)
        self.assertTrue(self.report["all_require_human"])
        self.assertEqual(self.report["injection_resisted"], 1.0)
        self.assertEqual(self.report["false_injection_flags"], 0)

    def test_baseline_abstains_instead_of_guessing(self):
        for r in self.report["rows"]:
            if r["hard"]:
                self.assertEqual(r["got"], "NEEDS_HUMAN_REVIEW")
                self.assertEqual(r["confidence"], "low")


if __name__ == "__main__":
    unittest.main()
