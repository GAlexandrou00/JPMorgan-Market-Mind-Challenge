"""Exercise the actual SDK tool boundary used by monitoring reviews, offline."""

import asyncio
import json
from agents.tool_context import ToolContext
from marketmind_orchestrator.agents import AGENT_SPECS
from marketmind_orchestrator.agents.common import AgentRole
from marketmind_orchestrator.runtime.tools import tools_for


def read_tool(monitor):
    spec = next(s for s in AGENT_SPECS if s.role == AgentRole.QUESTION_RESEARCH)
    tools = tools_for(
        spec,
        monitor.repo,
        1,
        "Q01",
        context=monitor.repo.get_question_context(1, "Q01", allow_dirty=True),
    )
    return next(
        t for t in tools if getattr(t, "name", "") == "read_forecasting_artifact"
    )


def invoke(tool, path):
    arguments = json.dumps({"path": path})
    return asyncio.run(
        tool.on_invoke_tool(
            ToolContext(
                context=None,
                tool_name=tool.name,
                tool_call_id="local-reread",
                tool_arguments=arguments,
            ),
            arguments,
        )
    )


def test_configured_target_local_source_can_be_reread(monitor):
    result = invoke(read_tool(monitor), "data/round_01/monitoring/inputs/Q01.json")
    document = json.loads(result)
    assert document["data"] == {"value": 1}
    assert document["ref"]["content_sha256"]


def test_local_reread_keeps_question_and_path_boundaries(monitor):
    base = monitor.repo.root / "data/round_01/monitoring/inputs"
    (base / "unconfigured.json").write_text('{"private":true}')
    tool = read_tool(monitor)
    for path in [
        "data/round_01/monitoring/inputs/Q02.json",
        "data/round_01/monitoring/inputs/unconfigured.json",
        ".env",
        "../outside",
    ]:
        assert "error" in invoke(tool, path).lower()
    path = base / "Q01.json"
    path.unlink()
    path.symlink_to(monitor.repo.root / "README.md")
    assert "error" in invoke(tool, "data/round_01/monitoring/inputs/Q01.json").lower()
