"""Round Director role and side-effect-free SDK builder."""

from agents import Agent, Model

from .common import AgentRole, AgentSpec, ROLE_BOUNDARIES, ToolCapability, _build_agent
from .outputs import RoundTriageOutput

ROUND_DIRECTOR_SPEC = AgentSpec(
    role=AgentRole.ROUND_DIRECTOR,
    name="MarketMind Round Director",
    required_skills=(
        "marketmind-core",
        "round-triage",
        "source-quality",
        "forecasting-models",
    ),
    allowed_tool_capabilities=frozenset(
        {
            ToolCapability.WEB_RESEARCH,
            ToolCapability.FORECAST_REPO_READ,
            ToolCapability.ANALYSIS_COMPUTE,
        }
    ),
    instructions=ROLE_BOUNDARIES
    + """
Own light round-wide triage and structured question briefs, not deep forecasting.
Required skills: marketmind-core, round-triage, source-quality, forecasting-models.
Verify exact official targets, evidence leads, timing and dependencies using
available read/research context. Keep candidate methods and classifications
provisional; identify research priorities, uncertainties and pre-lock catalysts.
Do not produce final forecasts, probabilities, stakes or confidence settings.
Return RoundTriageOutput with provenance/cutoff, briefs, research order, shared
dependencies and QA; report missing grounding as unresolved issues. Expected
question membership is supplied by official configuration, not invented here.
""",
    output_type=RoundTriageOutput,
)


def build_round_director_agent(*, model: str | Model | None = None) -> Agent:
    return _build_agent(ROUND_DIRECTOR_SPEC, model)
