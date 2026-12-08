"""Checks command-line workflows and reported errors."""

from datetime import timedelta
import json

from marketmind.cli import main


def test_initial_summary_and_final_validation(repository, capsys):
    common = ["--root", str(repository)]
    assert main(common + ["summary", "--round", "1"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert len(output["questions"]) == 10
    assert output["total_allocated"] == "0"
    assert output["remaining_coins"] == "10000"
    assert main(common + ["validate", "--round", "1", "--final"]) == 1
    assert json.loads(capsys.readouterr().out)["validation_errors"]


def test_full_cli_workflow(repository, time_one, capsys):
    common = ["--root", str(repository)]
    decision = [
        "revise",
        "--round",
        "1",
        "--question",
        "Q01",
        "--forecast",
        "3.1",
        "--stake",
        "1000",
        "--confidence",
        "66",
        "--p-bullseye",
        ".42",
        "--p-partial-only",
        ".31",
        "--p-miss",
        ".27",
        "--reason",
        "Synthetic initial decision",
        "--status",
        "submitted",
        "--timestamp",
        time_one.isoformat(),
    ]
    assert main(common + decision) == 0
    capsys.readouterr()
    assert main(common + ["summary", "--round", "1"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["expected_displayed_payout"] == "1592.50"
    assert report["expected_profit"] is None
    assert (
        main(
            common
            + [
                "lock",
                "--round",
                "1",
                "--at",
                (time_one + timedelta(days=1)).isoformat(),
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        main(
            common
            + [
                "resolve",
                "--round",
                "1",
                "--question",
                "Q01",
                "--actual",
                "3.2",
                "--resolved-at",
                (time_one + timedelta(days=2)).isoformat(),
                "--source",
                "Synthetic official release",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        main(
            common
            + [
                "payout",
                "--round",
                "1",
                "--question",
                "Q01",
                "--payout",
                "2500",
                "--source",
                "Synthetic observed payout",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert main(common + ["review"]) == 0
    review = json.loads(capsys.readouterr().out)
    assert review["overall"]["count"] == 1
    assert review["overall"]["bullseye_rate"] == "1"
    assert review["observations"][0]["observed_profit"] is None


def test_cli_flags_invalid_probabilities_without_writing(repository, capsys):
    assert (
        main(
            [
                "--root",
                str(repository),
                "revise",
                "--round",
                "1",
                "--question",
                "Q01",
                "--forecast",
                "3.1",
                "--stake",
                "1000",
                "--confidence",
                "66",
                "--p-bullseye",
                ".5",
                "--p-partial-only",
                ".5",
                "--p-miss",
                ".5",
                "--reason",
                "Synthetic",
                "--status",
                "draft",
            ]
        )
        == 1
    )
    assert "sum to 1" in capsys.readouterr().err
    assert (repository / "data/round_01/revisions.jsonl").read_text() == ""
