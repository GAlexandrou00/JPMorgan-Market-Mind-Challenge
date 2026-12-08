"""Recalculate versioned research distributions without writing competition decisions."""

from datetime import datetime, timezone
from decimal import Decimal, localcontext
import argparse
import hashlib
import json
from pathlib import Path
import re

from marketmind.models import decimal, timestamp
from marketmind.scoring import distribution_band_probabilities
from marketmind.forecasting.distributions import DiscreteDistribution
from marketmind.storage import load_config, load_questions, read_json, json_text

D = Decimal
VERSION = "frozen-research-calculations-v1"
PACKAGE = "desktop_20261007_v1"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_law(law):
    if not isinstance(law, dict) or law.get("type") not in {
        "discrete",
        "continuous_mixture",
    }:
        raise ValueError("Unsupported probability law")
    nodes = law.get("nodes") if law["type"] == "discrete" else law.get("components")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Missing probability support")
    weights = [decimal(n["weight"]) for n in nodes]
    if any(w < 0 for w in weights) or abs(sum(weights) - 1) > D("1e-12"):
        raise ValueError("Probability weights must sum to one")
    if law["type"] == "discrete":
        for n in nodes:
            decimal(n["value"])
    else:
        for n in nodes:
            if n["kind"] == "uniform":
                if decimal(n["lower"]) >= decimal(n["upper"]):
                    raise ValueError("Invalid uniform interval")
            elif n["kind"] == "uniform_difference":
                for lo, hi in [
                    ("participation_lower", "participation_upper"),
                    ("lag_lower", "lag_upper"),
                ]:
                    if decimal(n[lo]) >= decimal(n[hi]):
                        raise ValueError("Invalid difference component interval")
            else:
                raise ValueError("Unknown continuous component")
    return nodes


def continuous_cdf(components, value):
    """Exact integration of mixtures of independent uniform F minus uniform lag."""
    z = decimal(value)
    total = D(0)
    for n in components:
        if n["kind"] == "uniform":
            lo, hi = decimal(n["lower"]), decimal(n["upper"])
            f = max(D(0), min(D(1), (z - lo) / (hi - lo)))
        else:
            a, b, c, d = [
                decimal(n[k])
                for k in (
                    "participation_lower",
                    "participation_upper",
                    "lag_lower",
                    "lag_upper",
                )
            ]
            positive = lambda x: max(D(0), x) ** 2
            f = (
                positive(z - a + d)
                - positive(z - b + d)
                - positive(z - a + c)
                + positive(z - b + c)
            ) / (2 * (b - a) * (d - c))
        if not D("-1e-24") <= f <= D("1.000000000000000000000001"):
            raise ValueError("Invalid CDF")
        total += decimal(n["weight"]) * f
    return total


def score_law(law, answer, payout):
    nodes = validate_law(law)
    a = decimal(answer)
    with localcontext() as ctx:
        ctx.prec = max(
            40,
            max(
                (max(0, -decimal(n["weight"]).as_tuple().exponent) for n in nodes),
                default=0,
            )
            + len(str(len(nodes)))
            + 10,
        )
        if ctx.prec > 10000:
            raise ValueError("Excessive probability serialization precision")
        if law["type"] == "discrete":
            # Only decimal serialization residuals <=1e-12 may be normalized.
            weights = [decimal(n["weight"]) for n in nodes]
            # Repair only the serialization residual at the largest atom.
            # Dividing every weight can introduce recurring decimals and lose tiny tails.
            pivot = max(range(len(weights)), key=weights.__getitem__)
            weights[pivot] += D(1) - sum(weights, D(0))
            dist = DiscreteDistribution(
                tuple(decimal(n["value"]) for n in nodes), tuple(weights)
            )
            probabilities = distribution_band_probabilities(dist, a, payout)
        else:
            from ..scoring import bands_for_payout, band_intervals

            def mass(band):
                return sum(
                    (
                        (D(1) if hi is None else continuous_cdf(nodes, hi))
                        - (D(0) if lo is None else continuous_cdf(nodes, lo))
                        for lo, hi, _, _ in band_intervals(a, band)
                    ),
                    D(0),
                )

            bull_band, partial_band = bands_for_payout(payout)
            bull, hit = mass(bull_band), mass(partial_band)
            probabilities = (bull, hit - bull, 1 - hit)
        if any(p < 0 or p > 1 for p in probabilities) or abs(
            sum(probabilities) - 1
        ) > D("1e-24"):
            raise ValueError("Invalid scored probabilities")
        rewards = (
            payout.bullseye_payout_at_reference_stake,
            payout.partial_payout_at_reference_stake,
            payout.miss_payout_at_reference_stake,
        )
        mean = sum(p * r for p, r in zip(probabilities, rewards))
        variance = sum(p * (r - mean) ** 2 for p, r in zip(probabilities, rewards))
        return dict(
            probabilities=dict(
                zip(("bullseye", "partial_only", "miss"), probabilities)
            ),
            expected_displayed_payout_at_reference=mean,
            displayed_payout_sd_at_reference=variance.sqrt(),
        )


