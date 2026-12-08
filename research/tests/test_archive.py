"""Regression checks for the published archive and its observed entries."""

from pathlib import Path
import importlib.util
import json

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts" / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_archive_results_and_links():
    assert script("validate").validate(ROOT) == []


def test_all_retained_laws_reproduce():
    count, failures, unavailable = script("reproduce").reproduce(ROOT)
    assert count == 89
    assert failures == []
    assert unavailable == ["Round 5 Q09"]


def test_observed_entry_is_separate_from_model_proposal():
    entries = json.loads((ROOT / "results/submitted_forecasts.json").read_text())
    entry = next(e for e in entries if e["round"] == 6 and e["question_id"] == "Q06")
    model = json.loads(
        (
            ROOT
            / "rounds/round_06/questions/q06_japan_visitors_from_china/model_output.json"
        ).read_text()
    )
    assert str(entry["forecast"]) == "339"
    assert model["versions"]["nov11_2026_afternoon"]["answer"] == "399"


def test_registered_sensitivity_laws_reproduce():
    count, failures = script("reproduce").reproduce_sensitivities(ROOT)
    assert count == 83
    assert failures == []


def test_source_recipe_preparation(tmp_path):
    runner = script("run_source_model")
    count = 0
    for metadata in ROOT.glob("rounds/*/questions/*/model_inputs.json"):
        question = metadata.parent
        for version, record in json.loads(metadata.read_text()).get("source_calculations", {}).items():
            destination = tmp_path / str(count)
            recipe = runner.prepare(question, version, destination)
            assert recipe.read_bytes() == (question / record["script"]).read_bytes()
            inputs = question / record.get("input_directory", str(Path(record["script"]).parent))
            for name in record["inputs"]:
                assert (destination / name).read_bytes() == (inputs / name).read_bytes()
            count += 1
    assert count == 53


def test_source_runner_preserves_existing_files(tmp_path):
    import pytest

    runner = script("run_source_model")
    question = ROOT / "rounds/round_03/questions/q01_us_durable_goods_orders"
    with pytest.raises(FileExistsError):
        runner.prepare(question, "oct21_2026_v1", tmp_path)
    with pytest.raises(ValueError, match="outside the research archive"):
        runner.prepare(question, "oct21_2026_v1", question / "outputs")


def test_allocation_records_distinguish_inputs_from_results():
    allocation = script("allocate")
    for path in ROOT.glob("rounds/*/allocation.json"):
        records = json.loads(path.read_text()).get("saved_scenarios", {})
        for key, record in records.items():
            if path.parent.name in {"round_01", "round_02", "round_03"}:
                assert not allocation.is_engine_input(record), key
            if key.endswith("_result.json"):
                assert not allocation.is_engine_input(record), key
