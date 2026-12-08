"""Verify frozen research scoring, version integrity and absence of decision writes."""

from decimal import Decimal as D
from pathlib import Path
import json
import shutil
import pytest
from marketmind.forecasting.round_package import (
    calculate_round,
    calculate_question,
    score_law,
    continuous_cdf,
    sha256,
)
from marketmind.models import PayoutDefinition

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def isolated(tmp_path):
    from archive_helpers import initialize

    initialize(tmp_path)
    # Exercise the legacy manifest reader, not the archive adapter.
    shutil.rmtree(tmp_path / "rounds")
    for question in sorted((ROOT / "rounds/round_01/questions").iterdir()):
        record = json.loads((question / "model_inputs.json").read_text())
        for version, item in record["versions"].items():
            folder = (
                tmp_path
                / "data/round_01/model_outputs"
                / record["question_id"]
                / version
            )
            folder.mkdir(parents=True)
            (folder / "input.json").write_text(json.dumps(item["input"]))
            # Minimal synthetic executable tests isolated execution and immutable inputs.
            (folder / "research-calculate.py").write_text(
                "print('synthetic execution completed')\n"
            )
            manifest = {
                "question_id": record["question_id"],
                "schema_version": 1,
                "files": {
                    name: sha256(folder / name)
                    for name in ("input.json", "research-calculate.py")
                },
                "question_definitions_sha256": sha256(
                    tmp_path / "data/round_01/questions.yaml"
                ),
                "reproduction_inputs": ["research-calculate.py"],
            }
            (folder / "manifest.json").write_text(json.dumps(manifest))
    return tmp_path


def test_all_ten_reproduce_without_file_changes(isolated):
    before = {str(p): sha256(p) for p in isolated.rglob("*") if p.is_file()}
    rows = calculate_round(isolated)
    assert len(rows) == 10
    expected = [
        "3.6",
        ".1",
        "12.5",
        "31",
        "2.04",
        "15.82",
        "85411",
        "44.2",
        "186",
        "66",
    ]
    for r, a in zip(rows, expected):
        assert r["answer"] == D(a)
        assert not r["approval_created"] and not r["official_decision"]
        assert (
            r["stake"] is None
            and r["submission"] is None
            and r["confidence_slider"] is None
        )
        assert r["risk_warnings"] and r["stress_cases"]
        assert abs(
            sum(r["candidate_contest_analysis"]["probabilities"].values()) - 1
        ) < D("1e-24")
        assert r["payout_semantics"] == "unknown"
    q01 = rows[0]
    assert min(
        s["expected_displayed_payout_at_reference"] for s in q01["stress_cases"]
    ) == D("1537.5")
    assert before == {str(p): sha256(p) for p in isolated.rglob("*") if p.is_file()}


def test_revised_q08_analytic_probability_and_combined_stress(isolated):
    r = calculate_question(isolated, 1, "Q08")
    assert abs(
        r["candidate_contest_analysis"]["probabilities"]["bullseye"]
        - D(".1389058333333333333333333333333333333333")
    ) < D("1e-30")
    cases = {s["name"]: s for s in r["stress_cases"]}
    assert abs(
        cases["combined_lag2_stale10"]["expected_displayed_payout_at_reference"]
        - D("1739.80171875")
    ) < D("1e-20")


def test_tampered_input_fails_closed(isolated):
    p = isolated / "data/round_01/model_outputs/Q08/desktop_20261007_v1/input.json"
    p.write_text(p.read_text().replace("44.2", "45.2", 1))
    with pytest.raises(ValueError, match="hash mismatch"):
        calculate_question(isolated, 1, "Q08")


def test_changed_question_definition_fails_closed(isolated):
    p = isolated / "data/round_01/questions.yaml"
    p.write_text(p.read_text() + "\n# new definition vintage\n")
    with pytest.raises(ValueError, match="definitions changed"):
        calculate_question(isolated, 1, "Q01")


def test_staleness_future_and_tail_domain(isolated):
    with pytest.raises(ValueError, match="stale"):
        calculate_question(
            isolated, 1, "Q01", as_of="2026-10-08T00:00:00Z", max_age_seconds=60
        )
    with pytest.raises(ValueError, match="future"):
        calculate_question(isolated, 1, "Q01", as_of="2026-10-01T00:00:00Z")
    with pytest.raises(ValueError, match="tail-bucket"):
        calculate_question(isolated, 1, "Q02", answer="2.0")
    with pytest.raises(ValueError, match="precision"):
        calculate_question(isolated, 1, "Q04", answer="31.1")
    with pytest.raises(ValueError, match="Unsafe"):
        calculate_question(isolated, 1, "../Q01")


def test_invalid_distributions_and_boundaries():
    pay = PayoutDefinition(D(1000), D(".1"), D(".2"), D(2500), D(1750), D(0))
    law = {
        "type": "discrete",
        "nodes": [
            {"value": ".1", "weight": ".2"},
            {"value": ".2", "weight": ".3"},
            {"value": ".21", "weight": ".5"},
        ],
    }
    assert score_law(law, D(0), pay)["probabilities"] == dict(
        bullseye=D(".2"), partial_only=D(".3"), miss=D(".5")
    )
    with pytest.raises(ValueError, match="sum to one"):
        score_law(
            {"type": "discrete", "nodes": [{"value": "0", "weight": ".5"}]}, D(0), pay
        )
    with pytest.raises(ValueError):
        score_law(
            {"type": "discrete", "nodes": [{"value": "NaN", "weight": "1"}]}, D(0), pay
        )
    with pytest.raises(ValueError):
        score_law(
            {
                "type": "continuous_mixture",
                "components": [
                    {"kind": "uniform", "lower": "1", "upper": "0", "weight": "1"}
                ],
            },
            D(0),
            pay,
        )


def test_uniform_difference_cdf_support():
    c = [
        dict(
            kind="uniform_difference",
            participation_lower="0",
            participation_upper="2",
            lag_lower="0",
            lag_upper="2",
            weight="1",
        )
    ]
    assert continuous_cdf(c, D(-2)) == 0
    assert continuous_cdf(c, D(0)) == D(".5")
    assert continuous_cdf(c, D(2)) == 1


def test_reproduction_is_external_immutable_and_hash_checked(isolated, tmp_path):
    from marketmind.forecasting.research_reproduction import reproduce_question

    before = {str(p): sha256(p) for p in isolated.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="outside"):
        reproduce_question(isolated, isolated / "runs", "Q01")
    output = tmp_path.parent / (tmp_path.name + "-runs")
    result = reproduce_question(isolated, output, "Q01")
    assert result["status"] == "PASSED" and result["returncode"] == 0
    assert result["started_at"] <= result["completed_at"]
    assert (output / "Q01/reproduction-receipt.json").exists()
    with pytest.raises(FileExistsError):
        reproduce_question(isolated, output, "Q01")
    assert before == {str(p): sha256(p) for p in isolated.rglob("*") if p.is_file()}


def test_manifest_must_pin_input(isolated):
    p = isolated / "data/round_01/model_outputs/Q01/desktop_20261007_v1/manifest.json"
    data = json.loads(p.read_text())
    del data["files"]["input.json"]
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="input missing"):
        calculate_question(isolated, 1, "Q01")
