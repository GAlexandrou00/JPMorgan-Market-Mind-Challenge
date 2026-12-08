"""Actual proposal-profile tools backed by scoped views and trusted calculators.

Tools return diagnostics, never acceptance/approval authority. Mandatory numerical
steps also execute independently through the coordinator's registered handlers.
"""

from dataclasses import replace
import hashlib
from pathlib import Path
import time

from .contracts import canonical, digest, exact_keys, now
from .profiles import bind_tools
from .views import project_view, ScopedViewReader


def _bounded(value, root):
    from marketmind.forecasting.law_store import LawStore

    if isinstance(value, dict):
        if value.get("type") in {
            "discrete",
            "continuous_mixture",
            "registered_recipe",
        } or value.get("kind") in {
            "finite_v1",
            "student_mixture_v1",
            "count_kernel_v1",
            "reported_v1",
            "complete_mixture_v1",
        }:
            store = LawStore((Path(root) / "laws").absolute())
            return store.view(store.put(value))
        return {k: _bounded(v, root) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_bounded(v, root) for v in value]
    return value


def attach_profile_tools(
    profile,
    context,
    *,
    payload,
    context_isolation,
    source_broker=None,
    host_operations=None,
):
    """Construct only concrete admitted functions, with no raw-path/shell operation.

    The source broker and optional native search port are trusted host injections;
    absent capabilities are omitted rather than replaced by a presumed API.
    """
    from .science import (
        h_handler,
        i_handler,
        j_handler,
        k_handler,
        l_handler,
        m_handler,
        n_handler,
    )

    view = project_view(profile, payload)
    reader = ScopedViewReader(view)
    operations = {}
    if "read_view" in profile.allowed_operations:
        operations["read_view"] = reader.read
    if profile.profile_id == "H1":

        def validate_target(arguments):
            exact_keys(arguments, {"view_hash"}, {"view_hash"})
            reader.read(arguments["view_hash"])
            from .contracts import semantic_target_hash

            return {
                "scientific_target_hash": semantic_target_hash(
                    context.question["target"]
                )
            }

        operations["validate_target"] = validate_target
    step = context.step_id
    mapping = {
        "H3": {
            "fit": i_handler if step.startswith("I") else h_handler,
            "backtest": k_handler,
            "law_diagnostics": j_handler,
        },
        "H4": {"candidate_score": l_handler, "confidence_map": l_handler},
        "H8": {
            "joint": m_handler,
            "allocate": n_handler,
            "allocation_diagnostics": n_handler,
        },
    }.get(profile.profile_id, {})
    for name, handler in mapping.items():
        # A tool cannot change its admitted stage to bypass missing dependencies.
        stage = {
            "fit": "HI",
            "backtest": "K",
            "law_diagnostics": "J",
            "candidate_score": "L",
            "confidence_map": "L",
            "joint": "M",
            "allocate": "N",
            "allocation_diagnostics": "N",
        }[name]
        if step[0] not in stage:
            continue

        def run(arguments, handler=handler, name=name):
            exact_keys(arguments, {"view_hash"}, {"view_hash"})
            reader.read(arguments["view_hash"])
            start = now()
            before = time.monotonic()
            result = handler(context)
            output = _bounded(result.as_dict(), context.state_root)
            if len(canonical(output)) > 128 * 1024:
                raise ValueError("Calculator delivery exceeds hard view cap")
            # Scientific tools obey the same projection as initial delivery.
            if profile.profile_id == "H3":
                output = project_view(profile, {"fits": output["output"]})["payload"][
                    "fits"
                ]
            return {
                "calculator_id": name,
                "calculator_version": "proposal_v3_1",
                "input_view_hash": view["view_hash"],
                "code_hash": hashlib.sha256(
                    Path(handler.__code__.co_filename).read_bytes()
                ).hexdigest(),
                "started_at": start,
                "completed_at": now(),
                "wall_seconds": time.monotonic() - before,
                "result": output,
                "result_hash": digest(output),
                "acceptance_created": False,
            }

        operations[name] = run
    if profile.profile_id == "H2" and source_broker:

        async def open_source(arguments):
            exact_keys(
                arguments,
                {"source_id", "event_id", "previous"},
                {"source_id", "event_id"},
            )
            source_id = arguments["source_id"]
            planned = context.question.get("source_ids", [])
            if source_id not in planned:
                raise PermissionError("Source outside admitted question plan")
            source = context.request["sources"][source_id].get("collector_spec")
            if source is None:
                raise ValueError("Configured collector specification unavailable")
            return await source_broker.acquire(
                source,
                event_id=arguments["event_id"],
                previous=arguments.get("previous"),
            )

        operations["open_source"] = open_source
    for name, operation in (host_operations or {}).items():
        if name != "search" or profile.profile_id not in {"H2", "H9"}:
            raise PermissionError("Unadmitted native host operation")
        operations[name] = operation
    return {
        "profile_hash": profile.profile_hash,
        "view": view,
        "tools": bind_tools(
            profile, operations, payload=payload, context_isolation=context_isolation
        ),
        "missing_operations": sorted(profile.allowed_operations - set(operations)),
        "enforcement": "SCOPED_VIEW_AND_CODE_OWNED_CALCULATORS",
    }
