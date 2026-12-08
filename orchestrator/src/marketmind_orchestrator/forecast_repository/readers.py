"""Strict, non-executing parsers for repository control files."""

import csv
import io
import json
import math
from decimal import Decimal
from typing import Any
import yaml
from .errors import RepositoryIntegrityError


class UniqueLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError("Duplicate YAML key")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping
)


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("Non-finite JSON number")


def check_finite(value):
    if isinstance(value, (float, Decimal)) and not math.isfinite(value):
        raise ValueError("Non-finite number")
    if isinstance(value, dict):
        for key, item in value.items():
            check_finite(key)
            check_finite(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            check_finite(item)


def parse_json(text):
    return json.loads(
        text,
        object_pairs_hook=pairs,
        parse_float=Decimal,
        parse_constant=reject_constant,
    )


def parse(path: str, raw: bytes) -> Any:
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise RepositoryIntegrityError(f"Invalid UTF-8: {path}") from None
    suffix = path.rsplit(".", 1)[-1].lower()
    try:
        if suffix in ("yaml", "yml"):
            data = yaml.load(text, Loader=UniqueLoader)
        elif suffix == "json":
            data = parse_json(text)
        elif suffix == "jsonl":
            data = []
            for number, line in enumerate(text.splitlines(keepends=True), 1):
                try:
                    if not line.endswith("\n") or not line.strip():
                        raise ValueError("Incomplete/blank JSONL record")
                    record = parse_json(line)
                    if not isinstance(record, dict):
                        raise ValueError("JSONL record must be an object")
                    data.append(record)
                except (ValueError, TypeError):
                    raise RepositoryIntegrityError(
                        f"Malformed JSONL: {path}, line {number}"
                    ) from None
        elif suffix == "csv":
            rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
            if not rows or not rows[0] or len(set(rows[0])) != len(rows[0]):
                raise ValueError("Missing/duplicate CSV header")
            if any(len(row) != len(rows[0]) for row in rows[1:]):
                raise ValueError("CSV row width mismatch")
            data = {
                "columns": rows[0],
                "rows": [dict(zip(rows[0], row)) for row in rows[1:]],
            }
        else:
            data = text
        check_finite(data)
        return data
    except RepositoryIntegrityError:
        raise
    except (ValueError, TypeError, yaml.YAMLError, csv.Error, RecursionError):
        raise RepositoryIntegrityError(
            f"Malformed structured artifact: {path}"
        ) from None
