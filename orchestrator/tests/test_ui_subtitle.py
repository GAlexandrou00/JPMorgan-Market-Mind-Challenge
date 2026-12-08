"""Offline regression for the mounted question header during async refreshes."""

import shutil
import subprocess
from pathlib import Path

import pytest


def test_subtitle_rendering():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for UI JavaScript regression")
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [node, "--test", "tests/subtitle_render.test.cjs"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
