"""Run a retained source calculation with its inputs in a fresh output directory."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


def prepare(question: Path, version: str, output: Path) -> Path:
    """Copy the exact recipe and inputs; never run inside the research archive."""
    question = question.resolve()
    output = output.resolve()
    archive = Path(__file__).resolve().parents[1]
    if output == archive or archive in output.parents:
        raise ValueError("Choose an output directory outside the research archive")
    metadata = json.loads((question / "model_inputs.json").read_text())
    record = metadata["source_calculations"][version]
    source = (question / record["script"]).resolve()
    input_dir = question / record.get("input_directory", str(Path(record["script"]).parent))
    files = [(source, "calculate.py")]
    for name in record["inputs"]:
        if Path(name).name != name:
            raise ValueError(f"Expected a plain input filename: {name}")
        files.append((input_dir / name, name))
    for path, _ in files:
        if not path.is_file():
            raise FileNotFoundError(path)
    # Some historical recipes hash themselves using this original filename.
    if '"research-calculate.py"' in source.read_text():
        files.append((source, "research-calculate.py"))
    output.mkdir(parents=True, exist_ok=False)
    for path, name in files:
        shutil.copyfile(path, output / name)
    return output / "calculate.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", type=Path, help="Question folder containing model_inputs.json")
    parser.add_argument("--version", required=True, help="Key from source_calculations")
    parser.add_argument("--output", type=Path, required=True, help="New directory outside research/")
    args = parser.parse_args()
    try:
        script = prepare(args.question, args.version, args.output)
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    subprocess.run([sys.executable, str(script)], cwd=script.parent, check=True)
    print(f"Calculation outputs: {script.parent}")


if __name__ == "__main__":
    main()
