"""Optional real-browser regression using local vendored rendering assets."""

import shutil
import subprocess
from pathlib import Path
import pytest


def test_rich_text_browser():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node and Playwright with Chrome are required")
    root = Path(__file__).resolve().parents[1]
    available = subprocess.run(
        [node, "-e", "require('playwright')"], cwd=root, capture_output=True
    )
    if available.returncode:
        pytest.skip("Playwright is required for the browser rendering check")
    subprocess.run(
        [node, "tests/rich_text_render.test.cjs"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
