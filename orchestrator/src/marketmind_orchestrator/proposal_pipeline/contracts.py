"""Transport-only contracts. No proposal record grants operational authority."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from typing import Callable

OUTCOMES = frozenset(
    {"ACCEPTED", "CONDITIONAL", "NOT_APPLICABLE", "INCOMPLETE", "FAILED"}
)
TERMINAL = frozenset(
    {
        "CANCELLED",
        "PROPOSAL_READY",
        "PROPOSAL_CONDITIONAL",
        "DEADLINE_EXHAUSTED",
        "BUDGET_EXHAUSTED",
    }
)
DENIED = (
    "approve_research",
    "approve_implementation",
    "approve_allocation",
    "official_write",
    "submission",
    "trade",
    "schedule",
    "deploy",
    "paid_inference",
    "git_publication",
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def instant(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Timestamp must be an aware ISO string")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Naive timestamp rejected")
    return result.astimezone(timezone.utc)


def canonical(value) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
        default=lambda v: (
            str(v)
            if isinstance(v, Decimal)
            else (_ for _ in ()).throw(TypeError(type(v).__name__))
        ),
    ).encode()


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def exact_keys(value: dict, allowed: set[str], required: set[str] = frozenset()):
    if not isinstance(value, dict) or set(value) - allowed or required - set(value):
        raise ValueError("Missing or undeclared transport fields")


def validate_json(value):
    """Reject executable/path-like transport escape hatches and nonfinite numbers."""
    canonical(value)
    if isinstance(value, dict):
        if any(
            k in value
            for k in (
                "OPENAI_API_KEY",
                "access_token",
                "refresh_token",
                "authorization_header",
                "hidden_reasoning",
            )
        ):
            raise ValueError("Secret/hidden reasoning field rejected")
        for v in value.values():
            validate_json(v)
    elif isinstance(value, list):
        for v in value:
            validate_json(v)


@dataclass(frozen=True)
class HandlerResult:
    outcome: str
    output: dict
    evidence_class: str = "JUDGMENTAL"
    calculation_status: str = "NOT_RUN"
    limitations: tuple[str, ...] = ()

    def __post_init__(self):
        if self.outcome not in OUTCOMES:
            raise ValueError("Unknown step outcome")
        validate_json(self.output)
        if self.outcome == "NOT_APPLICABLE" and not self.output.get("reason_code"):
            raise ValueError("NOT_APPLICABLE requires a coded reason")

    def as_dict(self):
        return {
            "outcome": self.outcome,
            "output": self.output,
            "evidence_class": self.evidence_class,
            "calculation_status": self.calculation_status,
            "limitations": list(self.limitations),
        }


@dataclass(frozen=True)
class HandlerContext:
    request: dict
    scope: str
    step_id: str
    parents: dict[str, dict]
    state_root: Path
    accepted_at: str
    host_output: dict | None = None
    reads: set[str] = field(default_factory=set, compare=False)
    cancellation_check: Callable[[], bool] | None = field(
        default=None, compare=False, repr=False
    )
    artifact_resolver: Callable | None = field(default=None, compare=False, repr=False)

    @property
    def question(self):
        return next(
            (q for q in self.request["questions"] if q["question_id"] == self.scope),
            None,
        )

    def parent(self, step_id: str, scope: str | None = None):
        key = f"{scope or self.scope}:{step_id}"
        if key not in self.parents:
            matches = [k for k in self.parents if k.endswith(":" + step_id)]
            if len(matches) != 1:
                raise KeyError(f"Missing/ambiguous parent {key}")
            key = matches[0]
        self.reads.add(key)
        value = self.parents[key]["output"]
        return self.artifact_resolver(value) if self.artifact_resolver else value


Handler = Callable[[HandlerContext], HandlerResult]


def semantic_target(target):
    from dataclasses import fields
    from marketmind.forecasting.contracts import ScientificTarget, strict_from_mapping

    allowed = {f.name for f in fields(ScientificTarget)}
    return strict_from_mapping(
        ScientificTarget, {k: v for k, v in target.items() if k in allowed}
    )


def semantic_target_hash(target):
    return semantic_target(target).semantic_hash