def calculate_question(
    root, number, qid, *, package=PACKAGE, answer=None, as_of=None, max_age_seconds=None
):
    root = Path(root)
    clean_folder = root / "rounds" / f"round_{number:02d}" / "questions"
    if clean_folder.exists():
        matches = list(clean_folder.glob(qid.lower() + "_*/model_inputs.json"))
        if len(matches) != 1:
            raise ValueError("Expected one question model")
        return calculate_saved_model(
            matches[0].parent,
            version=package,
            answer=answer,
            as_of=as_of,
            max_age_seconds=max_age_seconds,
        )
    if not re.fullmatch(r"Q\d{2}", qid) or not re.fullmatch(r"[a-zA-Z0-9_-]+", package):
        raise ValueError("Unsafe package/question identifier")
    _, questions = load_questions(
        root / "data" / f"round_{number:02d}", load_config(root)
    )
    question = questions[qid]
    folder = root / "data" / f"round_{number:02d}" / "model_outputs" / qid / package
    m = read_json((folder / "manifest.json").read_text())
    if m["question_id"] != qid or m["schema_version"] != 1:
        raise ValueError("Wrong package identity/schema")
    if "input.json" not in m["files"]:
        raise ValueError("Frozen input missing from manifest")
    for name, h in m["files"].items():
        if (
            Path(name).name != name
            or (folder / name).is_symlink()
            or sha256(folder / name) != h
        ):
            raise ValueError("Frozen package hash mismatch")
    if (
        sha256(root / "data" / f"round_{number:02d}" / "questions.yaml")
        != m["question_definitions_sha256"]
    ):
        raise ValueError("Question definitions changed after freezing")
    p = read_json((folder / "input.json").read_text())
    if (
        p["question_id"] != qid
        or p["unit"] != question.unit
        or p["forecast_decimal_places"] != question.forecast_decimal_places
    ):
        raise ValueError("Target/precision/unit mismatch")
    cutoff = timestamp(p["data_cutoff"])
    when = timestamp(as_of) if as_of else datetime.now(timezone.utc)
    if cutoff > when:
        raise ValueError("Data cutoff is in the future")
    age = (when - cutoff).total_seconds()
    if max_age_seconds is not None:
        if decimal(max_age_seconds) < 0 or D(str(age)) > decimal(max_age_seconds):
            raise ValueError("Frozen inputs are stale for requested age policy")
    a = decimal(p["answer"] if answer is None else answer)
    if a != a.quantize(D(1).scaleb(-question.forecast_decimal_places)):
        raise ValueError("Forecast precision mismatch")
    if p.get("tail_bucket_answer_domain"):
        lo, hi = map(decimal, p["tail_bucket_answer_domain"])
        if not lo <= a <= hi:
            raise ValueError("Candidate outside exact tail-bucket scoring domain")
    base = score_law(p["law"], a, question.payout)
    if answer is None:
        expected = p["expected_probabilities"]
        if any(
            abs(base["probabilities"][k] - decimal(expected[k])) > D("1e-9")
            for k in expected
        ):
            raise ValueError("Research probabilities do not reproduce")
    stresses = []
    for s in p["stress_cases"]:
        if "law" in s:
            calculated = score_law(s["law"], a, question.payout)
        else:
            if a != decimal(s["scored_answer"]):
                raise ValueError(
                    "Stored stress scores do not support a different answer"
                )
            probabilities = [
                decimal(s["probabilities"][k])
                for k in ("bullseye", "partial_only", "miss")
            ]
            if any(v < 0 or v > 1 for v in probabilities) or abs(
                sum(probabilities) - 1
            ) > D("1e-9"):
                raise ValueError("Malformed stored sensitivity partition")
            rewards = (
                question.payout.bullseye_payout_at_reference_stake,
                question.payout.partial_payout_at_reference_stake,
                question.payout.miss_payout_at_reference_stake,
            )
            calculated = dict(
                probabilities=dict(
                    zip(("bullseye", "partial_only", "miss"), probabilities)
                ),
                expected_displayed_payout_at_reference=sum(
                    v * r for v, r in zip(probabilities, rewards)
                ),
            )
        stresses.append(dict(name=s["name"], method=s["method"], **calculated))
    return dict(
        schema_version=1,
        question_id=qid,
        round=number,
        actor="DESKTOP_IMPLEMENTATION_AGENT",
        generated_at=when.isoformat(),
        data_cutoff=cutoff.isoformat(),
        data_cutoff_basis=p.get("data_cutoff_basis", "Research source cutoff"),
        input_age_seconds=str(age),
        freshness_status="FROZEN_RESEARCH_NOT_A_LIVE_UPDATE",
        model_name=VERSION,
        model_version=sha256(__file__),
        method=p["method"],
        answer=a,
        unit=p["unit"],
        package_hash=sha256(folder / "manifest.json"),
        input_sha256=sha256(folder / "input.json"),
        posterior_distribution=p["law"],
        candidate_contest_analysis=base,
        stress_cases=stresses,
        risk_warnings=p["risk_warnings"],
        source_proposal_sha256=p["source_proposal_sha256"],
        empirical_calibration=False,
        approval_created=False,
        official_decision=False,
        stake=None,
        confidence_slider=None,
        submission=None,
        payout_semantics=question.payout.payout_semantics,
        payout_scaling_confirmed=question.payout.scaling_confirmed,
        limitations=p["limitations"],
    )


