"""Reconstruct every retained predictive law and check its saved band probabilities."""

import json
from pathlib import Path
from marketmind.forecasting.round_package import calculate_saved_model


def reproduce(root):
    checked = 0
    failures = []
    unavailable = []
    for path in sorted((root / "rounds").glob("*/questions/*/model_inputs.json")):
        record = json.loads(path.read_text())
        if not record["versions"]:
            unavailable.append(f"Round {record['round']} {record['question_id']}")
        for version in record["versions"]:
            try:
                calculate_saved_model(path.parent, version=version)
                checked += 1
            except (ValueError, KeyError, OSError, TypeError) as exc:
                failures.append(
                    f"Round {record['round']} {record['question_id']} {version}: {exc}"
                )
    return checked, failures, unavailable


def reproduce_sensitivities(root):
    from decimal import Decimal
    from marketmind.forecasting.proposal import resolve_law, _probabilities
    from marketmind.models import PayoutDefinition

    count, failures = 0, []
    for path in sorted((root / "rounds").glob("*/questions/*/model_inputs.json")):
        record = json.loads(path.read_text())
        for version, item in record["versions"].items():
            for name, case in item.get("sensitivity_cases", {}).items():
                try:
                    probabilities = _probabilities(
                        resolve_law(case["law"]),
                        Decimal(case["answer"]),
                        PayoutDefinition.from_mapping(case["payoff"]),
                    )
                    void = Decimal(case["probabilities"].get("void", "0"))
                    for key, probability in zip(
                        ("bullseye", "partial_only", "miss"), probabilities
                    ):
                        if abs(
                            Decimal(str(probability)) * (1 - void)
                            - Decimal(case["probabilities"][key])
                        ) > Decimal("1e-9"):
                            raise ValueError("Probability mismatch: " + key)
                    count += 1
                except (ValueError, KeyError, TypeError) as exc:
                    failures.append(
                        f"Round {record['round']} {record['question_id']} {version} {name}: {exc}"
                    )
    return count, failures


if __name__ == "__main__":
    checked, failures, unavailable = reproduce(Path(__file__).resolve().parents[1])
    print(
        f"{checked} retained laws and band scores reproduced; {len(failures)} failures."
    )
    for item in failures:
        print(item)
    for item in unavailable:
        print(f"{item}: no complete model retained; not counted as reproduced.")
    print(
        "This checks saved predictive laws, not a new fit from downloaded source data."
    )
    count, stress_failures = reproduce_sensitivities(
        Path(__file__).resolve().parents[1]
    )
    print(
        f"{count} additional sensitivity laws checked; {len(stress_failures)} failures."
    )
    for error in stress_failures:
        print(error)
    raise SystemExit(bool(failures or stress_failures))
