"""Loads and validates files, appends decision revisions and writes recoverable snapshots."""

from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import csv
import hashlib
import io
import json
import os
import tempfile

import yaml

from .models import (
    CompetitionConfig,
    Forecast,
    ForecastRevision,
    Question,
    Result,
    boolean,
    decimal,
    optional_decimal,
    timestamp,
)
from .scoring import (
    UnsupportedMechanic,
    classify_outcome,
    expected_value,
    gross_and_profit,
)
from .validation import (
    config_errors,
    forecast_errors,
    question_errors,
    require_valid,
    round_errors,
)

FORECAST_FIELDS = list(Forecast.__dataclass_fields__)
RESULT_FIELDS = list(Result.__dataclass_fields__)


def json_default(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def json_text(value, *, pretty=False):
    return json.dumps(
        value,
        default=json_default,
        ensure_ascii=False,
        sort_keys=True,
        indent=2 if pretty else None,
        allow_nan=False,
    )


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(text):
    def reject(value):
        raise ValueError(f"Non-finite JSON number: {value}")

    return json.loads(
        text,
        parse_float=Decimal,
        parse_constant=reject,
        object_pairs_hook=_unique_pairs,
    )


class _UniqueLoader(yaml.SafeLoader):
    pass


def _unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f"Duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


_UniqueLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping
)
_UniqueLoader.add_constructor(
    "tag:yaml.org,2002:float",
    lambda loader, node: decimal(loader.construct_scalar(node)),
)


def read_yaml(path: Path):
    with path.open(encoding="utf-8") as file:
        result = yaml.load(file, Loader=_UniqueLoader)
    if not isinstance(result, dict):
        raise ValueError(f"Expected YAML mapping: {path}")
    return result


def load_config(root: Path) -> CompetitionConfig:
    config_path = root / "config/competition.yaml"
    if not config_path.exists():
        config_path = root / "config/competition.json"
    config = CompetitionConfig.from_mapping(read_yaml(config_path))
    require_valid(config_errors(config))
    return config


def round_path(root: Path, number: int) -> Path:
    config = load_config(root)
    if not 1 <= number <= config.total_rounds:
        raise ValueError("Round number outside competition range")
    legacy = root / "data" / f"round_{number:02d}"
    return legacy if legacy.exists() else root / "rounds" / f"round_{number:02d}"


def load_questions(path: Path, config: CompetitionConfig):
    definition_path = path / "questions.json"
    if not definition_path.exists():
        definition_path = path / "questions.yaml"
    data = read_yaml(definition_path)
    metadata = data["round"]
    complete = boolean(metadata["complete"])
    if metadata["number"] != int(path.name.removeprefix("round_")):
        raise ValueError("Round metadata disagrees with its folder")
    timestamp(metadata["started_at"])
    if boolean(metadata["lock_time_confirmed"]):
        lock_at = timestamp(metadata["confirmed_lock_at"])
        if lock_at <= timestamp(metadata["started_at"]):
            raise ValueError("Confirmed lock must follow round start")
    elif metadata.get("confirmed_lock_at") is not None:
        raise ValueError("A confirmed lock timestamp needs lock_time_confirmed: true")
    questions = [Question.from_mapping(q) for q in data["questions"]]
    require_valid(question_errors(questions, config, complete=complete))
    return metadata, {q.question_id: q for q in questions}


def _read_csv(path: Path, fields: list[str]):
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != fields:
            raise ValueError(
                f"Unexpected columns or order in {path.name}; do not silently discard data"
            )
        rows = list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError(f"Malformed CSV row in {path.name}")
    return rows


def read_forecasts(path: Path) -> list[Forecast]:
    return [Forecast.from_mapping(row) for row in _read_csv(path, FORECAST_FIELDS)]


