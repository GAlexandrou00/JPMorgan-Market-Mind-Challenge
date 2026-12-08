"""Inspect retained allocation records or evaluate an allocation-engine input."""

import argparse
import json
from pathlib import Path

from marketmind.return_first import propose_allocation
from marketmind.storage import read_json, json_text


def is_engine_input(data):
    return isinstance(data, dict) and {"mechanics", "questions", "bankroll"} <= data.keys()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Round allocation.json or complete engine input")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--scenario", help="Calculate a saved engine input by its key")
    action.add_argument("--show", help="Print a saved record without recalculating it")
    action.add_argument("--list", action="store_true", help="List saved records and their types")
    args = parser.parse_args()
    data = read_json(args.input.read_text())
    records = data.get("saved_scenarios", {}) if isinstance(data, dict) else {}
    if args.list:
        for key, record in records.items():
            kind = "input" if is_engine_input(record) else "record"
            print(f"{kind}\t{key}")
        return
    key = args.show or args.scenario
    if key:
        if key not in records:
            parser.error(f"No saved record named {key!r}; use --list")
        data = records[key]
    if args.show:
        original = json.loads(args.input.read_text())["saved_scenarios"][key]
        print(json.dumps(original, indent=2, ensure_ascii=False))
        return
    if not is_engine_input(data):
        parser.error("This is a saved proposal/result, not an engine input. Use --show to inspect it; use --list to find inputs.")
    try:
        result = propose_allocation(data)
    except ValueError as error:
        parser.error(str(error))
    print(json_text(result, pretty=True))


if __name__ == "__main__":
    main()
