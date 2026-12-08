"""Build disposable live workspaces from the retained competition archive."""

from pathlib import Path
import importlib.util
import shutil

ARCHIVE = Path(__file__).resolve().parents[1]


def initialize(root):
    root = Path(root)
    for name in ("config", "rounds", "src"):
        shutil.copytree(ARCHIVE / name, root / name)
    spec = importlib.util.spec_from_file_location(
        "initialize_workspace", ARCHIVE / "scripts/initialize_workspace.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.initialize_workspace(root)
    return root
