"""Rebuild round totals and the chart from recorded competition entries."""

from collections import Counter
from decimal import Decimal
from pathlib import Path
import json


def build(root):
    folder = root / "results"
    entries = json.loads((folder / "submitted_forecasts.json").read_text())
    previous = json.loads((folder / "round_results.json").read_text())
    overall = json.loads((folder / "overall_results.json").read_text())
    rounds = []
    for old in previous:
        records = [e for e in entries if e["round"] == old["round"]]
        entered = [e for e in records if e["entry_status"] == "entered"]
        stake = sum(e["stake_coins"] for e in entered)
        net = sum(e["displayed_net_coins"] for e in entered)
        rounds.append(
            dict(
                round=old["round"],
                entered=len(entered),
                skipped=len(records) - len(entered),
                stake_coins=stake,
                net_coins=net,
                final_balance_coins=10000 + net,
                round_rank=old["round_rank"],
                events=dict(Counter(e["event"] for e in entered)),
            )
        )
    entered = [e for e in entries if e["entry_status"] == "entered"]
    stake = sum(r["stake_coins"] for r in rounds)
    net = sum(r["net_coins"] for r in rounds)
    overall.update(
        questions=len(entries),
        entered=len(entered),
        skipped=len(entries) - len(entered),
        staked_coins=stake,
        net_coins=net,
        sum_of_independent_round_end_balances=sum(
            r["final_balance_coins"] for r in rounds
        ),
        aggregate_return_percent=str(Decimal(net) * 100 / Decimal(stake)),
        compounded=False,
        events=dict(Counter(e["event"] for e in entered)),
    )
    for name, value in [
        ("round_results.json", rounds),
        ("overall_results.json", overall),
    ]:
        (folder / name).write_text(json.dumps(value, indent=2) + "\n")
    bars = []
    for i, r in enumerate(rounds):
        width = r["net_coins"] / max(x["net_coins"] for x in rounds) * 480
        y = 65 + i * 48
        bars.append(
            f'<text x="20" y="{y + 20}">Round {r["round"]}</text><rect x="110" y="{y}" width="{width:.2f}" height="28" rx="3" fill="#246b75"/><text x="{120 + width:.2f}" y="{y + 20}">+{r["net_coins"]:,}</text>'
        )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 710 375" role="img" aria-label="Net competition coins by round"><rect width="710" height="375" fill="white"/><g font-family="system-ui, sans-serif" font-size="15" fill="#172e36"><text x="20" y="32" font-size="21">Net coins by round</text>'
        + "".join(bars)
        + "</g></svg>\n"
    )
    (folder / "round_returns.svg").write_text(svg)
    return rounds


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
    print("Rebuilt round totals, aggregate results and chart from observed entries.")
