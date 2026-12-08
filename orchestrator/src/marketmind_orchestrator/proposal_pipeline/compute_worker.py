"""Fixed calculator entrypoint; input never supplies commands, imports or paths."""

import argparse
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    source = json.loads(Path(a.input).read_text())
    from marketmind_orchestrator.proposal_pipeline.science import reproduce_question

    result = reproduce_question(source)
    Path(a.output).write_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
    )


if __name__ == "__main__":
    main()
