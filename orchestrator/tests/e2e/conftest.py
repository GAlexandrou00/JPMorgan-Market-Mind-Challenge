"""No unexpected sockets; every scenario uses private synthetic state."""

import socket
import pytest
from .support import Harness, expand_round


@pytest.fixture(autouse=True)
def offline_boundary(monkeypatch):
    original = socket.socket.connect
    original_ex = socket.socket.connect_ex

    def checked(method):
        def connect(sock, address):
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                assert address[0] in {"127.0.0.1", "::1", "localhost"}, (
                    f"Unexpected outbound network: {address[0]}"
                )
            return method(sock, address)

        return connect

    monkeypatch.setattr(socket.socket, "connect", checked(original))
    monkeypatch.setattr(socket.socket, "connect_ex", checked(original_ex))
    monkeypatch.setenv("OPENAI_API_KEY", "THIS_MUST_NEVER_BE_USED")
    monkeypatch.setenv(
        "OPENAI_CUSTOM_HEADERS", "Authorization: Bearer THIS_MUST_NEVER_BE_USED"
    )


@pytest.fixture
def harness(repo_tree, tmp_path, fake_codex):
    expand_round(repo_tree, 1, 10)
    return Harness(repo_tree, tmp_path, fake_codex)


@pytest.fixture
def small_harness(harness):
    expand_round(harness.repo_root, 1, 2)
    return harness
