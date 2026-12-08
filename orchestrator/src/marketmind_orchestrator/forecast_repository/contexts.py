"""Targeted, provenance-preserving reads of inspected forecasting conventions."""

import hashlib
import json
import re
from decimal import Decimal
from .errors import RepositoryIntegrityError
from .schemas import (
    RepositoryAuthorityBundle,
    RepositoryDocument,
    RoundRepositoryContext,
    QuestionRepositoryContext,
)

AUTHORITY_PATHS = ("README.md", "config/competition.yaml")
OPTIONAL_AUTHORITY_PATHS = ("config/allocation.yaml", "docs/allocation_policy.md")
FORECAST_COLUMNS = "question_id,forecast,stake,confidence,p_bullseye,p_partial_only,p_miss,expected_gross_payout,expected_profit,submitted_at,last_updated_at,status".split(
    ","
)
RESULT_COLUMNS = "question_id,actual_outcome,resolved_at,resolution_source,absolute_error,bullseye_hit,partial_hit,miss,stake_at_lock,payout,net_profit,notes".split(
    ","
)
MONITORING_FILES = (
    "watchlist.yaml",
    "catalysts.yaml",
    "state.json",
    "events.jsonl",
    "runs.jsonl",
    "digest.md",
)


def finish(repo, snapshot, documents, refs=(), *, allow_dirty=False):
    repo.git.require_state(expected_head=snapshot.head_sha, clean=not allow_dirty)
    repo.validate_artifact_versions(
        [*(d.ref for d in documents), *refs], expected_head=snapshot.head_sha
    )
    repo.git.require_state(expected_head=snapshot.head_sha, clean=not allow_dirty)


def authority_bundle(repo):
    snapshot = repo.require_authoritative_state()
    paths = (
        *AUTHORITY_PATHS,
        *(
            p
            for p in OPTIONAL_AUTHORITY_PATHS
            if repo.read_artifact(p, repository_head=snapshot.head_sha).exists
        ),
    )
    documents = tuple(
        repo.read_document(p, repository_head=snapshot.head_sha) for p in paths
    )
    finish(repo, snapshot, documents)
    return RepositoryAuthorityBundle(snapshot=snapshot, documents=documents)


def table(document, columns, ids):
    data = document.data
    if not isinstance(data, dict) or data.get("columns") != columns:
        raise RepositoryIntegrityError(
            f"Unexpected CSV schema: {document.ref.relative_path}"
        )
    rows = data["rows"]
    row_ids = [row["question_id"] for row in rows]
    if len(set(row_ids)) != len(row_ids) or not set(row_ids) <= set(ids):
        raise RepositoryIntegrityError(
            f"Duplicate/unknown CSV question: {document.ref.relative_path}"
        )


def check_revisions(document, ids):
    previous = None
    for number, record in enumerate(document.data, 1):
        if (
            record.get("question_id") not in ids
            or record.get("previous_hash") != previous
            or not record.get("reason")
            or not record.get("timestamp")
        ):
            raise RepositoryIntegrityError(f"Invalid numerical history: line {number}")
        content = {k: v for k, v in record.items() if k != "record_hash"}
        encoded = json.dumps(
            content,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            default=lambda v: str(v) if isinstance(v, Decimal) else v.isoformat(),
        ).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        if record.get("record_hash") != digest:
            raise RepositoryIntegrityError(
                f"Numerical history hash mismatch: line {number}"
            )
        previous = digest


def round_context(repo, number, *, allow_dirty=False):
    if type(number) is not int or number < 1:
        raise RepositoryIntegrityError("Round number must be a positive integer")
    snapshot = repo.git.require_state(clean=not allow_dirty)
    config = repo.read_document(
        "config/competition.yaml", repository_head=snapshot.head_sha
    )
    try:
        total = config.data["rounds"]["total"]
        if type(total) is not int or number > total:
            raise ValueError()
        base = f"data/round_{number:02d}"
        questions = repo.read_document(
            f"{base}/questions.yaml", repository_head=snapshot.head_sha
        )
        definitions = questions.data["questions"]
        ids = tuple(item["question_id"] for item in definitions)
        if (
            questions.data["round"]["number"] != number
            or not ids
            or len(set(ids)) != len(ids)
            or any(not re.fullmatch(r"Q[0-9]{2}", q) for q in ids)
        ):
            raise ValueError()
    except (KeyError, TypeError, ValueError):
        raise RepositoryIntegrityError("Invalid round/question definitions") from None
    forecasts, revisions, results = (
        repo.read_document(f"{base}/{name}", repository_head=snapshot.head_sha)
        for name in ("forecasts.csv", "revisions.jsonl", "results.csv")
    )
    table(forecasts, FORECAST_COLUMNS, ids)
    table(results, RESULT_COLUMNS, ids)
    check_revisions(revisions, ids)
    monitoring = tuple(
        repo.read_document(
            f"{base}/monitoring/{name}", repository_head=snapshot.head_sha
        )
        for name in MONITORING_FILES
        if repo.resolve_path(f"{base}/monitoring/{name}")[1].exists()
    )
    for doc in monitoring:
        if doc.ref.kind in ("yaml", "json") and not isinstance(doc.data, dict):
            raise RepositoryIntegrityError(
                f"Expected monitoring object: {doc.ref.relative_path}"
            )
        if (
            isinstance(doc.data, dict)
            and "round" in doc.data
            and doc.data["round"] != number
        ):
            raise RepositoryIntegrityError("Monitoring round mismatch")
        name = doc.ref.relative_path.rsplit("/", 1)[-1]
        if name == "watchlist.yaml":
            targets = doc.data.get("questions")
            if (
                not isinstance(targets, dict)
                or not set(targets) <= set(ids)
                or any(not isinstance(v, dict) for v in targets.values())
            ):
                raise RepositoryIntegrityError(
                    "Invalid monitoring watchlist question mapping"
                )
        if name == "catalysts.yaml":
            events = doc.data.get("events")
            if not isinstance(events, list) or any(
                not isinstance(e, dict)
                or not isinstance(e.get("question_ids"), list)
                or not all(isinstance(q, str) and q in ids for q in e["question_ids"])
                for e in events
            ):
                raise RepositoryIntegrityError("Invalid catalyst question references")
        if doc.ref.kind == "jsonl":
            key = (
                "question_ids"
                if doc.ref.relative_path.endswith("events.jsonl")
                else "targeted_questions"
            )
            for row in doc.data:
                if not isinstance(row.get(key), list) or not all(
                    isinstance(q, str) and q in ids for q in row[key]
                ):
                    raise RepositoryIntegrityError(
                        f"Invalid monitoring question references: {doc.ref.relative_path}"
                    )
    finish(
        repo,
        snapshot,
        (config, questions, forecasts, revisions, results, *monitoring),
        allow_dirty=allow_dirty,
    )
    return RoundRepositoryContext(
        snapshot=snapshot,
        round_number=number,
        question_ids=ids,
        questions=questions,
        forecasts=forecasts,
        revisions=revisions,
        results=results,
        monitoring=monitoring,
    )


