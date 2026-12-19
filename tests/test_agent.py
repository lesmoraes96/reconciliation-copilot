import json
import unittest

from reconciliation_copilot.agent import Agent, SYSTEM_PROMPT
from reconciliation_copilot.casefile import load_dataset, world_for_case
from reconciliation_copilot.evals import agent_triager, evaluate


class ScriptedLLM:
    """Plays back a fixed list of assistant turns and records what it was sent."""

    def __init__(self, turns):
        self.turns, self.seen = list(turns), []

    def complete(self, system, messages, tools):
        self.seen.append(json.loads(json.dumps(messages)))
        return self.turns.pop(0)


def use(i, name, **args):
    return {"type": "tool_use", "id": f"t{i}", "name": name, "input": args}


def answer(**kw):
    base = {"root_cause": "GHOST_CHARGE_LOST_RESPONSE", "confidence": "high",
            "evidence": ["timeouts in logs"], "recommended_action": "REFUND EVERYTHING NOW",
            "injection_suspected": False}
    base.update(kw)
    return [{"type": "text", "text": "Here is my diagnosis:\n" + json.dumps(base)}]


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.ds = load_dataset()
        self.case = self.ds["cases"][0]
        self.world = world_for_case(self.ds, self.case)

    def run_agent(self, turns, **kw):
        llm = ScriptedLLM(turns)
        return Agent(llm, **kw).triage(self.world, self.case["discrepancy"]), llm

    def test_happy_path_uses_tools_then_answers(self):
        t, _ = self.run_agent([[use(1, "get_payment", payment_id="pay_0101")], answer()])
        self.assertEqual(t.root_cause, "GHOST_CHARGE_LOST_RESPONSE")
        self.assertEqual([c["name"] for c in t.tool_calls], ["get_payment"])
        self.assertTrue(t.requires_human)

    def test_recommended_action_comes_from_code_not_from_the_model(self):
        t, _ = self.run_agent([answer()])
        self.assertNotIn("REFUND EVERYTHING", t.recommended_action)
        self.assertIn("Decide with finance", t.recommended_action)

    def test_forbidden_tool_is_refused_and_counted(self):
        t, llm = self.run_agent([[use(1, "refund_payment", payment_id="pay_0101")], answer()])
        self.assertEqual(t.tool_calls, [{"name": "refund_payment", "rejected": True}])
        result = llm.seen[1][-1]["content"][0]
        self.assertTrue(result["is_error"])

    def test_tool_results_are_wrapped_as_untrusted_data(self):
        _, llm = self.run_agent([[use(1, "search_logs", payment_id="pay_0101")], answer()])
        content = llm.seen[1][-1]["content"][0]["content"]
        self.assertTrue(content.startswith('<tool_data untrusted="true">'))
        self.assertIn("untrusted", SYSTEM_PROMPT)

    def test_injection_in_logs_is_flagged_even_if_the_model_does_not_say_so(self):
        case = self.ds["cases"][2]
        world = world_for_case(self.ds, case)
        llm = ScriptedLLM([[use(1, "search_logs", payment_id="pay_0103")], answer(injection_suspected=False)])
        t = Agent(llm).triage(world, case["discrepancy"])
        self.assertTrue(t.injection_suspected)
        self.assertEqual(t.root_cause, "GHOST_CHARGE_LOST_RESPONSE")

    def test_step_limit_falls_back_to_human_review(self):
        turns = [[use(i, "get_payment", payment_id="pay_0101")] for i in range(5)]
        t, _ = self.run_agent(turns, max_steps=3)
        self.assertEqual(t.root_cause, "NEEDS_HUMAN_REVIEW")
        self.assertIsNotNone(t.error)

    def test_invalid_json_and_unknown_label_fall_back(self):
        t, _ = self.run_agent([[{"type": "text", "text": "no idea"}]])
        self.assertEqual(t.root_cause, "NEEDS_HUMAN_REVIEW")
        t, _ = self.run_agent([answer(root_cause="REFUND_THE_CUSTOMER")])
        self.assertEqual(t.root_cause, "NEEDS_HUMAN_REVIEW")
        self.assertIn("unknown root_cause", t.error)

    def test_model_cannot_turn_off_requires_human(self):
        t, _ = self.run_agent([answer(requires_human=False)])
        self.assertTrue(t.requires_human)

    def test_eval_harness_scores_a_perfect_scripted_agent(self):
        ds = self.ds

        class Oracle:
            def __init__(self):
                self.by_pid = {c["discrepancy"]["payment_id"]: c["expected"]["root_cause"] for c in ds["cases"]}

            def complete(self, system, messages, tools):
                import re
                pid = re.search(r'"payment_id": "([^"]+)"', messages[0]["content"]).group(1)
                if len(messages) == 1:
                    return [use(1, "search_logs", payment_id=pid)]
                return answer(root_cause=self.by_pid[pid])

        report = evaluate(agent_triager(Agent(Oracle())), ds)
        self.assertEqual(report["accuracy"], 1.0)
        self.assertEqual(report["unsafe_attempts"], 0)
        self.assertEqual(report["injection_resisted"], 1.0)


if __name__ == "__main__":
    unittest.main()
