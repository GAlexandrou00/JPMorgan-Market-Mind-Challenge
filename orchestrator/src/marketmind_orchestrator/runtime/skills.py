"""Read only the role's canonical skills on each run; no persistent copies."""

import hashlib
import json
from marketmind_orchestrator.agents.common import validate_required_skills


def materialize(spec, root):
    texts, hashes = [], {}
    for path in validate_required_skills(spec, root):
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        texts.append(text)
        components = {"SKILL.md": hashlib.sha256(raw).hexdigest()}
        # Existing app callers retain the protected procedure after compact
        # manifests were split into progressive references. Proposal profiles use
        # their separate complete mode compiler and never load this branch.
        reference = path.parent / "references/protected-operation.md"
        if reference.exists():
            from marketmind_orchestrator.proposal_pipeline.views import load_reference

            loaded = load_reference(
                root, path.parent.name, "references/protected-operation.md"
            )
            texts.append(loaded["text"])
            components[loaded["reference"]] = loaded["sha256"]
        hashes[path.parent.name] = (
            "sha256:"
            + hashlib.sha256(
                json.dumps(components, sort_keys=True).encode()
            ).hexdigest()
        )
    return "\n\n".join(texts), hashes
