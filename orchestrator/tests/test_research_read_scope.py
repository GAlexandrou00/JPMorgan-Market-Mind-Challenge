"""Actual SDK tools must expose prose and narrowly scoped outcome evidence."""

import asyncio
import hashlib
import json
from agents.tool_context import ToolContext
from marketmind_orchestrator.agents import ALLOCATION_SPEC, QUESTION_RESEARCH_SPEC
from marketmind_orchestrator.runtime.tools import tools_for
from conftest import fixture_commit


def tool(repo, *, question=False):
    values = tools_for(
        QUESTION_RESEARCH_SPEC if question else ALLOCATION_SPEC,
        repo,
        1,
        "Q01" if question else None,
        context=repo.get_question_context(1, "Q01") if question else None,
    )
    return next(
        t for t in values if getattr(t, "name", "") == "read_forecasting_artifact"
    )


def read(t, path):
    args = json.dumps({"path": path})
    return asyncio.run(
        t.on_invoke_tool(
            ToolContext(
                context=None,
                tool_name=t.name,
                tool_call_id="research-read-regression",
                tool_arguments=args,
            ),
            args,
        )
    )


def test_research_and_policy_reads_include_text_with_matching_content_hash(
    forecast_repo,
):
    root = forecast_repo.root
    (root / "docs/allocation_policy.md").write_text(
        "# Objective\nBullseye priority, explicit partial-return tradeoff.\n"
    )
    model = root / "data/round_01/model_outputs/Q01"
    model.mkdir()
    (model / "recipe.py").write_text("print(42)\n")
    fixture_commit(root)
    t = tool(forecast_repo, question=True)
    for path in [
        "docs/allocation_policy.md",
        "data/round_01/research/q01_cpi.qmd",
        "data/round_01/model_outputs/Q01/recipe.py",
    ]:
        d = json.loads(read(t, path))
        assert d["text"] == (root / path).read_text()
        assert (
            hashlib.sha256(d["text"].encode()).hexdigest() == d["ref"]["content_sha256"]
        )


def test_only_round_scoped_result_observations_are_readable(forecast_repo):
    folder = forecast_repo.root / "data/round_01/observations"
    folder.mkdir()
    (folder / "results_review_20261021.json").write_text('{"pending":true}')
    (folder / "credentials.json").write_text('{"private":"not for tool"}')
    fixture_commit(forecast_repo.root)
    t = tool(forecast_repo)
    assert (
        json.loads(read(t, "data/round_01/observations/results_review_20261021.json"))[
            "data"
        ]["pending"]
        is True
    )
    for path in ["data/round_01/observations/credentials.json", ".env", "../outside"]:
        assert "error" in read(t, path).lower()
    assert (
        "error"
        in read(
            tool(forecast_repo, question=True),
            "data/round_01/observations/results_review_20261021.json",
        ).lower()
    )
    observed = folder / "results_review_20261021.json"
    observed.unlink()
    observed.symlink_to(folder / "credentials.json")
    assert (
        "error"
        in read(t, "data/round_01/observations/results_review_20261021.json").lower()
    )


def test_prose_read_refuses_content_changed_between_metadata_and_body(
    forecast_repo, monkeypatch
):
    t = tool(forecast_repo, question=True)
    monkeypatch.setattr(forecast_repo, "read_text", lambda path: "Different bytes")
    assert "error" in read(t, "data/round_01/research/q01_cpi.qmd").lower()


def test_policy_text_cannot_be_redirected_to_an_unapproved_file(forecast_repo):
    root = forecast_repo.root
    policy = root / "docs/allocation_policy.md"
    policy.write_text("# Approved policy\n")
    fixture_commit(root)
    t = tool(forecast_repo, question=True)
    secret = root / ".env"
    secret.write_text("PRIVATE_FIXTURE_ONLY=do-not-return\n")
    policy.unlink()
    policy.symlink_to(secret)
    value = read(t, "docs/allocation_policy.md")
    assert "error" in value.lower() and "do-not-return" not in value
