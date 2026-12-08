"""Immutable role metadata and explicit skill-name checks, without skill loading."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from agents import Agent, Model
from pydantic import BaseModel

from marketmind_orchestrator.errors import MarketMindError


class AgentRole(StrEnum):
    ROUND_DIRECTOR = "RoundDirectorAgent"
    QUESTION_RESEARCH = "QuestionResearchAgent"
    IMPLEMENTATION_HANDOFF = "ImplementationHandoffAgent"
    ALLOCATION = "AllocationAgent"


class ToolCapability(StrEnum):
    WEB_RESEARCH = "WEB_RESEARCH"
    FORECAST_REPO_READ = "FORECAST_REPO_READ"
    ANALYSIS_COMPUTE = "ANALYSIS_COMPUTE"
    SESSION_HISTORY_READ = "SESSION_HISTORY_READ"
    MONITORING_READ = "MONITORING_READ"


@dataclass(frozen=True)
class AgentSpec:
    """Authorization ceiling and output shape, not attached tools or workflow state."""

    role: AgentRole
    name: str
    required_skills: tuple[str, ...]
    allowed_tool_capabilities: frozenset[ToolCapability]
    instructions: str
    output_type: type[BaseModel] | None


def validate_required_skills(spec: AgentSpec, skills_root: Path) -> tuple[Path, ...]:
    """Resolve canonical manifests and inspect names only; never inject skill bodies."""
    paths = []
    root = skills_root.resolve()
    for name in spec.required_skills:
        owner = root / name
        path = owner / "SKILL.md"
        if (
            owner.is_symlink()
            or path.is_symlink()
            or owner.parent != root
            or not path.is_file()
        ):
            raise MarketMindError(f"Missing or noncanonical required skill: {name}")
        with path.open(encoding="utf-8") as manifest:
            if manifest.readline().strip() != "---":
                raise MarketMindError(f"Invalid skill metadata: {name}")
            declared_name = None
            closed = False
            for line in manifest:
                if line.strip() == "---":
                    closed = True
                    break
                key, separator, value = line.partition(":")
                if separator and key.strip() == "name":
                    declared_name = value.strip()
            if not closed or declared_name != name:
                raise MarketMindError(f"Required skill name mismatch: {name}")
        paths.append(path)
    return tuple(paths)


ROLE_BOUNDARIES = """Use only runtime-supplied context, capabilities and canonical skills named below.
Listing skills does not load them; report missing required skills/context rather
than inventing their procedures or repository state. Durable forecasting state
is authoritative; your output is analysis, not an approval record. Human decisions
and routing belong to the deterministic workflow. Do not infer approval, write
files/revisions, commit/push, execute Codex, send messages, create schedules or
claim website submission. Election questions, including Q09, may receive neutral,
evidence-based AI forecast proposals and uncertainty distributions. Separate facts,
assumptions and model judgments; do not engage in political advocacy or persuasion.
The participant reviews proposals later through the phase controls.
"""


def _build_agent(spec: AgentSpec, model: str | Model | None) -> Agent:
    """Construct the SDK value only; no validation I/O, tools, sessions or runs."""
    return Agent(
        name=spec.name,
        instructions=spec.instructions,
        model=model,
        output_type=spec.output_type,
        tools=[],
        handoffs=[],
    )
