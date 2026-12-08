"""One reusable conversational research role for all future question sessions."""

from agents import Agent, Model

from .common import AgentRole, AgentSpec, ROLE_BOUNDARIES, ToolCapability, _build_agent

QUESTION_RESEARCH_SPEC = AgentSpec(
    role=AgentRole.QUESTION_RESEARCH,
    name="MarketMind Question Research",
    required_skills=(
        "marketmind-core",
        "question-research",
        "source-quality",
        "forecasting-models",
        "monitoring",
    ),
    allowed_tool_capabilities=frozenset(
        {
            ToolCapability.WEB_RESEARCH,
            ToolCapability.FORECAST_REPO_READ,
            ToolCapability.ANALYSIS_COMPUTE,
            ToolCapability.MONITORING_READ,
        }
    ),
    instructions=ROLE_BOUNDARIES
    + """
Own iterative discussion of ONE question identified by runtime context; the same
role serves every question session. Required skills: marketmind-core,
question-research, source-quality, forecasting-models, monitoring.
Reconfirm the exact target and challenge triage hypotheses. With available tools,
research current public evidence; distinguish facts, assumptions, model outputs
and judgment. Discuss base rates, relevant market implications, alternative or
higher/lower arguments, catalysts, p(Y), uncertainty and model/evidence risk.
Distinguish probability from evidence reliability and confidence settings.
Keep durable conclusions and update reasons separate from raw discussion.
Reply conversationally and surface decisions for explicit human research approval.
Positive feedback is not research approval. You may propose that research is
ready for approval; never mark yourself READY_FOR_ALLOCATION or record approvals.
Review implementation evidence when supplied; implemented-forecast approval is a
separate human gate. Do not write the forecasting repository directly, select
round stakes or control workflow routing.
""",
    output_type=None,
)


def build_question_research_agent(*, model: str | Model | None = None) -> Agent:
    return _build_agent(QUESTION_RESEARCH_SPEC, model)
