"""Read-only, target-bound function tools under declared role ceilings."""

import hashlib
import re
from agents import function_tool, tool_namespace, WebSearchTool
from marketmind_orchestrator.agents.common import ToolCapability as C
from marketmind_orchestrator.forecast_repository.contexts import (
    AUTHORITY_PATHS,
    OPTIONAL_AUTHORITY_PATHS,
)
from .store import canonical


def tools_for(spec, repository, number, target=None, *, context=None):
    tools, functions = [], []
    if C.WEB_RESEARCH in spec.allowed_tool_capabilities:
        tools.append(WebSearchTool())
    if C.FORECAST_REPO_READ in spec.allowed_tool_capabilities:
        # Do not expose arbitrary files, even inside the repo (e.g. .env).
        allowed = set(AUTHORITY_PATHS) | set(OPTIONAL_AUTHORITY_PATHS)
        if context is not None:
            refs = [
                context.definition.ref,
                context.research.ref,
                context.forecast.ref,
                context.revisions.ref,
                context.results.ref,
                *context.model_outputs,
                *(d.ref for d in context.monitoring),
            ]
            allowed.update(ref.relative_path for ref in refs)
        elif target is None:
            round_context = repository.get_round_context(number, allow_dirty=True)
            allowed.update(
                d.ref.relative_path
                for d in (
                    round_context.questions,
                    round_context.forecasts,
                    round_context.revisions,
                    round_context.results,
                    *round_context.monitoring,
                )
            )
            for qid in round_context.question_ids:
                question = repository.get_question_context(
                    number, qid, allow_dirty=True
                )
                allowed.add(question.research.ref.relative_path)
                allowed.update(ref.relative_path for ref in question.model_outputs)

        # Round-wide roles may read only the intended dated result-observation
        # records, not arbitrary files added beside them. Question roles retain
        # their existing targeted research context and shared policy access.
        result_observations = set()
        if target is None:
            _, observations = repository.resolve_path(
                f"data/round_{number:02d}/observations",
                allow_directory=True,
                write=True,
            )
            if observations.is_dir():
                for item in observations.iterdir():
                    if re.fullmatch(r"results_review_[0-9]{8}\.json", item.name):
                        normalized, _ = repository.resolve_path(
                            item.relative_to(repository.root).as_posix(), write=True
                        )
                        allowed.add(normalized)
                        result_observations.add(normalized)

        # Local collector inputs are evidence too, but only explicitly configured
        # enabled sources for this question may enter its read scope.
        local_inputs = set()
        if context is not None and C.MONITORING_READ in spec.allowed_tool_capabilities:
            from marketmind_orchestrator.monitoring.models import Source

            watch_path = f"data/round_{number:02d}/monitoring/watchlist.yaml"
            for document in context.monitoring:
                if document.ref.relative_path != watch_path:
                    continue
                raw = document.data.get("questions", {}).get(target) or {}
                for item in raw.get("structured_sources", []):
                    source = Source.model_validate(item)
                    if source.enabled and source.source_type == "local_json":
                        normalized, _ = repository.resolve_path(source.path, write=True)
                        if not normalized.startswith(
                            f"data/round_{number:02d}/monitoring/inputs/"
                        ):
                            raise ValueError(
                                "Local values must be explicitly placed under monitoring/inputs"
                            )
                        local_inputs.add(normalized)
            allowed.update(local_inputs)

        @function_tool
        def read_forecasting_artifact(path: str) -> str:
            """Read an authorized local forecasting artifact with content-version provenance."""
            # The strict resolver checks symlinks without performing a write.
            normalized, _ = repository.resolve_path(path, write=True)
            if normalized not in allowed:
                raise ValueError("Artifact is outside this run read scope")
            if normalized in local_inputs or normalized in result_observations:
                repository.resolve_path(
                    normalized, write=True
                )  # Recheck symlinks at read time.
            ref = repository.read_artifact(normalized)
            if ref.size_bytes > 256_000:
                raise ValueError(
                    "Artifact too large; use a targeted summary or smaller artifact"
                )
            document = repository.read_document(normalized)
            value = document.model_dump(mode="json")
            if document.ref.kind in {"md", "qmd", "py", "txt"}:
                # Structured parsing intentionally returns None for prose. The
                # read tool must nevertheless provide its actual bounded text.
                text = repository.read_text(normalized)
                encoded = text.encode("utf-8")
                if len(encoded) > 256_000:
                    raise ValueError(
                        "Artifact too large; use a targeted summary or smaller artifact"
                    )
                if hashlib.sha256(encoded).hexdigest() != document.ref.content_sha256:
                    raise ValueError(
                        "Artifact changed while reading; reload current evidence"
                    )
                value["text"] = text
            return canonical(value)

        functions.append(read_forecasting_artifact)
    if C.MONITORING_READ in spec.allowed_tool_capabilities:

        @function_tool
        def read_monitoring_context() -> str:
            """Read existing targeted monitoring records. Does not scan or schedule anything."""
            current = (
                repository.get_question_context(number, target, allow_dirty=True)
                if target
                else repository.get_round_context(number, allow_dirty=True)
            )
            return canonical([d.model_dump(mode="json") for d in current.monitoring])

        functions.append(read_monitoring_context)
    if functions:
        tools.extend(
            tool_namespace(
                name="marketmind",
                description="Read-only local forecasting evidence",
                tools=functions,
            )
        )
    return tools
