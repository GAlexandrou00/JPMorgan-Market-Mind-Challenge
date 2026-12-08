"""Run reviewed frozen source calculations externally and verify generated PMFs."""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys
from marketmind.forecasting.round_package import calculate_question, PACKAGE, sha256
from marketmind.storage import read_json, json_text


def _predictive_laws(model):
    if not isinstance(model, dict) or not isinstance(model.get("outcomes"), list):
        raise ValueError("Source model must produce complete outcome PMFs")
    laws = {"central": model["outcomes"]}
    for variant in model.get("variants", []):
        key = "variant:" + variant["name"]
        if key in laws:
            raise ValueError("Duplicate stress law")
        laws[key] = variant["outcomes"]
    result = {}
    with localcontext() as ctx:
        ctx.prec = 1000
        for name, points in laws.items():
            weights = {}
            for point in points:
                value = Decimal(str(point["value"]))
                weight = Decimal(str(point["probability"]))
                if not value.is_finite() or not weight.is_finite() or weight < 0:
                    raise ValueError("Malformed source PMF")
                if weight:
                    weights[value] = weights.get(value, Decimal(0)) + weight
            if not weights or abs(sum(weights.values()) - 1) > Decimal("1e-8"):
                raise ValueError("Source PMF mass does not sum to one")
            result[name] = weights
    return result


def verify_source_output(expected, actual):
    """Check every generated central/stress law, tails and candidate grid."""
    if expected["question_id"] != actual.get("question_id"):
        raise ValueError("Generated question identity mismatch")
    left, right = _predictive_laws(expected), _predictive_laws(actual)
    if set(left) != set(right):
        raise ValueError("Generated stress law set differs")
    if [Decimal(str(v)) for v in expected["candidate_answers"]] != [
        Decimal(str(v)) for v in actual.get("candidate_answers", [])
    ]:
        raise ValueError("Generated candidate grid differs")
    if expected.get("assumptions") != actual.get("assumptions"):
        raise ValueError("Generated forecasting assumptions differ")
    comparisons = []
    with localcontext() as ctx:
        ctx.prec = 1000
        for name in left:
            if set(left[name]) != set(right[name]):
                raise ValueError("Generated PMF support differs: " + name)
            diffs = [abs(left[name][v] - right[name][v]) for v in left[name]]
            maximum = max(diffs)
            l1 = sum(diffs)
            if maximum > Decimal("1e-12") or l1 > Decimal("1e-9"):
                raise ValueError("Generated PMF does not reproduce: " + name)
            comparisons.append(
                {
                    "name": name,
                    "positive_atoms": len(diffs),
                    "maximum_atom_difference": str(maximum),
                    "l1_difference": str(l1),
                }
            )
    return {
        "status": "PASSED",
        "laws_compared": len(comparisons),
        "candidate_count": len(expected["candidate_answers"]),
        "assumptions_match": True,
        "comparisons": comparisons,
        "calibration_claim": False,
    }


def reproduce_question(
    root, output, qid, *, package=PACKAGE, timeout=180, round_number=1
):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output == root or root in output.parents or output in root.parents:
        raise ValueError("Reproduction output must be outside the repository")
    # Existing calculation workflow checks identities, targets and every frozen hash.
    calculated = calculate_question(root, round_number, qid, package=package)
    source = (
        root / "data" / f"round_{round_number:02d}" / "model_outputs" / qid / package
    )
    manifest = read_json((source / "manifest.json").read_text())
    inputs = manifest.get("reproduction_inputs")
    if inputs is None and manifest.get("portable_source") == "research-calculate.py":
        inputs = ["research-calculate.py"] + manifest["runtime_input_files"]
    if not isinstance(inputs, list) or "research-calculate.py" not in inputs:
        raise ValueError("Source reproduction recipe missing")
    for name in inputs:
        if Path(name).name != name or name not in manifest["files"]:
            raise ValueError("Untrusted recipe file path")
    target = output / qid
    target.mkdir(parents=True, exist_ok=False)
    for name in inputs:
        shutil.copyfile(source / name, target / name)
    started = datetime.now(timezone.utc).isoformat()
    env = dict(os.environ, PYTHONPATH=str(root / "src"), PYTHONDONTWRITEBYTECODE="1")
    result = {
        "question_id": qid,
        "round": round_number,
        "actor": "DESKTOP_IMPLEMENTATION_AGENT",
        "started_at": started,
        "recipe_sha256": sha256(target / "research-calculate.py"),
        "source_manifest_sha256": sha256(source / "manifest.json"),
        "official_records_changed": False,
        "data_cutoff": calculated["data_cutoff"],
        "scoring_result": calculated["candidate_contest_analysis"],
    }
    try:
        with (
            (target / "stdout.txt").open("w") as stdout,
            (target / "stderr.txt").open("w") as stderr,
        ):
            run = subprocess.run(
                [sys.executable, str(target / "research-calculate.py")],
                cwd=target,
                env=env,
                stdout=stdout,
                stderr=stderr,
                timeout=timeout,
                check=False,
            )
        result.update(
            status="PASSED" if run.returncode == 0 else "FAILED",
            returncode=run.returncode,
        )
        if run.returncode == 0 and "expected-model.json.gz" in manifest["files"]:
            with gzip.open(source / "expected-model.json.gz", "rt") as f:
                expected = read_json(f.read())
            actual = read_json((target / "model-output.json").read_text())
            comparison = verify_source_output(expected, actual)
            (target / "source-pmf-comparison.json").write_text(
                json_text(comparison, pretty=True) + "\n"
            )
            result["source_pmf_verification"] = comparison
            # Recheck frozen artifacts after execution. Outputs do not replace inputs.
            calculate_question(root, round_number, qid, package=package)
    except subprocess.TimeoutExpired:
        result.update(status="INTERRUPTED_TIMEOUT", retryable=True)
    except (ValueError, OSError, KeyError, TypeError) as error:
        result.update(status="FAILED_VERIFICATION", error=str(error))
    result["completed_at"] = datetime.now(timezone.utc).isoformat()
    result["artifacts"] = {p.name: sha256(p) for p in target.iterdir() if p.is_file()}
    (target / "reproduction-receipt.json").write_text(
        json_text(result, pretty=True) + "\n"
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--package", default=PACKAGE)
    args = parser.parse_args()
    result = reproduce_question(
        args.root,
        args.output,
        args.question,
        round_number=args.round,
        package=args.package,
    )
    print(json_text(result, pretty=True))
    return 0 if result["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