def calculate_round(root, number=1, **kwargs):
    _, questions = load_questions(
        __import__("marketmind.storage", fromlist=["round_path"]).round_path(
            Path(root), number
        ),
        load_config(Path(root)),
    )
    return [calculate_question(root, number, q, **kwargs) for q in sorted(questions)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--package", default=PACKAGE)
    parser.add_argument("--max-age-seconds", type=int)
    args = parser.parse_args()
    # Calculation entry point is read-only; stdout can be captured as real run evidence.
    print(
        json_text(
            calculate_round(
                args.root,
                args.round,
                package=args.package,
                max_age_seconds=args.max_age_seconds,
            ),
            pretty=True,
        )
    )


def calculate_saved_model(
    folder, *, version=None, answer=None, as_of=None, max_age_seconds=None
):
    """Reconstruct and score a retained law; never mutate a submission or source file."""
    from ..models import PayoutDefinition
    from .proposal import resolve_law, _probabilities

    folder = Path(folder)
    record = read_json((folder / "model_inputs.json").read_text())
    versions = record["versions"]
    if not versions:
        raise ValueError("No complete predictive model for this question")
    if version is None:
        version = next(reversed(versions))
    if version not in versions:
        raise ValueError(f"Model version not retained: {version}")
    item = versions[version]
    root = folder.parents[3]
    _, questions = load_questions(folder.parents[1], load_config(root))
    question = questions[record["question_id"]]
    expected = read_json((folder / "model_output.json").read_text())["versions"][
        version
    ]
    if item["format"] == "frozen_law":
        p = item["input"]
        law = p["law"]
        cutoff = p["data_cutoff"]
        chosen = decimal(p["answer"] if answer is None else answer)
        payout = question.payout
        domain = p.get("tail_bucket_answer_domain")
        if domain and not decimal(domain[0]) <= chosen <= decimal(domain[1]):
            raise ValueError("Candidate outside exact tail-bucket scoring domain")
        base = score_law(law, chosen, payout)
        stresses = []
        for case in p["stress_cases"]:
            if "law" in case:
                score = score_law(case["law"], chosen, payout)
            else:
                if chosen != decimal(case["scored_answer"]):
                    raise ValueError(
                        "Stored stress scores do not support a different answer"
                    )
                ps = {k: decimal(v) for k, v in case["probabilities"].items()}
                rewards = (
                    payout.bullseye_payout_at_reference_stake,
                    payout.partial_payout_at_reference_stake,
                    payout.miss_payout_at_reference_stake,
                )
                score = {
                    "probabilities": ps,
                    "expected_displayed_payout_at_reference": sum(
                        ps[k] * reward
                        for k, reward in zip(
                            ("bullseye", "partial_only", "miss"), rewards
                        )
                    ),
                }
            stresses.append({"name": case["name"], "method": case["method"], **score})
        method = p["method"]
        limitations = p["limitations"]
        risk_warnings = p["risk_warnings"]
    else:
        law = item["law"]
        cutoff = item.get("data_cutoff")
        chosen = decimal(item["answer"] if answer is None else answer)
        payout = PayoutDefinition.from_mapping(item["payoff"])
        if chosen not in [decimal(x) for x in item["answers"]]:
            raise ValueError("Answer outside the retained candidate grid")
        probabilities = tuple(
            decimal(str(x)) for x in _probabilities(resolve_law(law), chosen, payout)
        )
        void = decimal(item.get("publication", {}).get("void_probability") or "0")
        ps = {
            k: p * (1 - void)
            for k, p in zip(("bullseye", "partial_only", "miss"), probabilities)
        }
        ps["void"] = void
        rewards = (
            payout.bullseye_payout_at_reference_stake,
            payout.partial_payout_at_reference_stake,
            payout.miss_payout_at_reference_stake,
        )
        base = {
            "probabilities": ps,
            "expected_displayed_payout_at_reference": sum(
                ps[k] * reward
                for k, reward in zip(("bullseye", "partial_only", "miss"), rewards)
            ),
        }
        stresses = []
        method = record["method"]
        limitations = item.get("limitations", [])
        risk_warnings = limitations
    if chosen != chosen.quantize(D(1).scaleb(-question.forecast_decimal_places)):
        raise ValueError("Forecast precision mismatch")
    if cutoff:
        instant = timestamp(as_of) if as_of else datetime.now(timezone.utc)
        age = (instant - timestamp(cutoff)).total_seconds()
        if age < 0:
            raise ValueError("Data cutoff is in the future")
        if max_age_seconds is not None and (
            decimal(max_age_seconds) < 0 or D(str(age)) > decimal(max_age_seconds)
        ):
            raise ValueError("Frozen inputs are stale for requested age policy")
    if answer is None:
        for key, value in expected["probabilities"].items():
            if abs(base["probabilities"].get(key, D(0)) - decimal(value)) > D("1e-9"):
                raise ValueError(
                    f"Retained probabilities do not reproduce: {record['question_id']} {version} {key}"
                )
    return {
        "round": record["round"],
        "question_id": record["question_id"],
        "model_version": version,
        "method": method,
        "data_cutoff": cutoff,
        "answer": chosen,
        "unit": question.unit,
        "posterior_distribution": law,
        "candidate_contest_analysis": base,
        "stress_cases": stresses,
        "limitations": limitations,
        "risk_warnings": risk_warnings,
        "payout_semantics": payout.payout_semantics,
        "payout_scaling_confirmed": payout.scaling_confirmed,
        "approval_created": False,
        "official_decision": False,
        "stake": None,
        "confidence_slider": None,
        "submission": None,
    }


if __name__ == "__main__":
    main()
