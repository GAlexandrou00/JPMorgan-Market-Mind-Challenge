import hashlib
import pytest
from conftest import fixture_commit
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from marketmind_orchestrator.forecast_repository.errors import (
    RepositoryPathError,
    RepositoryIntegrityError,
    RepositoryConflictError,
)


@pytest.mark.parametrize(
    "path",
    [
        "../escape",
        "/tmp/absolute",
        ".git/config",
        "docs/../../escape",
        "docs/.git/config",
        "",
        ".",
        "bad\\path",
        "bad\0path",
    ],
)
def test_unsafe_paths(forecast_repo, path):
    for write in (False, True):
        with pytest.raises(RepositoryPathError):
            forecast_repo.resolve_path(path, write=write)


def test_symlink_boundaries(forecast_repo, tmp_path):
    outside = tmp_path / "outside"
    outside.write_text("private")
    (forecast_repo.root / "escape").symlink_to(outside)
    (forecast_repo.root / "internal").symlink_to(forecast_repo.root / "README.md")
    (forecast_repo.root / "git-alias").symlink_to(forecast_repo.root / ".git")
    with pytest.raises(RepositoryPathError):
        forecast_repo.read_text("escape")
    with pytest.raises(RepositoryPathError):
        forecast_repo.read_text("git-alias/config")
    assert forecast_repo.read_text("internal") == forecast_repo.read_text("README.md")
    with pytest.raises(RepositoryPathError):
        forecast_repo.resolve_path("internal", write=True)


def test_hash_exact_bytes(forecast_repo):
    path = "data/round_01/research/q01_cpi.qmd"
    target = forecast_repo.root / path
    original = target.read_bytes()
    ref = forecast_repo.read_artifact(path)
    assert ref.content_version == "sha256:" + hashlib.sha256(original).hexdigest()
    assert ref == forecast_repo.read_artifact(path)
    target.write_bytes(original.replace(b"\n", b"\r\n"))
    assert forecast_repo.read_artifact(path).content_version != ref.content_version
    target.write_bytes(original)
    assert forecast_repo.read_artifact(path).content_version == ref.content_version


def test_missing_artifact(forecast_repo):
    ref = forecast_repo.read_artifact("missing.json")
    assert not ref.exists and ref.content_version is None and ref.size_bytes == 0
    with pytest.raises(RepositoryIntegrityError):
        forecast_repo.read_document("missing.json")


def test_manifest_stability_and_contributors(forecast_repo):
    paths = ["README.md", "AGENTS.md"]
    manifest = forecast_repo.artifact_manifest(paths)
    assert manifest.token.startswith("manifest-v1:")
    assert [r.relative_path for r in manifest.entries] == sorted(paths)
    assert manifest.token == forecast_repo.artifact_manifest(reversed(paths)).token
    assert (
        manifest.token
        == GitForecastRepository(forecast_repo.root).artifact_manifest(paths).token
    )
    assert manifest.token != forecast_repo.artifact_manifest(paths[:1]).token
    (forecast_repo.root / "README.md").write_text("changed")
    assert manifest.token != forecast_repo.artifact_manifest(paths).token


@pytest.mark.parametrize(
    "paths", [[], ["README.md", "./README.md"], ["README.md", "missing"]]
)
def test_invalid_manifest(forecast_repo, paths):
    with pytest.raises(RepositoryIntegrityError):
        forecast_repo.artifact_manifest(paths)


def test_version_guard(forecast_repo):
    ref = forecast_repo.read_artifact("README.md")
    head = forecast_repo.snapshot().head_sha
    forecast_repo.validate_artifact_versions((ref,), expected_head=head)
    (forecast_repo.root / "README.md").write_text("new")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.validate_artifact_versions((ref,), expected_head=head)


@pytest.mark.parametrize(
    "name,raw",
    [
        ("bad.yaml", b"a: 1\na: 2\n"),
        ("bad.yaml", b"!!python/object/apply:os.system [echo BAD]"),
        ("bad.yaml", b"a: .nan"),
        ("bad.yaml", b"a: ["),
        ("bad.json", b'{"a":1,"a":2}'),
        ("bad.json", b'{"a":NaN}'),
        ("bad.json", b"{broken"),
        ("bad.jsonl", b"{}\n{broken}\n"),
        ("bad.jsonl", b"{}"),
        ("bad.jsonl", b"\n"),
        ("bad.jsonl", b"[]\n"),
        ("bad.csv", b"a,a\n1,2\n"),
        ("bad.csv", b"a,b\n1\n"),
        ("bad.qmd", b"\xff"),
    ],
)
def test_strict_parsing(forecast_repo, name, raw):
    (forecast_repo.root / name).write_bytes(raw)
    with pytest.raises(RepositoryIntegrityError) as error:
        forecast_repo.read_structured_file(name)
    if name.endswith("jsonl"):
        assert "line " in str(error.value)


def test_large_artifacts_hash_in_chunks(forecast_repo):
    raw = b"x" * (2 * 1024 * 1024)
    (forecast_repo.root / "large.bin").write_bytes(raw)
    ref = forecast_repo.read_artifact("large.bin")
    assert ref.content_sha256 == hashlib.sha256(
        raw
    ).hexdigest() and ref.size_bytes == len(raw)
