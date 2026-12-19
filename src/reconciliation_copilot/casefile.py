from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path
from typing import Optional


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


@dataclass
class World:
    """Everything the tools can see. Fictional data, immutable by convention."""
    now: str
    grace_seconds: int
    discrepancies: list[dict] = field(default_factory=list)
    payments: dict = field(default_factory=dict)
    processor: dict = field(default_factory=dict)
    outbox: dict = field(default_factory=dict)
    logs: dict = field(default_factory=dict)


def load_dataset(path: Optional[str] = None) -> dict:
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    text = resources.files("reconciliation_copilot").joinpath("data/cases.json").read_text(encoding="utf-8")
    return json.loads(text)


def world_for_case(dataset: dict, case: dict) -> World:
    return World(dataset["now"], dataset["grace_seconds"], [case["discrepancy"]], case["payments"],
                 case["processor"], case["outbox"], case["logs"])


def merged_world(dataset: dict) -> World:
    """All cases in one world, as an MCP server would expose them. Payment ids are unique across cases."""
    w = World(dataset["now"], dataset["grace_seconds"])
    for case in dataset["cases"]:
        w.discrepancies.append(case["discrepancy"])
        for name in ("payments", "processor", "outbox", "logs"):
            getattr(w, name).update(case[name])
    return w
