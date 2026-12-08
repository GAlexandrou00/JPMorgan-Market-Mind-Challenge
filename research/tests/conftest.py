"""Provides shared synthetic fixtures and temporary repository copies."""

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path
import shutil

import pytest
import yaml

from marketmind.models import CompetitionConfig, Forecast, PayoutDefinition, Question


@pytest.fixture
def config():
    return CompetitionConfig(
        "Synthetic competition",
        2020,
        6,
        10,
        D(10000),
        D(250),
        D(2500),
        D(0),
        D(100),
        2,
        40,
        4,
        False,
        1,
        False,
    )


@pytest.fixture
def payout():
    return PayoutDefinition(D(1000), D("0.11"), D("0.2"), D(2500), D(1750), D(0))


@pytest.fixture
def question(payout):
    return Question(
        "Q01",
        "Synthetic question",
        "Synthetic wording",
        "Synthetic category",
        "percent",
        1,
        "Synthetic authority",
        "Synthetic resolution",
        payout,
        None,
        None,
        True,
        "synthetic",
    )


@pytest.fixture
def questions(question):
    return {
        f"Q{i:02d}": replace(question, question_id=f"Q{i:02d}") for i in range(1, 11)
    }


@pytest.fixture
def forecast():
    return Forecast("Q01", D("3.1"), D(1000), D(66), D("0.42"), D("0.31"), D("0.27"))


@pytest.fixture
def repository(tmp_path):
    source = Path(__file__).resolve().parents[1]
    root = tmp_path / "repo"
    from archive_helpers import initialize

    initialize(root)
    path = root / "data/round_01/questions.yaml"
    data = yaml.safe_load(path.read_text())
    data["round"]["started_at"] = "2020-01-01T00:00:00+00:00"
    data["round"]["expected_lock_at"] = "2020-01-08T00:00:00+00:00"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return root


@pytest.fixture
def time_one():
    return datetime(2020, 1, 2, 12, tzinfo=timezone.utc)
