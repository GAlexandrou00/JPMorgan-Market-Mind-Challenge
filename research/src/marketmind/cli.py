"""Defines local commands for validation, summaries, decisions, lock capture, outcomes and review."""

import argparse
from dataclasses import asdict
from pathlib import Path
import sys

import yaml

from .allocation import allocation_summary, compare_allocations
from .calibration import performance_report, revision_review, round_observations
from .models import Forecast, Result, decimal, timestamp
from .storage import (
    capture_lock,
    checked_results,
    json_text,
    load_config,
    load_state,
    read_json,
    read_lock,
    rebuild_snapshot,
    record_observed_payout,
    record_result,
    record_revision,
)
from .validation import round_errors


def _round_argument(parser):
    parser.add_argument("--round", type=int, required=True)


def build_parser():
    parser = argparse.ArgumentParser(description="Private MarketMind record keeping")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser(
        "validate", help="Validate official data, history, snapshot and results"
    )
    _round_argument(validate)
    validate.add_argument(
        "--final",
        action="store_true",
        help="Require a fully allocated 10,000-coin budget",
    )
    summary = commands.add_parser(
        "summary", help="Show current allocation and unavailable EV reasons"
    )
    _round_argument(summary)
    revise = commands.add_parser(
        "revise", help="Append a full decision and update its snapshot"
    )
    _round_argument(revise)
    revise.add_argument("--question", required=True)
    revise.add_argument("--forecast", type=decimal, required=True)
    revise.add_argument("--stake", type=decimal, required=True)
    revise.add_argument("--confidence", type=decimal, required=True)
    for flag in ("p-bullseye", "p-partial-only", "p-miss"):
        revise.add_argument(f"--{flag}", type=decimal)
    revise.add_argument("--reason", required=True)
    revise.add_argument("--source-notes", default="")
    revise.add_argument("--status", choices=("draft", "submitted"), required=True)
    revise.add_argument("--submitted-at", type=timestamp)
    revise.add_argument("--timestamp", type=timestamp)
    rebuild = commands.add_parser(
        "rebuild", help="Rebuild current snapshot from intact history"
    )
    _round_argument(rebuild)
    rebuild.add_argument(
        "--include-results",
        action="store_true",
        help="Recalculate derived result fields after confirming mechanics",
    )
    lock = commands.add_parser(
        "lock", help="Capture actual submitted entries at a user-confirmed past lock"
    )
    _round_argument(lock)
    lock.add_argument("--at", type=timestamp, required=True)
    resolve = commands.add_parser(
        "resolve", help="Record an official actual value and optional observed payout"
    )
    _round_argument(resolve)
    resolve.add_argument("--question", required=True)
    resolve.add_argument("--actual", type=decimal, required=True)
    resolve.add_argument("--resolved-at", type=timestamp, required=True)
    resolve.add_argument("--source", required=True)
    resolve.add_argument("--payout", type=decimal)
    resolve.add_argument("--notes", default="")
    payout = commands.add_parser(
        "payout", help="Fill an unknown observed payout for an already recorded outcome"
    )
    _round_argument(payout)
    payout.add_argument("--question", required=True)
    payout.add_argument("--payout", type=decimal, required=True)
    payout.add_argument("--source", required=True)
    compare = commands.add_parser(
        "compare", help="Compare named user allocations from a JSON file"
    )
    _round_argument(compare)
    compare.add_argument("file", type=Path)
    allocate = commands.add_parser(
        "allocate-proposal",
        help="Deterministic return-first allocation; analytical stdout only",
    )
    allocate.add_argument("file", type=Path)
    review = commands.add_parser(
        "review", help="Review resolved submissions, one round or all available rounds"
    )
    review.add_argument("--round", type=int)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "allocate-proposal":
            from .return_first import propose_allocation
            import hashlib

            source = args.file.read_bytes()
            output = propose_allocation(read_json(source.decode("utf-8")))
            output["input_sha256"] = hashlib.sha256(source).hexdigest()
            output["engine_sha256"] = hashlib.sha256(
                (Path(__file__).parent / "return_first.py").read_bytes()
            ).hexdigest()
        elif args.command == "revise":
            forecast = Forecast(
                args.question,
                args.forecast,
                args.stake,
                args.confidence,
                args.p_bullseye,
                args.p_partial_only,
                args.p_miss,
                submitted_at=args.submitted_at,
                status=args.status,
            )
            result = record_revision(
                root,
                args.round,
                forecast,
                args.reason,
                source_notes=args.source_notes,
                at=args.timestamp,
            )
            output = {"recorded_revision": asdict(result)}
        elif args.command == "rebuild":
            rebuild_snapshot(root, args.round, include_results=args.include_results)
            output = {"snapshot_rebuilt": True}
        elif args.command == "lock":
            capture_lock(root, args.round, args.at)
            output = {
                "captured_at_lock": args.at,
                "note": "Verify captured entries against the competition interface",
            }
        elif args.command == "resolve":
            result = Result(
                args.question,
                args.actual,
                args.resolved_at,
                args.source,
                payout=args.payout,
                notes=args.notes,
            )
            output = {
                "recorded_result": asdict(record_result(root, args.round, result))
            }
        elif args.command == "payout":
            output = {
                "recorded_payout": asdict(
                    record_observed_payout(
                        root, args.round, args.question, args.payout, args.source
                    )
                )
            }
        elif args.command == "review":
            rounds = (
                [args.round]
                if args.round
                else [
                    n
                    for n in range(1, load_config(root).total_rounds + 1)
                    if (root / "data" / f"round_{n:02d}" / "questions.yaml").exists()
                ]
            )
            observations, reports = [], {}
            for n in rounds:
                path, config, _, questions, _, revisions = load_state(root, n)
                results, locked = checked_results(path, questions, config)
                lock_at = None
                if (path / "lock.json").exists():
                    lock_at, locked = read_lock(path, questions, config)
                rows = round_observations(n, questions, locked, results)
                observations.extend(rows)
                from .site_observations import latest_site_observation

                reports[str(n)] = {
                    "site_observation": latest_site_observation(root, n),
                    "resolved_questions_recorded": len(results),
                    "submitted_at_lock": len(locked),
                    "evaluated_submissions": len(rows),
                    "unresolved_submissions": sorted(
                        set(locked) - {r.question_id for r in results}
                    ),
                    "lock_captured": lock_at is not None,
                    "revision_review": revision_review(
                        revisions, questions, results, locked_at=lock_at
                    )
                    if lock_at
                    else None,
                }
            output = {
                "rounds": reports,
                "observations": observations,
                **performance_report(observations),
            }
        else:
            path, config, _, questions, current, _ = load_state(root, args.round)
            checked_results(path, questions, config)
            if args.command == "validate":
                errors = round_errors(
                    current.values(), questions, config, final=args.final
                )
                output = {
                    "valid": not errors,
                    "validation_errors": errors,
                    "warnings": allocation_summary(current.values(), questions, config)[
                        "warnings"
                    ],
                }
                print(json_text(output, pretty=True))
                return 1 if errors else 0
            if args.command == "summary":
                output = allocation_summary(current.values(), questions, config)
            else:
                allocations = read_json(args.file.read_text())
                if not isinstance(allocations, dict):
                    raise ValueError(
                        "Allocation input must be a JSON object of named allocations"
                    )
                output = compare_allocations(allocations, current, questions, config)
        print(json_text(output, pretty=True))
        return 0
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        print(f"MarketMind: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
