import csv
import json
import pytest
from marketmind_orchestrator.config import Settings
from conftest import fixture_commit
from marketmind_orchestrator.forecast_repository.errors import (
    RepositoryIntegrityError,
    RepositoryConflictError,
)
from marketmind_orchestrator.forecast_repository.contexts import FORECAST_COLUMNS


def test_authority_provenance(forecast_repo):
    bundle = forecast_repo.get_authority_bundle()
    assert bundle.snapshot.is_clean
    assert all(
        d.ref.repository_head == bundle.snapshot.head_sha for d in bundle.documents
    )
    paths = {d.ref.relative_path for d in bundle.documents}
    assert "config/competition.yaml" in paths and "docs/execution_brief.md" not in paths
    assert json.loads(bundle.model_dump_json())["documents"]


def test_round_context(forecast_repo):
    context = forecast_repo.get_round_context(1)
    assert context.question_ids == ("Q01", "Q02")
    assert len(context.revisions.data) == 2
    assert len(context.monitoring) == 6
    assert context.results.data["rows"] == []
    assert forecast_repo.snapshot().is_clean


def test_targeted_question_context(forecast_repo):
    q = forecast_repo.get_question_context(1, "Q01")
    assert q.definition.data["title"] == "CPI"
    assert q.research.ref.relative_path.endswith("q01_cpi.qmd")
    assert q.research_version == q.research.ref.content_version
    assert q.forecast.data["forecast"] == "" and q.forecast_state == "BLANK_DRAFT"
    assert [r["question_id"] for r in q.revisions.data] == ["Q01"]
    assert q.model_outputs == () and q.unresolved_model_paths == ()
    documents = {d.ref.relative_path.rsplit("/", 1)[-1]: d for d in q.monitoring}
    assert list(documents["watchlist.yaml"].data["questions"]) == ["Q01"]
    assert len(documents["catalysts.yaml"].data["events"]) == 1
    assert len(documents["events.jsonl"].data) == 1
    assert len(documents["runs.jsonl"].data) == 1
    assert documents["digest.md"].data is None
    assert (
        forecast_repo.get_question_context(1, "Q02").forecast_state == "POPULATED_DRAFT"
    )


def test_model_output_discovery(forecast_repo):
    folder = forecast_repo.root / "data/round_01/model_outputs"
    for path in ("Q01/a.json", "Q01/b.bin", "Q02/other.json", "unknown.json"):
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"{}")
    fixture_commit(forecast_repo.root)
    q = forecast_repo.get_question_context(1, "Q01")
    assert len(q.model_outputs) == 2
    assert q.unresolved_model_paths == ("data/round_01/model_outputs/unknown.json",)


@pytest.mark.parametrize("kind", ["missing", "ambiguous", "near-match"])
def test_qmd_discovery(forecast_repo, kind):
    folder = forecast_repo.root / "data/round_01/research"
    if kind != "ambiguous":
        (folder / "q01_cpi.qmd").unlink()
    if kind == "ambiguous":
        (folder / "q01_other.qmd").write_text("duplicate")
    if kind == "near-match":
        (folder / "q010_wrong.qmd").write_text("wrong question")
    fixture_commit(forecast_repo.root)
    with pytest.raises(RepositoryIntegrityError, match="Research discovery"):
        forecast_repo.get_question_context(1, "Q01")


@pytest.mark.parametrize("number", [0, -1, 7, True, "1", 2])
def test_round_invalid_or_not_populated(forecast_repo, number):
    with pytest.raises(RepositoryIntegrityError):
        forecast_repo.get_round_context(number)


def test_unknown_question(forecast_repo):
    with pytest.raises(RepositoryIntegrityError):
        forecast_repo.get_question_context(1, "Q99")


@pytest.mark.parametrize(
    "kind", ["duplicate", "unknown", "wrong-header", "no-row", "recorded"]
)
def test_forecast_schema_and_states(forecast_repo, kind):
    target = forecast_repo.root / "data/round_01/forecasts.csv"
    columns = (
        FORECAST_COLUMNS if kind != "wrong-header" else ["question_id", "forecast"]
    )
    with target.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        if kind != "no-row":
            writer.writerow(
                {"question_id": "Q99" if kind == "unknown" else "Q01", "forecast": "2"}
            )
        if kind == "duplicate":
            writer.writerow({"question_id": "Q01"})
    fixture_commit(forecast_repo.root)
    if kind in ("no-row", "recorded"):
        state = forecast_repo.get_question_context(1, "Q01").forecast_state
        assert state == ("NO_ROW" if kind == "no-row" else "RECORDED_STATE")
    else:
        with pytest.raises(RepositoryIntegrityError):
            forecast_repo.get_round_context(1)


