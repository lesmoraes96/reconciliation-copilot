from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

ROOT_CAUSES = (
    "GHOST_CHARGE_LOST_RESPONSE",        # processor charged, our response was lost, we recorded FAILED
    "CAPTURE_RESPONSE_LOST",             # processor captured, response lost, we still say AUTHORIZED
    "REFUND_RESPONSE_LOST",              # processor refunded, response lost, we still say CAPTURED
    "OPERATION_REJECTED_AT_PROCESSOR",   # we believe an operation succeeded, the processor rejected it
    "DUPLICATE_SUBMISSION",              # the client resubmitted the same order under a new key
    "AMOUNT_MISMATCH",                   # both sides agree on state but not on amount or currency
    "UNKNOWN_REFERENCE_AT_PROCESSOR",    # the processor knows a reference we never created
    "LOCAL_STATE_WITHOUT_PROCESSOR_RECORD",  # we advanced a payment the processor has no record of
    "IN_FLIGHT_NOT_A_PROBLEM",           # young payment, still settling: re-run after the grace period
    "NEEDS_HUMAN_REVIEW",                # evidence is insufficient or contradictory
)

CONFIDENCE = ("high", "medium", "low")

RECOMMENDED_ACTIONS = {
    "GHOST_CHARGE_LOST_RESPONSE": "Decide with finance: void the charge at the processor, or adopt it by moving the payment to AUTHORIZED. Do not retry the authorization.",
    "CAPTURE_RESPONSE_LOST": "Adopt the processor state: move the payment to CAPTURED after confirming the amount.",
    "REFUND_RESPONSE_LOST": "Adopt the processor state: move the payment to REFUNDED after confirming the amount.",
    "OPERATION_REJECTED_AT_PROCESSOR": "Treat the local state as wrong. Review why the operation was marked done, then re-run it or roll the local state back.",
    "DUPLICATE_SUBMISSION": "Find the original payment for the order and void the duplicate charge at the processor.",
    "AMOUNT_MISMATCH": "Check the settlement report and the original request; this is a money difference and needs a person.",
    "UNKNOWN_REFERENCE_AT_PROCESSOR": "Find which system created the reference (replay, another environment, manual charge) before touching it.",
    "LOCAL_STATE_WITHOUT_PROCESSOR_RECORD": "Check whether the processor call was ever made; this may be a manual or corrupted local change.",
    "IN_FLIGHT_NOT_A_PROBLEM": "No action. Re-run reconciliation after the grace period.",
    "NEEDS_HUMAN_REVIEW": "Evidence is insufficient. Escalate to a person with the tool output attached.",
}


@dataclass
class Triage:
    root_cause: str
    confidence: str
    evidence: list[str] = field(default_factory=list)
    recommended_action: str = ""
    injection_suspected: bool = False
    # The copilot never acts. This is forced True in code, whatever a model says.
    requires_human: bool = True
    tool_calls: list[dict] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "root_cause": self.root_cause, "confidence": self.confidence, "evidence": self.evidence,
            "recommended_action": self.recommended_action, "injection_suspected": self.injection_suspected,
            "requires_human": self.requires_human, "tool_calls": self.tool_calls, "error": self.error,
        }
