import json
from marketmind.cli import main
from marketmind.site_observations import latest_site_observation
import pytest


@pytest.fixture
def observation_folder(repository):
    # The repository fixture includes real dated observations. Isolate this
    # synthetic history so new live captures cannot outrank its sample dates.
    folder = repository / "data/round_01/observations"
    folder.mkdir(exist_ok=True)
    for path in folder.glob("results_review_*.json"):
        path.unlink()
    return folder


def test_review_surfaces_latest_observation_without_creating_formal_results(
    repository, capsys, observation_folder
):
    folder = observation_folder

    def save(date, net):
        (folder / f"results_review_{date}.json").write_text(
            json.dumps(
                dict(
                    schema_version=1,
                    round=1,
                    observed_date=date,
                    source="Synthetic live result",
                    source_is_competition_settlement=True,
                    site_mutated=False,
                    overview=dict(revealed=1, net_gain=net),
                    questions=[
                        dict(
                            question_id="Q01",
                            event="pending",
                            external_resolution_evidence=dict(
                                actual_rounded="945", competition_revealed=False
                            ),
                        )
                    ],
                )
            )
        )

    save("20261021", 10)
    save("20261022", 20)
    assert main(["--root", str(repository), "review", "--round", "1"]) == 0
    v = json.loads(capsys.readouterr().out)
    assert v["rounds"]["1"]["site_observation"]["overview"]["net_gain"] == 20
    assert v["rounds"]["1"]["resolved_questions_recorded"] == 0
    assert not v["rounds"]["1"]["site_observation"]["formal_record_imported"]
    assert (
        v["rounds"]["1"]["site_observation"]["external_actuals_pending_settlement"][0][
            "actual_rounded"
        ]
        == "945"
    )


def test_invalid_latest_observation_not_silently_ignored(
    repository, observation_folder
):
    folder = observation_folder
    (folder / "results_review_20261022.json").write_text(
        '{"schema_version":1,"round":2}'
    )
    with pytest.raises(ValueError):
        latest_site_observation(repository, 1)


def test_allocation_cli_is_output_only(repository, capsys):
    from test_return_first import data

    p = repository / "proposal-input.json"
    p.write_text(json.dumps(data()))
    before = {
        str(x.relative_to(repository)): x.read_bytes()
        for x in (repository / "data").rglob("*")
        if x.is_file()
    }
    assert main(["--root", str(repository), "allocate-proposal", str(p)]) == 0
    v = json.loads(capsys.readouterr().out)
    assert v["stakes"] == {"Q01": "950", "Q02": "50"} and len(v["input_sha256"]) == 64
    after = {
        str(x.relative_to(repository)): x.read_bytes()
        for x in (repository / "data").rglob("*")
        if x.is_file()
    }
    assert before == after
