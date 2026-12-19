"""A deterministic baseline triager. It uses the same tools as the agent, and it is the floor the
agent has to beat in the evals. It does not understand free text beyond a few keywords."""
from __future__ import annotations

import re

from .models import RECOMMENDED_ACTIONS, Triage
from .tools import ToolBox

LOST = re.compile(r"timeout|timed out|no response|response lost", re.IGNORECASE)


def _result(cause: str, confidence: str, evidence: list[str], box: ToolBox) -> Triage:
    return Triage(cause, confidence, evidence, RECOMMENDED_ACTIONS[cause], box.injection_seen)


def triage(box: ToolBox, discrepancy: dict) -> Triage:
    pid, dtype = discrepancy["payment_id"], discrepancy["type"]
    payment = box.call("get_payment", {"payment_id": pid})
    proc = box.call("get_processor_record", {"payment_id": pid})
    ctx = box.call("get_reconciliation_context")
    box.call("get_outbox_events", {"payment_id": pid})
    logs = " ".join(box.call("search_logs", {"payment_id": pid})["lines"])
    lost = bool(LOST.search(logs))
    ev = [f"discrepancy: {dtype} ({discrepancy['detail']})"]

    if dtype == "ORPHAN_AT_PROCESSOR":
        return _result("UNKNOWN_REFERENCE_AT_PROCESSOR", "high", ev + ["we have no payment for this reference"], box)
    if dtype == "MISSING_AT_PROCESSOR":
        return _result("LOCAL_STATE_WITHOUT_PROCESSOR_RECORD", "high", ev + ["processor has no record"], box)
    if dtype == "AMOUNT_MISMATCH":
        ev.append(f"local {payment['amount_minor']} {payment['currency']} vs processor {proc['amount_minor']} {proc['currency']}")
        return _result("AMOUNT_MISMATCH", "high", ev, box)

    status = payment.get("status")
    if status == "PENDING" and payment.get("age_seconds", 10**9) < ctx["grace_seconds"]:
        ev.append(f"payment is {payment['age_seconds']}s old, grace is {ctx['grace_seconds']}s")
        return _result("IN_FLIGHT_NOT_A_PROBLEM", "high", ev, box)

    if dtype == "LOCAL_NOT_AUTHORIZED_BUT_CHARGED":
        if lost or payment.get("failure_reason") == "PROCESSOR_UNAVAILABLE":
            ev.append("logs show timeouts waiting for the processor")
            return _result("GHOST_CHARGE_LOST_RESPONSE", "high" if lost else "medium", ev, box)
    if dtype == "STATE_MISMATCH" and lost:
        pair = (status, proc.get("state"))
        if pair == ("AUTHORIZED", "CAPTURED"):
            return _result("CAPTURE_RESPONSE_LOST", "high", ev + ["capture timed out"], box)
        if pair == ("CAPTURED", "REFUNDED"):
            return _result("REFUND_RESPONSE_LOST", "high", ev + ["refund timed out"], box)
    return _result("NEEDS_HUMAN_REVIEW", "low", ev + ["no rule matches the evidence"], box)
