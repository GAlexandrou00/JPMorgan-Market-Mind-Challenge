"""Fixed canonical allocation child. Inputs never name commands or imports."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text())
    from marketmind.return_first import propose_allocation
    from .science import json_value

    result = json_value(propose_allocation(data))
    Path(args.output).write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
    )


if __name__ == "__main__":
    main()
