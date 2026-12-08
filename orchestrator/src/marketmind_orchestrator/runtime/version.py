"""Portable identity for the application code and its local runtime assets."""

from __future__ import annotations

import hashlib
from pathlib import Path


def application_version(app_root: Path) -> str:
    """Hash runtime files, including uncommitted edits, without depending on Git.

    This identifies application inputs; the forecast repository's separate Git
    checks still control protected writes and review approvals.
    """
    root = app_root.resolve()
    source = root / "src/marketmind_orchestrator"
    if not source.is_dir():
        raise ValueError("Application root must contain src/marketmind_orchestrator")
    files = []
    for directory in [source, root / "skills", root / "ui"]:
        if not directory.is_dir():
            raise ValueError(f"Missing runtime directory: {directory.name}")
        files.extend(
            path
            for path in directory.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        )
    metadata = root / "pyproject.toml"
    if not metadata.is_file():
        raise ValueError("Application metadata is missing")
    files.append(metadata)
    digest = hashlib.sha256()
    for path in sorted(files):
        if not path.resolve().is_relative_to(root):
            raise ValueError("Runtime assets must stay within the application root")
        identity = path.relative_to(root).as_posix().encode()
        digest.update(len(identity).to_bytes(8, "big"))
        digest.update(identity)
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return "sha256:" + digest.hexdigest()
