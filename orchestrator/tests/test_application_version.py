"""Review identity follows runtime content across copies, not a parent checkout."""

import shutil

import pytest

from marketmind_orchestrator.runtime.version import application_version


def test_identity_is_portable_and_detects_uncommitted_edits(tmp_path):
    root = tmp_path / "app"
    for folder in ["src/marketmind_orchestrator", "skills", "ui"]:
        (root / folder).mkdir(parents=True)
    (root / "src/marketmind_orchestrator/__init__.py").write_text("VERSION = 1\n")
    (root / "skills/research.md").write_text("Check sources.")
    (root / "ui/index.html").write_text("<p>Review</p>")
    (root / "pyproject.toml").write_text('[project]\nname = "test"\n')
    before = application_version(root)
    copied = tmp_path / "copied"
    shutil.copytree(root, copied)
    assert application_version(copied) == before
    (copied / "ui/index.html").write_text("<p>Changed</p>")
    assert application_version(copied) != before
    cache = root / "src/marketmind_orchestrator/__pycache__"
    cache.mkdir()
    (cache / "ignored.pyc").write_bytes(b"compiled")
    assert application_version(root) == before
    (root / "skills/research.md").unlink()
    assert application_version(root) != before


def test_missing_root_cannot_authorize_a_review(tmp_path):
    with pytest.raises(ValueError, match="Application root"):
        application_version(tmp_path)
