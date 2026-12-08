"""Compile the authoritative 108-step manifest into scoped dependency nodes."""

from __future__ import annotations
import hashlib
import json
from pathlib import Path
from .contracts import digest


class StepRegistry:
    def __init__(self, manifest: dict, handlers: dict):
        if manifest.get("design_version") != 3:
            raise ValueError("Design version 3 required")
        self.manifest = manifest
        self.hash = digest(manifest)
        self.steps = {s["id"]: s for s in manifest["steps"]}
        expected = {
            f"{chr(a)}{b:02}"
            for a in range(ord("A"), ord("R") + 1)
            for b in range(1, 7)
        }
        if set(self.steps) != expected or len(manifest["steps"]) != 108:
            raise ValueError("Exactly 108 unique responsibilities required")
        if any(
            s.get("may_write_official_records") or s.get("may_submit")
            for s in self.steps.values()
        ):
            raise ValueError("Official write forbidden")
        self.handlers = handlers
        self.implementation_hash = self._implementation_hash()
        for key in self.steps:
            self._visit(key, set(), set())

    def _implementation_hash(self):
        files = {Path(__file__).resolve()}
        files.update(Path(__file__).parent.glob("*.py"))
        skills = Path(__file__).resolve().parents[3] / "skills"
        if skills.is_dir():
            files.update(skills.rglob("*.md"))
        for handler in self.handlers.values():
            filename = getattr(getattr(handler, "__code__", None), "co_filename", None)
            if filename and Path(filename).is_file():
                files.add(Path(filename).resolve())
        forecasting = Path(__file__).resolve().parents[4] / "research/src/marketmind"
        if forecasting.is_dir():
            files.update(forecasting.rglob("*.py"))
        # Stable content identity across copies of the same two-project layout.
        portfolio = Path(__file__).resolve().parents[4]
        identities = {}
        for path in sorted(files):
            try:
                key = path.relative_to(portfolio).as_posix()
            except ValueError:
                # External handlers retain their explicit identity; never collapse
                # different external modules to the same basename.
                key = str(path)
            identities[key] = hashlib.sha256(path.read_bytes()).hexdigest()
        return digest(identities)

    def verify_implementation(self):
        if self._implementation_hash() != self.implementation_hash:
            raise ValueError(
                "IMPLEMENTATION_DRIFT: restart with current trusted code and reconcile old task ownership"
            )

    def _visit(self, key, active, done):
        if key in done:
            return
        if key in active:
            raise ValueError("Manifest dependency cycle")
        active.add(key)
        for dep in self.steps[key]["dependencies"]:
            if dep["step"] not in self.steps:
                raise ValueError("Unknown dependency")
            self._visit(dep["step"], active, done)
        active.remove(key)
        done.add(key)

    @classmethod
    def load(cls, path, handlers):
        return cls(json.loads(Path(path).read_text()), handlers)

    def nodes(self, request):
        for step, spec in self.steps.items():
            kind = spec["scope"]
            scopes = (
                request["question_ids"]
                if kind in {"QUESTION", "POST_RESOLUTION"}
                else sorted(
                    {
                        sid
                        for q in request["questions"]
                        for sid in q.get("source_ids", [])
                    }
                )
                if kind == "SHARED_SOURCE"
                else ["SYSTEM"]
                if kind == "SYSTEM"
                else ["ROUND"]
            )
            for scope in scopes:
                yield f"{scope}:{step}"

    def dependencies(self, node, request):
        scope, step = node.rsplit(":", 1)
        q = next((q for q in request["questions"] if q["question_id"] == scope), None)
        result = {}
        for d in self.steps[step]["dependencies"]:
            b = d["binding"]
            ds = d["step"]
            if b == "SAME_QUESTION":
                scopes = [scope]
            elif b == "THIS_ROUND":
                scopes = ["ROUND"]
            elif b == "ALL_REQUIRED_QUESTIONS" or b == "DECLARED_EVALUATION_CORPUS":
                scopes = request["question_ids"]
            elif b == "SYSTEM_VERSION":
                scopes = ["SYSTEM"]
            elif b == "SOURCES_IN_QUESTION_PLAN":
                scopes = q.get("source_ids", []) if q else []
            elif b == "MATCHED_SOURCE_VERSION":
                scopes = [scope]
            elif b == "REFERENCING_SOURCE_PLANS":
                scopes = [
                    x["question_id"]
                    for x in request["questions"]
                    if scope in x.get("source_ids", [])
                ]
            else:
                raise ValueError(f"Unsupported scope binding {b}")
            for s in scopes:
                result[f"{s}:{ds}"] = d.get("projection", "FULL_RECEIPT")
        return result


def project_receipt(receipt, projection):
    if projection == "FULL_RECEIPT":
        return {"receipt_id": receipt["receipt_id"]}
    if projection != "SCIENTIFIC_READINESS":
        raise ValueError("Unknown dependency projection")
    o = receipt["output"]
    keys = (
        "target_hash",
        "scientific_target_hash",
        "scientific_definition_status",
        "reporting_status",
        "calendar_status",
        "availability_status",
        "scientific_blockers",
        "scientific_readiness",
    )
    # Fail closed if a purported readiness output does not expose scientific axes.
    if not any(k in o for k in ("scientific_readiness", "scientific_blockers")):
        raise ValueError("Missing scientific readiness projection")
    return {k: o.get(k) for k in keys}
