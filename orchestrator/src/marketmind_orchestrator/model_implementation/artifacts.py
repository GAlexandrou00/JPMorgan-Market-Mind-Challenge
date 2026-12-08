"""Private, bounded, redacted local execution evidence."""

import json
import os
import re
import tempfile
from pathlib import Path
from marketmind_orchestrator.forecast_repository.writes import secret_check


PATTERNS = (
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?(?:-----END [^\n]+-----|$)",
    r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|AKIA[A-Z0-9]{16})\b",
    r"(?i)\b(?:bearer\s+)[A-Za-z0-9._~+/-]+",
    r'(?i)(?:api[_-]?key|access[_-]?token|password|secret)\s*[=:]\s*["\']?[^\s,"\'}]+',
    r"https?://[^\s/@]+:[^\s/@]+@",
)


def redact(text):
    for pattern in PATTERNS:
        text = re.sub(pattern, "[REDACTED]", text)
    return text


def reject_secrets(text):
    secret_check(text.encode())
    if redact(text) != text:
        raise ValueError("Credential material is not allowed in execution inputs")


def safe_test_identifier(value):
    """Keep a deterministic audit identity without re-injecting credential text."""
    if redact(value) == value:
        return value
    import hashlib

    return (
        "[REDACTED TEST IDENTIFIER sha256:"
        + hashlib.sha256(value.encode()).hexdigest()
        + "]"
    )


def private_directory(path):
    path = Path(path).expanduser().absolute()
    if path == Path(path.anchor):
        raise ValueError("Filesystem roots cannot be runtime artifact directories")
    # Reject symlink ancestors before creating execution state.
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Runtime state must not traverse symlinks")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path, 0o700)
    return path.resolve()


def write_artifact(directory, name, text):
    target = Path(directory) / name
    if target.is_symlink():
        raise ValueError("Runtime artifact cannot be a symlink")
    fd, temporary = tempfile.mkstemp(dir=directory, prefix=".artifact-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target


def write_json(directory, name, value):
    return write_artifact(
        directory, name, json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
    )
