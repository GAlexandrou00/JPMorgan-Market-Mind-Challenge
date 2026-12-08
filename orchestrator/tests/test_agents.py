"""Offline construction, immutable role policies and SDK output compatibility."""

import os
import socket
import sqlite3
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest
from agents import Agent, AgentOutputSchema, Runner

from marketmind_orchestrator.agents import (
    AGENT_SPECS,
    ALLOCATION_SPEC,
    HANDOFF_SPEC,
    QUESTION_RESEARCH_SPEC,
    ROUND_DIRECTOR_SPEC,
    build_allocation_agent,
    build_handoff_agent,
    build_question_research_agent,
    build_round_director_agent,
)
from marketmind_orchestrator.agents.common import (
    AgentRole,
    ToolCapability,
    validate_required_skills,
)
from marketmind_orchestrator.errors import MarketMindError

SKILLS = Path(__file__).resolve().parents[1] / "skills"
BUILDERS = (
    (ROUND_DIRECTOR_SPEC, build_round_director_agent),
    (QUESTION_RESEARCH_SPEC, build_question_research_agent),
    (HANDOFF_SPEC, build_handoff_agent),
    (ALLOCATION_SPEC, build_allocation_agent),
)


@pytest.mark.parametrize(
    "spec,builder",
    BUILDERS,
    ids=lambda value: getattr(value, "name", getattr(value, "__name__", str(value))),
)
def test_builders_are_offline_values(spec, builder, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Agent construction attempted a runtime side effect")

    assert "OPENAI_API_KEY" not in os.environ
    for method in ("run", "run_sync", "run_streamed"):
        monkeypatch.setattr(Runner, method, denied)
    monkeypatch.setattr(socket, "create_connection", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(sqlite3, "connect", denied)
    monkeypatch.setattr(Path, "open", denied)
    monkeypatch.setattr(Path, "mkdir", denied)
    agent = builder()
    assert isinstance(agent, Agent)
    assert agent.name == spec.name
    assert agent.instructions == spec.instructions
    assert agent.output_type is spec.output_type
    assert agent.model is None
    assert agent.tools == [] and agent.handoffs == [] and agent.mcp_servers == []
    assert (
        builder(model="runtime-model-placeholder").model == "runtime-model-placeholder"
    )
    assert builder() is not agent


def test_exact_role_policies_are_immutable_and_least_privilege():
    expected = {
        AgentRole.ROUND_DIRECTOR: (
            {"marketmind-core", "round-triage", "source-quality", "forecasting-models"},
            {
                ToolCapability.WEB_RESEARCH,
                ToolCapability.FORECAST_REPO_READ,
                ToolCapability.ANALYSIS_COMPUTE,
            },
        ),
        AgentRole.QUESTION_RESEARCH: (
            {
                "marketmind-core",
                "question-research",
                "source-quality",
                "forecasting-models",
                "monitoring",
            },
            {
                ToolCapability.WEB_RESEARCH,
                ToolCapability.FORECAST_REPO_READ,
                ToolCapability.ANALYSIS_COMPUTE,
                ToolCapability.MONITORING_READ,
            },
        ),
        AgentRole.IMPLEMENTATION_HANDOFF: (
            {"marketmind-core", "codex-handoff"},
            {ToolCapability.FORECAST_REPO_READ, ToolCapability.SESSION_HISTORY_READ},
        ),
        AgentRole.ALLOCATION: (
            {"marketmind-core", "allocation", "source-quality", "monitoring"},
            {
                ToolCapability.FORECAST_REPO_READ,
                ToolCapability.ANALYSIS_COMPUTE,
                ToolCapability.MONITORING_READ,
            },
        ),
    }
    assert len(AGENT_SPECS) == 4
    assert {spec.role for spec in AGENT_SPECS} == set(expected)
    assert len({spec.name for spec in AGENT_SPECS}) == 4
    assert set(ToolCapability) == {
        ToolCapability.WEB_RESEARCH,
        ToolCapability.FORECAST_REPO_READ,
        ToolCapability.ANALYSIS_COMPUTE,
        ToolCapability.SESSION_HISTORY_READ,
        ToolCapability.MONITORING_READ,
    }
    for spec in AGENT_SPECS:
        skills, capabilities = expected[spec.role]
        assert set(spec.required_skills) == skills
        assert len(spec.required_skills) == len(skills)
        assert spec.allowed_tool_capabilities == capabilities
        assert isinstance(spec.required_skills, tuple)
        assert isinstance(spec.allowed_tool_capabilities, frozenset)
        with pytest.raises(FrozenInstanceError):
            spec.name = "mutated"
        paths = validate_required_skills(spec, SKILLS)
        assert {path.parent.name for path in paths} == skills
        for path in paths:
            assert path.read_text().strip() not in spec.instructions
        assert len(spec.instructions.split()) < 400
        # Shared stable policy markers, not exact whole-prompt matching.
        assert (
            "AI forecast proposals" in spec.instructions
            and "political advocacy or persuasion" in spec.instructions
        )
        assert "Do not infer approval" in spec.instructions


@pytest.mark.parametrize("failure", ["missing", "mismatch", "unclosed", "symlink"])
def test_skill_resolution_rejects_bad_metadata_or_noncanonical_files(tmp_path, failure):
    owner = tmp_path / "marketmind-core"
    owner.mkdir()
    path = owner / "SKILL.md"
    if failure == "mismatch":
        path.write_text("---\nname: wrong-name\n---\n")
    elif failure == "unclosed":
        path.write_text("---\nname: marketmind-core\n")
    elif failure == "symlink":
        other = tmp_path / "copy.md"
        other.write_text("---\nname: marketmind-core\n---\n")
        path.symlink_to(other)
    spec = replace(HANDOFF_SPEC, required_skills=("marketmind-core",))
    with pytest.raises(MarketMindError):
        validate_required_skills(spec, tmp_path)


def test_conversational_research_and_strict_structured_output_modes():
    assert build_question_research_agent().output_type is None
    assert "ONE question" in QUESTION_RESEARCH_SPEC.instructions
    assert (
        "Positive feedback is not research approval"
        in QUESTION_RESEARCH_SPEC.instructions
    )
    assert (
        "never mark yourself READY_FOR_ALLOCATION"
        in QUESTION_RESEARCH_SPEC.instructions
    )
    for spec in (ROUND_DIRECTOR_SPEC, HANDOFF_SPEC, ALLOCATION_SPEC):
        schema = AgentOutputSchema(spec.output_type)
        assert schema.is_strict_json_schema()
        assert schema.json_schema()["additionalProperties"] is False
