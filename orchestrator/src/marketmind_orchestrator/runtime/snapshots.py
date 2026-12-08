"""Deterministic immutable approval evidence, with verified local content hashes."""

from marketmind_orchestrator.agents import QUESTION_RESEARCH_SPEC
from .skills import materialize
from .store import now, session_id, version


def research_snapshot(app, number, qid):
    context = app.repository.get_question_context(number, qid, allow_dirty=True)
    _, skills = materialize(QUESTION_RESEARCH_SPEC, app.skills_root)
    refs = [
        context.definition.ref,
        context.research.ref,
        context.forecast.ref,
        context.revisions.ref,
        context.results.ref,
        *context.model_outputs,
        *(d.ref for d in context.monitoring),
    ]
    # Creation time retained as metadata. Repeated preview reuses the exact
    # canonical content/version when the evidence has not changed.
    value = dict(
        round_number=number,
        question_id=qid,
        session_id=session_id(number, qid),
        items=app.store.history(session_id(number, qid)),
        repository_head=context.snapshot.head_sha,
        refs=[r.model_dump(mode="json") for r in refs],
        research_artifact_version=context.research_version,
        role=str(QUESTION_RESEARCH_SPEC.role),
        skills=skills,
    )
    key = "research-preview:" + version("evidence", value)
    cached = app.store.get(key)
    if cached:
        app.store.load_snapshot(cached)
        return cached
    token = app.store.snapshot("research", number, qid, value | {"created_at": now()})
    app.store.put(key, token)
    return token


def resolve_research(app, token, number, qid):
    value = app.store.load_snapshot(token)
    if value["round_number"] != number or value["question_id"] != qid:
        raise ValueError("Research snapshot target changed")
    context = app.repository.get_question_context(number, qid, allow_dirty=True)
    monitoring_verified = False
    from marketmind_orchestrator.monitoring.repository import paths

    monitoring_paths = set(paths(number))
    for original in value["refs"]:
        ref = app.repository.read_artifact(original["relative_path"])
        if (ref.content_sha256, ref.exists) != (
            original["content_sha256"],
            original["exists"],
        ):
            if original["relative_path"] not in monitoring_paths:
                raise ValueError("Approved research evidence baseline changed")
            if not monitoring_verified:
                from marketmind_orchestrator.monitoring.compatibility import (
                    require_benign_monitoring,
                )

                require_benign_monitoring(
                    app,
                    number,
                    expected_head=value["repository_head"],
                    question_id=qid,
                    refs=value["refs"],
                )
                monitoring_verified = True
    return value["research_artifact_version"]
