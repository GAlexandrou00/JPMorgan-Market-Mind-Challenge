"""Validate canonical skill bundles offline without runtime registration or credentials."""

import re
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
EXPECTED = {
    "marketmind-core",
    "round-triage",
    "question-research",
    "source-quality",
    "forecasting-models",
    "monitoring",
    "codex-handoff",
    "allocation",
}


def read_manifest(path):
    """Read the two plain scalar fields used by these instruction-only manifests."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines and lines[0] == "---", f"Missing front matter: {path}"
    assert "---" in lines[1:], f"Unclosed front matter: {path}"
    end = lines.index("---", 1)
    metadata = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        assert separator and key in {"name", "description"}, f"Unexpected field: {path}"
        assert key not in metadata, f"Duplicate field: {path}"
        assert value.strip(), f"Empty field: {path}"
        # This deliberately validates our plain-scalar format, not general YAML.
        assert not any(char in value for char in "\n#{}[]"), (
            f"Unsupported scalar: {path}"
        )
        assert ": " not in value, f"Quote colon-containing YAML scalar: {path}"
        metadata[key] = value.strip()
    assert set(metadata) == {"name", "description"}, f"Incomplete metadata: {path}"
    body = "\n".join(lines[end + 1 :]).strip()
    assert body, f"Empty instructions: {path}"
    return metadata, body


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_manifest_and_resource_boundaries(name):
    owner = SKILLS / name
    assert owner.is_dir() and not owner.is_symlink()
    manifests = [p for p in owner.rglob("*") if p.name.lower() == "skill.md"]
    assert manifests == [owner / "SKILL.md"]
    metadata, body = read_manifest(owner / "SKILL.md")
    assert metadata["name"] == name
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", metadata["name"])
    assert len(metadata["name"]) < 64
    assert 50 <= len(metadata["description"]) <= 1024
    assert len(metadata["description"].split()) >= 12
    assert len(body.split()) >= 150
    for resource in owner.rglob("*"):
        assert not resource.is_symlink(), f"Noncanonical resource: {resource}"
        assert resource.resolve().is_relative_to(owner.resolve())
        if resource.is_file():
            content = resource.read_text(encoding="utf-8")
            assert not re.search(r"/Users/|[A-Za-z]:\\Users\\", content)
            assert not re.search(
                r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}"
                r"|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN .*PRIVATE KEY-----",
                content,
            )
    for target in re.findall(r"\]\(([^)]+\.md)\)", body):
        reference = (owner / target).resolve()
        assert reference.is_relative_to(SKILLS.resolve())
        assert reference.is_file(), f"Broken cross-skill reference: {target}"


def test_exact_canonical_set_and_unique_discovery_metadata():
    assert {p.name for p in SKILLS.iterdir() if p.is_dir()} == EXPECTED
    assert len(list(SKILLS.rglob("SKILL.md"))) == len(EXPECTED)
    metadata = [read_manifest(SKILLS / name / "SKILL.md")[0] for name in EXPECTED]
    assert len({item["name"] for item in metadata}) == len(EXPECTED)
    assert len({item["description"] for item in metadata}) == len(EXPECTED)


@pytest.mark.parametrize(
    "text",
    [
        "name: missing-front-matter",
        "---\nname: unclosed",
        "---\nname: example\ndescription: \n---\nInstructions",
        "---\nname: example\nname: duplicate\ndescription: example\n---\nInstructions",
        "---\nname: example\ndescription: example\n---\n",
    ],
)
def test_validation_rejects_incomplete_manifests(tmp_path, text):
    path = tmp_path / "SKILL.md"
    path.write_text(text)
    with pytest.raises(AssertionError):
        read_manifest(path)