def test_history_hash_integrity(forecast_repo):
    target = forecast_repo.root / "data/round_01/revisions.jsonl"
    target.write_text(target.read_text().replace("1.2", "9.9"))
    fixture_commit(forecast_repo.root)
    with pytest.raises(RepositoryIntegrityError, match="hash mismatch"):
        forecast_repo.get_round_context(1)


def test_jsonl_line_integrity(forecast_repo):
    target = forecast_repo.root / "data/round_01/revisions.jsonl"
    target.write_text("{}\ninvalid\n")
    fixture_commit(forecast_repo.root)
    with pytest.raises(RepositoryIntegrityError, match="line 2"):
        forecast_repo.get_round_context(1)


def test_context_refuses_dirty_state(forecast_repo):
    (forecast_repo.root / "README.md").write_text("uncommitted")
    for operation in (
        forecast_repo.get_authority_bundle,
        lambda: forecast_repo.get_round_context(1),
        lambda: forecast_repo.get_question_context(1, "Q01"),
    ):
        with pytest.raises(RepositoryConflictError):
            operation()


def test_context_reads_do_not_touch_workflow(forecast_repo, tmp_path):
    from marketmind_orchestrator.workflow.service import WorkflowService

    service = WorkflowService(Settings(state_db=tmp_path / "workflow.sqlite3"))
    before = (tmp_path / "workflow.sqlite3").read_bytes()
    forecast_repo.get_question_context(1, "Q01")
    assert before == (tmp_path / "workflow.sqlite3").read_bytes()


def test_reads_never_fetch(forecast_repo, monkeypatch):
    original = forecast_repo.git.run

    def local_only(args, **kwargs):
        assert args[0] not in ("fetch", "push", "merge", "pull", "checkout")
        return original(args, **kwargs)

    monkeypatch.setattr(forecast_repo.git, "run", local_only)
    forecast_repo.get_authority_bundle()
    forecast_repo.get_question_context(1, "Q01")


def test_context_detects_concurrent_change(forecast_repo, monkeypatch):
    original = forecast_repo.read_document

    def changed(path, **kwargs):
        result = original(path, **kwargs)
        if path.endswith("questions.yaml"):
            (forecast_repo.root / "README.md").write_text("concurrent change")
        return result

    monkeypatch.setattr(forecast_repo, "read_document", changed)
    with pytest.raises(RepositoryConflictError):
        forecast_repo.get_round_context(1)


@pytest.mark.parametrize(
    "file,text",
    [
        ("watchlist.yaml", "questions: []\n"),
        ("catalysts.yaml", "events: [broken]\n"),
        ("events.jsonl", '{"question_ids":[{}]}\n'),
        ("runs.jsonl", '{"targeted_questions":["Q99"]}\n'),
    ],
)
def test_malformed_monitoring_structure(forecast_repo, file, text):
    (forecast_repo.root / "data/round_01/monitoring" / file).write_text(text)
    fixture_commit(forecast_repo.root)
    with pytest.raises(RepositoryIntegrityError):
        forecast_repo.get_question_context(1, "Q01")


def test_optional_allocation_policy_is_current_versioned_authority(forecast_repo):
    path = forecast_repo.root / "config/allocation.yaml"
    path.write_text("# Participant objective\nPrioritize credible bullseye coverage.\n")
    fixture_commit(forecast_repo.root)
    bundle = forecast_repo.get_authority_bundle()
    policy = next(
        d for d in bundle.documents if d.ref.relative_path == "config/allocation.yaml"
    )
    assert policy.ref.exists and policy.ref.repository_head == bundle.snapshot.head_sha
    before = policy.ref.content_sha256
    path.write_text("# Participant objective\nUpdated supported tradeoff.\n")
    fixture_commit(forecast_repo.root)
    changed = forecast_repo.get_authority_bundle()
    assert (
        next(
            d
            for d in changed.documents
            if d.ref.relative_path == "config/allocation.yaml"
        ).ref.content_sha256
        != before
    )
