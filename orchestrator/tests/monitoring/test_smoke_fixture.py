"""Prepare safe ten-question live-smoke INPUTS only; no auth or inference."""

import yaml
from conftest import fixture_commit
from e2e.support import expand_round
from .conftest import configure


def test_manual_monitoring_smoke_fixture(repo_tree):
    expand_round(repo_tree, 1, 10)
    watch = configure(repo_tree, web=True)
    for index in range(2, 11):
        watch["questions"][f"Q{index:02d}"] = dict(
            status="needs_research",
            structured_sources=[],
            search_topics=[],
            materiality_rules=[],
        )
    watch["questions"]["Q01"]["search_topics"] = [
        "Official Python release announcements for this synthetic software example; no competition forecast"
    ]
    (repo_tree / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(repo_tree)
    assert len(watch["questions"]) == 10
    assert (
        repo_tree / "src/marketmind/__init__.py"
    ).read_text() == "SYNTHETIC_SOURCE = True\n"