def filtered(document, data):
    return RepositoryDocument(ref=document.ref, data=data)


def discover_models(repo, base, ids, qid, head):
    _, root = repo.resolve_path(f"{base}/model_outputs", allow_directory=True)
    refs, unresolved = [], []
    # Directory convention QXX owns outputs. Shared README is not run evidence.
    if root.exists():
        for path in sorted(root.rglob("*")):
            if path.is_dir():
                if path.is_symlink():
                    raise RepositoryIntegrityError(
                        "Symlink model directories are not discoverable"
                    )
                continue
            relative = path.relative_to(repo.root).as_posix()
            ref = repo.read_artifact(relative, repository_head=head)
            parts = path.relative_to(root).parts
            if len(parts) >= 2 and parts[0] in ids:
                if parts[0] == qid:
                    refs.append(ref)
            elif parts != ("README.md",):
                unresolved.append(relative)
    return tuple(refs), tuple(unresolved)


def question_context(repo, number, qid, *, allow_dirty=False):
    context = round_context(repo, number, allow_dirty=allow_dirty)
    if qid not in context.question_ids:
        raise RepositoryIntegrityError("Unknown question ID")
    base = f"data/round_{number:02d}"
    _, folder = repo.resolve_path(f"{base}/research", allow_directory=True)
    files = sorted(
        p
        for p in folder.glob("*.qmd")
        if p.name == f"{qid.lower()}.qmd" or p.name.startswith(f"{qid.lower()}_")
    )
    if len(files) != 1:
        raise RepositoryIntegrityError(
            f"Research discovery for {qid}: expected one QMD, found {len(files)}"
        )
    research = repo.read_document(
        files[0].relative_to(repo.root).as_posix(),
        repository_head=context.snapshot.head_sha,
    )
    definition = next(
        item
        for item in context.questions.data["questions"]
        if item["question_id"] == qid
    )
    row = next(
        (r for r in context.forecasts.data["rows"] if r["question_id"] == qid), None
    )
    state = (
        "NO_ROW"
        if row is None
        else (
            "BLANK_DRAFT"
            if not row["forecast"]
            else "POPULATED_DRAFT"
            if row["status"] == "draft"
            else "RECORDED_STATE"
        )
    )
    monitoring = []
    for doc in context.monitoring:
        name = doc.ref.relative_path.rsplit("/", 1)[-1]
        data = doc.data
        if name == "watchlist.yaml":
            data = {k: v for k, v in data.items() if k != "questions"} | {
                "questions": {qid: data.get("questions", {}).get(qid)}
            }
        elif name == "catalysts.yaml":
            data = {k: v for k, v in data.items() if k != "events"} | {
                "events": [
                    e
                    for e in data.get("events", [])
                    if qid in e.get("question_ids", [])
                ]
            }
        elif name in ("events.jsonl", "runs.jsonl"):
            key = "question_ids" if name == "events.jsonl" else "targeted_questions"
            data = [e for e in data if qid in e[key]]
        elif name == "digest.md":
            # Round-wide interpreted digest retained as a reference, not duplicated into every question.
            data = None
        # state.json is explicitly shared source/scan state, not attributed to a question.
        monitoring.append(filtered(doc, data))
    models, unresolved = discover_models(
        repo, base, context.question_ids, qid, context.snapshot.head_sha
    )
    docs = (
        context.questions,
        context.forecasts,
        context.revisions,
        context.results,
        research,
        *context.monitoring,
    )
    finish(repo, context.snapshot, docs, models, allow_dirty=allow_dirty)
    return QuestionRepositoryContext(
        snapshot=context.snapshot,
        round_number=number,
        question_id=qid,
        definition=filtered(context.questions, definition),
        research=research,
        research_version=research.ref.content_version,
        forecast=filtered(context.forecasts, row),
        forecast_state=state,
        revisions=filtered(
            context.revisions,
            [r for r in context.revisions.data if r["question_id"] == qid],
        ),
        results=filtered(
            context.results,
            [r for r in context.results.data["rows"] if r["question_id"] == qid],
        ),
        model_outputs=models,
        unresolved_model_paths=unresolved,
        monitoring=tuple(monitoring),
    )
