"""Count of Chinese cities with October new-home price declines.

Reconstruct the retained predictive law and score its proposed answer.
Model parameters and meaningful versions are in model_inputs.json.
"""
from pathlib import Path
import argparse
from marketmind.forecasting.round_package import calculate_saved_model
from marketmind.storage import json_text


def forecast(version=None, answer=None):
    return calculate_saved_model(Path(__file__).parent, version=version, answer=answer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version")
    parser.add_argument("--answer")
    args = parser.parse_args()
    print(json_text(forecast(args.version, args.answer), pretty=True))
