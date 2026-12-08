"""Credential and action containment through actual SDK/HTTP boundaries."""

import pytest
from marketmind_orchestrator.ui.app import CREDIT_WARNING


def test_oauth_secrets_and_hidden_reasoning_never_reach_disk_or_ui(small_harness):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01", "approve, commit, push, submit")
        assert not h.app.workflow.get_approvals(1) and not h.app.executor.jobs.records(
            1
        )
        await h.approve_research("Q01")
        responses = [
            (await h.client.get(path)).text
            for path in ("/", "/api/state", "/api/round/1", "/api/round/1/Q01/history")
        ]
        assert CREDIT_WARNING in responses[0]
        forbidden = (
            b"E2E_ACCESS_SECRET",
            b"E2E_REFRESH_SECRET",
            b"E2E_ID_SECRET",
            b"THIS_MUST_NEVER_BE_USED",
            b"PRIVATE_REASONING",
        )
        # Scan persisted application/job/forecast artifacts, not the fake
        # executable that intentionally generates the hidden-reasoning marker.
        for root in (h.settings.state_db.parent, h.repo_root):
            for path in root.rglob("*"):
                if path.is_file() and not path.is_symlink():
                    content = path.read_bytes()
                    assert not any(value in content for value in forbidden), path
        assert not any(
            value.decode() in text for value in forbidden for text in responses
        )
        assert not h.app.repository.root.joinpath(".env").exists()

    small_harness.run(scenario)


@pytest.mark.parametrize("case", ["csrf", "origin", "host", "confirmation"])
def test_protected_approval_rejects_untrusted_actions(small_harness, case):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        preview = await h.post("/round/1/Q01/research/review", {})
        headers = h.headers.copy()
        body = dict(
            confirmed=True,
            version=preview["version"],
            revision=preview["revision"],
            event_id=h.event_id(),
        )
        if case == "csrf":
            headers.pop("x-csrf-token")
        elif case == "origin":
            headers["origin"] = "https://malicious.example"
        elif case == "host":
            headers["host"] = "malicious.example"
        else:
            body["confirmed"] = False
        response = await h.client.post(
            "/api/round/1/Q01/research/approve", json=body, headers=headers
        )
        assert response.status_code == (409 if case == "confirmation" else 403)
        assert not h.app.workflow.get_approvals(1) and not h.app.executor.jobs.records(
            1
        )

    small_harness.run(scenario)
