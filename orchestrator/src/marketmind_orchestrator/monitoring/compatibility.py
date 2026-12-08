"""Narrow proof that completed benign monitoring did not change approved inputs."""

import hashlib
from .repository import paths, history
from marketmind_orchestrator.forecast_repository.readers import parse


def require_benign_monitoring(app, number, *, expected_head, question_id=None, refs=()):
    repo = app.repository
    snapshot = repo.require_authoritative_state()
    if snapshot.head_sha == expected_head:
        return snapshot
    repo.git.run(["merge-base", "--is-ancestor", expected_head, snapshot.head_sha])
    # Inspect every intermediate commit, including a protected edit later
    # reverted. An endpoint diff alone is not an authorization proof.
    changed = (
        repo.git.run(
            ["log", "-m", "--format=", "--name-only", "-z", expected_head + "..HEAD"]
        )
        .decode()
        .split("\0")
    )
    allowed = set(paths(number))
    if {p.strip("\n") for p in changed if p.strip("\n")} - allowed:
        raise ValueError("Approved repository HEAD changed outside monitoring")
    for name in ("events.jsonl", "runs.jsonl"):
        path = f"data/round_{number:02d}/monitoring/{name}"
        previous = repo.git.run(["show", expected_head + ":" + path])
        current = (repo.root / path).read_bytes()
        if not current.startswith(previous):
            raise ValueError("Approved monitoring history was rewritten")
    for original in refs:
        if original["relative_path"] not in allowed:
            continue
        if original["relative_path"].endswith(("events.jsonl", "runs.jsonl")):
            raw = (repo.root / original["relative_path"]).read_bytes()[
                : original["size_bytes"]
            ]
            if hashlib.sha256(raw).hexdigest() != original["content_sha256"]:
                raise ValueError("Approved monitoring history prefix changed")
    records = history(repo, number)
    old = repo.git.run(
        ["show", expected_head + f":data/round_{number:02d}/monitoring/runs.jsonl"]
    )
    before = {r["run_id"] for r in parse("runs.jsonl", old)}
    added = [run for run in records["runs.jsonl"] if run["run_id"] not in before]
    latest = {}
    for run in records["runs.jsonl"]:
        if run["run_id"] not in before:
            for qid in run["targeted_questions"]:
                latest[qid] = (
                    run["notes"].get("monitoring_status")
                    if isinstance(run["notes"], dict)
                    else None
                )
    selected = (
        {question_id}
        if question_id
        else set(app.workflow.get_round(number).required_question_ids)
    )
    if not latest or any(
        status not in {"CLEAR", "NEW_NO_UPDATE_REQUIRED"}
        for qid, status in latest.items()
        if qid in selected
    ):
        if not empty_configuration_checks(repo, number, expected_head, added):
            raise ValueError("New monitoring evidence is incomplete or requires review")
    if any(p["question_id"] in selected for p in app.monitoring.store.pending(number)):
        raise ValueError("New monitoring evidence still awaits interpretation")
    return snapshot


def empty_configuration_checks(repo, number, expected_head, added):
    """A check with no collection is a coverage warning, not new research.

    Permit only the known missing-configuration result. Preserve the warning;
    failed collection, assessments, new evidence and altered source state block.
    The caller has already checked every commit and append-only histories.
    """
    gap = ["Question monitoring sources/queries need research"]
    if not added:
        return False
    for run in added:
        notes = run["notes"]
        if (
            run["status"] != "failed"
            or run["attempted_sources"]
            or run["succeeded_sources"]
            or run["failed_sources"]
            or run["completed_questions"]
            or not isinstance(notes, dict)
            or notes.get("assessment") is not None
            or notes.get("monitoring_status") != "MONITORING_INCOMPLETE"
            or notes.get("gaps") != gap
        ):
            return False
    base = f"data/round_{number:02d}/monitoring/"
    original_events = repo.git.run(
        ["show", expected_head + ":" + base + "events.jsonl"]
    )
    if original_events != (repo.root / (base + "events.jsonl")).read_bytes():
        return False
    commits = repo.git.run(["rev-list", expected_head + "..HEAD"]).decode().splitlines()
    if any(
        repo.git.run(["show", commit + ":" + base + "events.jsonl"]) != original_events
        for commit in commits
    ):
        return False
    old = parse(
        "state.json", repo.git.run(["show", expected_head + ":" + base + "state.json"])
    )
    current = repo.read_document(base + "state.json").data
    old_sources, new_sources = (
        old.get("source_versions", {}),
        current.get("source_versions", {}),
    )
    if {k: v for k, v in old.items() if k != "source_versions"} != {
        k: v for k, v in current.items() if k != "source_versions"
    }:
        return False
    latest = {qid: run for run in added for qid in run["targeted_questions"]}
    permitted = {"question:" + qid for qid in latest}
    if {k: v for k, v in old_sources.items() if k not in permitted} != {
        k: v for k, v in new_sources.items() if k not in permitted
    }:
        return False
    for qid, run in latest.items():
        expected = dict(
            assessment_id=None,
            gaps=gap,
            last_checked=run["completed_at"],
            run_id=run["run_id"],
            status="MONITORING_INCOMPLETE",
        )
        if new_sources.get("question:" + qid) != expected:
            return False
    return True
