"""Check installed import boundaries without credentials or model calls."""

import os
import subprocess
import sys


def test_package_and_sdk_import_without_key(tmp_path):
    environment = os.environ.copy()
    environment.pop("OPENAI_API_KEY", None)
    environment.pop("PYTHONPATH", None)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import marketmind_orchestrator; import agents; from agents import Agent; "
            'assert "site-packages" in agents.__file__; '
            'assert marketmind_orchestrator.__version__ == "0.1.0"',
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
