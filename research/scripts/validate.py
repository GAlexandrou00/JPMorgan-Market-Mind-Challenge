"""Check archived definitions, observed results, allocations and local reader links."""

from pathlib import Path
import json
import re
from collections import Counter
from urllib.parse import unquote


def validate(root):
    errors = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    entries = json.loads((root / "results/submitted_forecasts.json").read_text())
    rounds = json.loads((root / "results/round_results.json").read_text())
    overall = json.loads((root / "results/overall_results.json").read_text())
    check(len(entries) == 60, "Expected 60 question records")
    check(
        len({(e["round"], e["question_id"]) for e in entries}) == 60,
        "Duplicate question records",
    )
    for r in rounds:
        n = r["round"]
        folder = root / f"rounds/round_{n:02d}"
        defs = json.loads((folder / "questions.json").read_text())
        check(len(defs["questions"]) == 10, f"Round {n}: definition count")
        for q in defs["questions"]:
            check(
                (folder / q["analysis_path"]).is_file(),
                f"Round {n}: missing analysis {q['question_id']}",
            )
        entered = [
            e for e in entries if e["round"] == n and e["entry_status"] == "entered"
        ]
        check(
            sum(e["stake_coins"] for e in entered) == r["stake_coins"] == 10000,
            f"Round {n}: stake total",
        )
        check(
            sum(e["displayed_net_coins"] for e in entered) == r["net_coins"],
            f"Round {n}: return total",
        )
        check(
            dict(Counter(e["event"] for e in entered)) == r["events"],
            f"Round {n}: event totals",
        )
        for e in entered:
            check(
                e["total_return_coins"] - e["stake_coins"] == e["displayed_net_coins"],
                f"Round {n} {e['question_id']}: accounting",
            )
        alloc = json.loads((folder / "allocation.json").read_text())
        check(
            alloc["submitted_stakes"]
            == {e["question_id"]: e["stake_coins"] for e in entered},
            f"Round {n}: final stakes",
        )
    check(
        sum(r["net_coins"] for r in rounds) == overall["net_coins"] == 42449,
        "Overall net coins",
    )
    check(overall["entered"] == 45 and overall["skipped"] == 15, "Entry totals")
    for p in root.parent.rglob("*.md"):
        if any(x in p.parts for x in ("node_modules", "vendor", ".venv", ".state")):
            continue
        for target in re.findall(r"\]\(([^)]+)\)", p.read_text()):
            if target.startswith(("https:", "http:", "#", "mailto:")):
                continue
            target = unquote(target.split("#")[0])
            check(
                (p.parent / target).exists(),
                f"{p.relative_to(root.parent)}: broken link {target}",
            )
    return errors


if __name__ == "__main__":
    errors = validate(Path(__file__).resolve().parents[1])
    for error in errors:
        print(error)
    print(f"Archive validation: {len(errors)} errors.")
    raise SystemExit(bool(errors))
