"""Initialize live records in a separate working copy of the research archive."""

from pathlib import Path
from dataclasses import asdict
import argparse
import csv
import json
import yaml
from marketmind.models import Forecast
from marketmind.storage import FORECAST_FIELDS, RESULT_FIELDS
from marketmind.monitoring.state import default_state


def initialize_workspace(root):
    root = Path(root)
    data_root = root / "data"
    if data_root.exists():
        raise ValueError(
            "Live records already exist; initialization will not overwrite them"
        )
    folders = sorted((root / "rounds").glob("round_*"))
    if not folders:
        raise ValueError("No round definitions found")
    for name in ("competition", "allocation"):
        (root / f"config/{name}.yaml").write_text(
            yaml.safe_dump(
                json.loads((root / f"config/{name}.json").read_text()), sort_keys=False
            )
        )
    for source in folders:
        definition = json.loads((source / "questions.json").read_text())
        target = data_root / source.name
        target.mkdir(parents=True)
        (target / "questions.yaml").write_text(
            yaml.safe_dump(definition, sort_keys=False)
        )
        with (target / "forecasts.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FORECAST_FIELDS)
            writer.writeheader()
            for q in definition["questions"]:
                writer.writerow(
                    {
                        k: "" if v is None else str(v)
                        for k, v in asdict(Forecast(q["question_id"])).items()
                    }
                )
        with (target / "results.csv").open("w", newline="") as stream:
            csv.DictWriter(stream, fieldnames=RESULT_FIELDS).writeheader()
        (target / "revisions.jsonl").write_text("")
        notes = target / "research"
        notes.mkdir()
        for q in definition["questions"]:
            (notes / (q["question_id"] + ".qmd")).write_text(
                (source / q["analysis_path"]).read_text()
            )
        monitor = target / "monitoring"
        monitor.mkdir()
        watch = {
            "schema_version": 1,
            "round": definition["round"]["number"],
            "scan_policy": {
                "regular": {"frequency": "daily", "lookback_hours": 48},
                "deep": {"approximately_every_days": 3, "lookback_days": 7},
                "final_reconciliation": {
                    "enabled": True,
                    "window": "entire_active_forecasting_research_period",
                },
            },
            "questions": {
                q["question_id"]: {
                    "status": "needs_research",
                    "structured_sources": [],
                    "unstructured_sources": [],
                    "search_topics": [],
                    "variables": [],
                    "materiality_rules": [],
                }
                for q in definition["questions"]
            },
        }
        (monitor / "watchlist.yaml").write_text(yaml.safe_dump(watch, sort_keys=False))
        (monitor / "catalysts.yaml").write_text(
            yaml.safe_dump(
                {
                    "schema_version": 1,
                    "round": definition["round"]["number"],
                    "events": [],
                }
            )
        )
        (monitor / "state.json").write_text(
            json.dumps(default_state(), indent=2) + "\n"
        )
        for name in ["events.jsonl", "runs.jsonl"]:
            (monitor / name).write_text("")
        (monitor / "digest.md").write_text(
            "# Monitoring\n\nNo scans have been run in this workspace.\n"
        )
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(initialize_workspace(parser.parse_args().root))
