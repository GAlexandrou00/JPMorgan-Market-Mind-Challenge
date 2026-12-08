"""Four analytical role definitions; importing creates no agents or execution state."""

from .allocation import ALLOCATION_SPEC, build_allocation_agent
from .handoff import HANDOFF_SPEC, build_handoff_agent
from .question_research import QUESTION_RESEARCH_SPEC, build_question_research_agent
from .round_director import ROUND_DIRECTOR_SPEC, build_round_director_agent

AGENT_SPECS = (
    ROUND_DIRECTOR_SPEC,
    QUESTION_RESEARCH_SPEC,
    HANDOFF_SPEC,
    ALLOCATION_SPEC,
)

__all__ = [
    "AGENT_SPECS",
    "ROUND_DIRECTOR_SPEC",
    "QUESTION_RESEARCH_SPEC",
    "HANDOFF_SPEC",
    "ALLOCATION_SPEC",
    "build_round_director_agent",
    "build_question_research_agent",
    "build_handoff_agent",
    "build_allocation_agent",
]
