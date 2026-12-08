"""F10 through real handlers, attached tools and a single-start replay.

Eight thousand real finite atoms include a positive1e-30 separated tail. The
scientific law is synthetic judgment; no competition records or state are used.
"""

from copy import deepcopy
from decimal import Decimal, localcontext
from pathlib import Path
import pytest

from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext, canonical, digest
from marketmind_orchestrator.proposal_pipeline.driver import AutomaticDriver, ReplayHost
from marketmind_orchestrator.proposal_pipeline.factory import create_coordinator
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.science import h_handler, l_handler
from marketmind_orchestrator.proposal_pipeline.profiles import compile_profile
from marketmind_orchestrator.proposal_pipeline.tools import attach_profile_tools


@pytest.fixture
def large_fixture():
    value = fixture(ten=False)
    q = value["request"]["questions"][0]
    size = 8000
    tail = Decimal("1e-30")
    with localcontext() as context:
        context.prec = 80
        unit = (1 - tail) / Decimal(size - 1)
        weights = [unit] * (size - 1) + [tail]
        weights[0] = 1 - sum(weights[1:], Decimal(0))
    law = {
        "type": "discrete",
        "nodes": [
            {"value": str(i if i < size - 1 else 1000000000), "weight": str(p)}
            for i, p in enumerate(weights)
        ],
    }
    q.pop("model", None)
    q["law"] = law
    q["parameter_basis"] = [
        {
            "parameter_id": "complete_probability_vector",
            "scope_model_hash": digest(law),
            "value_or_distribution_ref": digest(law),
            "units": "probability",
            "role": "FULL_FINITE_PREDICTIVE_LAW",
            "basis": "JUDGMENT",
            "rationale": "Synthetic transport/tail fixture; no source or calibration claim.",
            "uncertainty_method_or_absence": "EXPLICIT_SYNTHETIC_LAW",
            "integration_location": "FULL_LAW_ONCE",
        }
    ]
    q["target"]["physical_support"] = ["0", "1000000000"]
    q["independent_fields"] = deepcopy(q["target"])
    q["answers"] = ["0", "1", "1000000000"]
    q["decimal_places"] = 0
    source = value["request"]["sources"]["source_00"]["raw"]["questions"]["Q01"]
    from marketmind_orchestrator.proposal_pipeline.contracts import semantic_target_hash

    source["target_hash"] = semantic_target_hash(q["target"])
    source["model_inputs"] = {"judgmental_law_hash": digest(law)}
    # This is a different synthetic scientific target; explicitly rebind both
    # its original capture and its publication-status convention to that target.
    source["official_capture"]["target"] = deepcopy(q["target"])
    from marketmind_orchestrator.proposal_pipeline.intake import critical_values

    q["independent_fields"] = critical_values(q)
    q["void_parameter_basis"]["scope_model_hash"] = semantic_target_hash(q["target"])
    import hashlib

    q["capture_binding"]["snapshot_hash"] = hashlib.sha256(
        canonical(value["request"]["sources"]["source_00"]["raw"])
    ).hexdigest()
    return value


def test_large_law_actual_attached_scientific_tool_delivers_bounded_reference(
    large_fixture, tmp_path
):
    from marketmind.forecasting.law_store import LawStore

    request = large_fixture["request"]
    q = request["questions"][0]
    ctx = HandlerContext(request, "Q01", "H02", {}, tmp_path, "2026-11-01T12:00:00Z")
    attached = attach_profile_tools(
        compile_profile("H3"),
        ctx,
        payload={"target": q["target"], "cutoff": request["cutoff"]},
        context_isolation="PAYOUT_BLIND_ENFORCED",
    )
    result = attached["tools"]["fit"]({"view_hash": attached["view"]["view_hash"]})
    assert len(canonical(result)) < 128 * 1024
    ref = result["result"]["law"]["law_ref"]
    full = LawStore((tmp_path / "laws").absolute()).get(ref)
    assert len(full["nodes"]) == 8000 and Decimal(
        full["nodes"][-1]["weight"]
    ) == Decimal("1e-30")
    assert ref["raw_bytes"] > 128 * 1024 and ref["stored_bytes"] < ref["raw_bytes"]


def test_large_law_calculator_scores_the_complete_separated_tail(
    large_fixture, tmp_path
):
    request = large_fixture["request"]
    result = l_handler(
        HandlerContext(request, "Q01", "L02", {}, tmp_path, "2026-11-01T12:00:00Z")
    )
    selected = next(
        r for r in result.output["candidates"] if r["answer"] == "1000000000"
    )
    assert Decimal(selected["probabilities"]["bullseye"]) == Decimal("1e-30")
    assert Decimal(selected["probabilities"]["partial_only"]) == 0
    assert sum(map(Decimal, selected["probabilities"].values())) == 1


def test_large_law_single_start_replay_compacts_real_receipts_and_host_delivery(
    large_fixture, tmp_path
):
    value = large_fixture
    coordinator = create_coordinator(tmp_path, tmp_path / "state")
    work = coordinator.create(value["request"], event_id="start-large-law-boundary")[
        "work_order_id"
    ]
    deliveries = []

    class CheckedReplay(ReplayHost):
        def perform(self, task, delivery):
            delivered = len(canonical(delivery))
            deliveries.append(delivered)
            assert delivered <= 128 * 1024
            laws = delivery["view"]["payload"].get("laws", [])
            assert "nodes" not in str(laws)
            assert laws and any(
                "law_ref" in law or "payload_ref" in law for law in laws
            )
            return super().perform(task, delivery)

    result = AutomaticDriver(
        coordinator, CheckedReplay(value["host_outputs"]), max_iterations=1000
    ).run(work, output=tmp_path / "proposal.json")
    assert result["status"] == "PROPOSAL_CONDITIONAL"
    assert result["participant_intermediate_inputs"] == 0 and deliveries
    packet = result["export"]["packet"]
    row = packet["questions"][0]
    candidate = next(r for r in row["candidate_rows"] if r["answer"] == "1000000000")
    assert Decimal(candidate["probabilities"]["bullseye"]) == Decimal("1e-30")
    assert row["entry_status"] == "PROPOSED_NOT_ENTERED"
    status = coordinator.status(work)
    assert status["current_receipts"]["Q01:P04"]["current"]
