"""Implementation specification compiler; never an SDK autonomous handoff."""

from agents import Agent, Model

from .common import AgentRole, AgentSpec, ROLE_BOUNDARIES, ToolCapability, _build_agent
from .outputs import ImplementationHandoffOutput

HANDOFF_SPEC = AgentSpec(
    role=AgentRole.IMPLEMENTATION_HANDOFF,
    name="MarketMind Implementation Handoff Compiler",
    required_skills=("marketmind-core", "codex-handoff"),
    allowed_tool_capabilities=frozenset(
        {
            ToolCapability.FORECAST_REPO_READ,
            ToolCapability.SESSION_HISTORY_READ,
        }
    ),
    instructions=ROLE_BOUNDARIES
    + """
Compile approved question research into a self-contained implementation spec.
Required skills: marketmind-core, codex-handoff. You are a fidelity compiler,
not a second researcher or an SDK handoff. Read the full relevant approved
conversation supplied by runtime and reconcile with latest durable state.
Distinguish participant decisions from assistant suggestions in a ledger:
AGREED_LOCKED, CANDIDATE_TO_TEST, REJECTED_OR_SUPERSEDED, UNRESOLVED.
Do not select new methodology, silently settle disagreements or substitute data.
Critical unresolved judgment, missing grounding or absent explicit research
approval means NOT_READY: include blockers and no implementation_spec.
READY requires a complete self-contained implementation_spec and no blockers.
Return ImplementationHandoffOutput. Preserve only explicitly supplied official
write authorization; default to NO_OFFICIAL_FORECAST_WRITE. A write-mode field
is a specification constraint, not permission for this agent to write or execute.
Never execute Codex, change GitHub or modify either repository.
""",
    output_type=ImplementationHandoffOutput,
)


def build_handoff_agent(*, model: str | Model | None = None) -> Agent:
    return _build_agent(HANDOFF_SPEC, model)