def _csv_text(objects, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for item in objects:
        row = asdict(item)
        writer.writerow(
            {
                key: ""
                if row[key] is None
                else (
                    row[key].isoformat()
                    if isinstance(row[key], datetime)
                    else str(row[key]).lower()
                    if isinstance(row[key], bool)
                    else row[key]
                )
                for key in fields
            }
        )
    return stream.getvalue()


def _atomic_write(path: Path, contents: str):
    fd, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as file:
            file.write(contents)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


@contextmanager
def _writer_guard(path: Path):
    guard = path / ".marketmind.lock"
    try:
        fd = os.open(guard, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError(
            "Another writer or interrupted operation holds .marketmind.lock; inspect it before removing a stale guard"
        ) from exc
    try:
        with os.fdopen(fd, "w") as file:
            file.write(str(os.getpid()))
        yield
    finally:
        guard.unlink()


def _digest(record):
    return hashlib.sha256(json_text(record).encode()).hexdigest()


def read_revisions(path: Path) -> list[ForecastRevision]:
    revisions, previous_hash = [], None
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            if not line.endswith("\n"):
                raise ValueError(
                    f"Truncated revision at line {number}; inspect before recovery"
                )
            record = read_json(line)
            claimed_hash = record.pop("record_hash")
            if (
                record["previous_hash"] != previous_hash
                or _digest(record) != claimed_hash
            ):
                raise ValueError(f"Revision history integrity failure at line {number}")
            when = timestamp(record["timestamp"])
            decision = Forecast.from_mapping(record)
            if (
                decision.last_updated_at != when
                or not isinstance(record["reason"], str)
                or not record["reason"].strip()
            ):
                raise ValueError(
                    f"Invalid revision timestamp or reason at line {number}"
                )
            revisions.append(
                ForecastRevision(
                    when,
                    decision,
                    record["reason"],
                    record.get("source_notes", ""),
                    previous_hash,
                    claimed_hash,
                )
            )
            previous_hash = claimed_hash
    return revisions


def _with_expected(forecast: Forecast, question: Question) -> Forecast:
    gross, profit = None, None
    if forecast.stake > 0:
        try:
            ev = expected_value(forecast, question.payout)
            gross, profit = ev.expected_gross_payout, ev.expected_profit
        except UnsupportedMechanic:
            pass
    return replace(forecast, expected_gross_payout=gross, expected_profit=profit)


def _replay(revisions, questions, config, *, cutoff=None):
    current = {qid: Forecast(qid) for qid in questions}
    for revision in revisions:
        decision, when = revision.decision, revision.timestamp
        if cutoff is not None and when >= cutoff:
            continue
        old = current.get(decision.question_id)
        require_valid(forecast_errors(decision, questions, config, old))
        if old and old.last_updated_at and when <= old.last_updated_at:
            raise ValueError("Revision timestamps must strictly increase per question")
        current[decision.question_id] = _with_expected(
            decision, questions[decision.question_id]
        )
        require_valid(round_errors(current.values(), questions, config))
    return current


def load_state(root: Path, number: int, *, check_snapshot=True):
    config = load_config(root)
    path = round_path(root, number)
    metadata, questions = load_questions(path, config)
    forecasts = read_forecasts(path / "forecasts.csv")
    require_valid(round_errors(forecasts, questions, config))
    if set(f.question_id for f in forecasts) != set(questions):
        raise ValueError("Forecast snapshot must contain one row per known question")
    revisions = read_revisions(path / "revisions.jsonl")
    replayed = _replay(revisions, questions, config)
    current = {f.question_id: f for f in forecasts}
    if check_snapshot and current != replayed:
        raise ValueError(
            "Forecast snapshot differs from revision history; inspect and run rebuild"
        )
    return path, config, metadata, questions, current, revisions


def record_revision(
    root: Path,
    number: int,
    forecast: Forecast,
    reason: str,
    *,
    source_notes: str = "",
    at: datetime | None = None,
) -> ForecastRevision:
    path = round_path(root, number)
    with _writer_guard(path):
        path, config, metadata, questions, current, revisions = load_state(root, number)
        if (path / "lock.json").exists():
            raise ValueError("Round has been captured at lock; no further revisions")
        when = timestamp(at or datetime.now(timezone.utc))
        if when > datetime.now(timezone.utc):
            raise ValueError("Cannot record a future decision")
        if when < timestamp(metadata["started_at"]):
            raise ValueError("Decision precedes round start")
        if metadata["lock_time_confirmed"] and when >= timestamp(
            metadata["confirmed_lock_at"]
        ):
            raise ValueError("Decision is at or after the confirmed round lock")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("A revision reason is required")
        old = current.get(forecast.question_id)
        if old and old.last_updated_at and when <= old.last_updated_at:
            raise ValueError("Revision timestamps must strictly increase per question")
        submitted = forecast.submitted_at
        if forecast.status == "submitted" and submitted is None:
            submitted = old.submitted_at if old and old.status == "submitted" else when
        decision = replace(forecast, last_updated_at=when, submitted_at=submitted)
        require_valid(forecast_errors(decision, questions, config, old))
        if submitted and submitted < timestamp(metadata["started_at"]):
            raise ValueError("Submission precedes round start")
        decision = _with_expected(decision, questions[decision.question_id])
        proposed = {**current, decision.question_id: decision}
        require_valid(
            round_errors(proposed.values(), questions, config, previous=current)
        )
        previous_hash = revisions[-1].record_hash if revisions else None
        record = {
            **asdict(decision),
            "timestamp": when,
            "reason": reason,
            "source_notes": source_notes,
            "previous_hash": previous_hash,
        }
        record_hash = _digest(record)
        record["record_hash"] = record_hash
        with (path / "revisions.jsonl").open("a", encoding="utf-8") as file:
            file.write(json_text(record) + "\n")
            file.flush()
            os.fsync(file.fileno())
        _atomic_write(
            path / "forecasts.csv", _csv_text(proposed.values(), FORECAST_FIELDS)
        )
        return ForecastRevision(
            when, decision, reason, source_notes, previous_hash, record_hash
        )


def rebuild_snapshot(root: Path, number: int, *, include_results: bool = False):
    path = round_path(root, number)
    with _writer_guard(path):
        config = load_config(root)
        _, questions = load_questions(path, config)
        revisions = read_revisions(path / "revisions.jsonl")
        current = _replay(revisions, questions, config)
        _atomic_write(
            path / "forecasts.csv", _csv_text(current.values(), FORECAST_FIELDS)
        )
        if include_results:
            results = read_results(path / "results.csv")
            if results:
                _, locked = read_lock(path, questions, config)
                if any(r.question_id not in questions for r in results):
                    raise ValueError("Unknown question in result file")
                recalculated = [
                    evaluate_result(
                        r, locked.get(r.question_id), questions[r.question_id]
                    )
                    for r in results
                ]
                _atomic_write(
                    path / "results.csv", _csv_text(recalculated, RESULT_FIELDS)
                )


def capture_lock(root: Path, number: int, at: datetime):
    at = timestamp(at)
    path = round_path(root, number)
    with _writer_guard(path):
        if (path / "lock.json").exists():
            raise ValueError("Lock capture already exists; refusing to overwrite")
        _, config, metadata, questions, _, revisions = load_state(root, number)
        if at > datetime.now(timezone.utc):
            raise ValueError("Cannot capture a future lock")
        if at <= timestamp(metadata["started_at"]):
            raise ValueError("Lock must follow round start")
        if metadata["lock_time_confirmed"] and at != timestamp(
            metadata["confirmed_lock_at"]
        ):
            raise ValueError("Capture time disagrees with confirmed lock")
        current = _replay(revisions, questions, config, cutoff=at)
        drafts = [
            f.question_id
            for f in current.values()
            if f.status == "draft" and f.stake > 0
        ]
        if drafts:
            raise ValueError(
                f"Confirm whether these tentative trades were submitted before lock: {drafts}"
            )
        submitted = [f for f in current.values() if f.status == "submitted"]
        if len(submitted) < config.minimum_answers_for_next_balance:
            raise ValueError("No qualifying submitted trade to capture")
        record = {
            "round": number,
            "locked_at": at,
            "captured_at": datetime.now(timezone.utc),
            "revisions_head": revisions[-1].record_hash if revisions else None,
            "forecasts": [asdict(f) for f in submitted],
        }
        record["record_hash"] = _digest(record)
        _atomic_write(path / "lock.json", json_text(record, pretty=True) + "\n")


def read_lock(path: Path, questions, config) -> tuple[datetime, dict[str, Forecast]]:
    record = read_json((path / "lock.json").read_text())
    claimed = record.pop("record_hash")
    if _digest(record) != claimed:
        raise ValueError("Lock capture integrity failure")
    locked_at = timestamp(record["locked_at"])
    captured_at = timestamp(record["captured_at"])
    if captured_at < locked_at or locked_at > datetime.now(timezone.utc):
        raise ValueError("Invalid lock capture timing")
    revisions = read_revisions(path / "revisions.jsonl")
    if record["revisions_head"] != (revisions[-1].record_hash if revisions else None):
        raise ValueError("History changed after lock capture")
    expected = {
        qid: f
        for qid, f in _replay(revisions, questions, config, cutoff=locked_at).items()
        if f.status == "submitted"
    }
    forecasts = [Forecast.from_mapping(f) for f in record["forecasts"]]
    require_valid(round_errors(forecasts, questions, config))
    captured = {f.question_id: f for f in forecasts}
    # Expected metrics can evolve after mechanics are confirmed; decisions cannot.
    strip_ev = lambda f: replace(f, expected_gross_payout=None, expected_profit=None)
    if {k: strip_ev(f) for k, f in captured.items()} != {
        k: strip_ev(f) for k, f in expected.items()
    }:
        raise ValueError("Lock capture differs from pre-lock submitted history")
    return locked_at, captured


def _optional_bool(value):
    if value == "":
        return None
    if value not in {"true", "false"}:
        raise ValueError("Result flags must be true, false or blank")
    return value == "true"


def read_results(path: Path) -> list[Result]:
    results = []
    for row in _read_csv(path, RESULT_FIELDS):
        result = Result(
            row["question_id"],
            decimal(row["actual_outcome"]),
            timestamp(row["resolved_at"]),
            row["resolution_source"],
            optional_decimal(row["absolute_error"]),
            *(
                _optional_bool(row[key])
                for key in ("bullseye_hit", "partial_hit", "miss")
            ),
            *(
                optional_decimal(row[key])
                for key in ("stake_at_lock", "payout", "net_profit")
            ),
            row["notes"],
        )
        if not result.resolution_source.strip() or result.resolved_at > datetime.now(
            timezone.utc
        ):
            raise ValueError(
                "Results need a source and cannot be resolved in the future"
            )
        if result.payout is not None and result.payout < 0:
            raise ValueError("Observed payout cannot be negative")
        results.append(result)
    if len({r.question_id for r in results}) != len(results):
        raise ValueError("Duplicate result IDs")
    return results


def evaluate_result(
    result: Result, forecast: Forecast | None, question: Question
) -> Result:
    if forecast is None:
        return replace(
            result,
            absolute_error=None,
            bullseye_hit=None,
            partial_hit=None,
            miss=None,
            stake_at_lock=None,
            net_profit=None,
        )
    event = classify_outcome(forecast.forecast, result.actual_outcome, question.payout)
    net = None
    if result.payout is not None:
        if event == "miss" and result.payout != 0:
            raise ValueError(
                "Observed nonzero miss payout conflicts with stored zero-return miss rule"
            )
        _, net = gross_and_profit(result.payout, forecast.stake, event, question.payout)
    return replace(
        result,
        absolute_error=abs(forecast.forecast - result.actual_outcome),
        bullseye_hit=event == "bullseye",
        partial_hit=event == "partial_only",
        miss=event == "miss",
        stake_at_lock=forecast.stake,
        net_profit=net,
    )


def checked_results(path, questions, config):
    results = read_results(path / "results.csv")
    if not results:
        if (path / "lock.json").exists():
            read_lock(path, questions, config)
        return [], {}
    _, locked = read_lock(path, questions, config)
    for result in results:
        if result.question_id not in questions:
            raise ValueError(f"Unknown result question: {result.question_id}")
        if result != evaluate_result(
            result, locked.get(result.question_id), questions[result.question_id]
        ):
            raise ValueError(
                f"{result.question_id}: derived result fields disagree with recorded inputs"
            )
    return results, locked


def record_result(root: Path, number: int, result: Result):
    path = round_path(root, number)
    with _writer_guard(path):
        _, config, _, questions, _, _ = load_state(root, number)
        results, _ = checked_results(path, questions, config)
        _, locked = read_lock(path, questions, config)
        if result.question_id not in questions:
            raise ValueError("Unknown result question")
        if any(r.question_id == result.question_id for r in results):
            raise ValueError("Result already recorded; refusing to silently overwrite")
        if not result.resolution_source.strip() or timestamp(
            result.resolved_at
        ) > datetime.now(timezone.utc):
            raise ValueError(
                "Provide an official resolution source and a non-future resolution timestamp"
            )
        decimal(result.actual_outcome)
        if result.payout is not None and decimal(result.payout) < 0:
            raise ValueError("Observed payout cannot be negative")
        evaluated = evaluate_result(
            result, locked.get(result.question_id), questions[result.question_id]
        )
        results.append(evaluated)
        _atomic_write(path / "results.csv", _csv_text(results, RESULT_FIELDS))
        return evaluated


def record_observed_payout(
    root: Path, number: int, question_id: str, payout: Decimal, source: str
):
    """Fill a previously unknown payout; preserve the official outcome and refuse replacement."""
    payout = decimal(payout)
    if payout < 0 or not source.strip():
        raise ValueError(
            "Observed payout must be nonnegative and have an evidence source"
        )
    path = round_path(root, number)
    with _writer_guard(path):
        _, config, _, questions, _, _ = load_state(root, number)
        results, locked = checked_results(path, questions, config)
        old = next((r for r in results if r.question_id == question_id), None)
        if old is None:
            raise ValueError("Record the official outcome before its payout")
        if old.payout is not None:
            raise ValueError("Payout already recorded; refusing to silently replace it")
        if question_id not in locked:
            raise ValueError("Cannot attach a trade payout to an unanswered question")
        notes = (
            old.notes
            + ("\n" if old.notes else "")
            + f"Observed payout evidence: {source}; recorded {datetime.now(timezone.utc).isoformat()}"
        )
        updated = evaluate_result(
            replace(old, payout=payout, notes=notes),
            locked[question_id],
            questions[question_id],
        )
        _atomic_write(
            path / "results.csv",
            _csv_text(
                [updated if r.question_id == question_id else r for r in results],
                RESULT_FIELDS,
            ),
        )
        return updated
