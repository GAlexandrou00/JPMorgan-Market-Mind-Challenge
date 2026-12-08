from marketmind_orchestrator import launcher


def test_reuse_ready_service_without_spawn(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "ready", lambda: True)
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("duplicate")),
    )
    launcher.control(tmp_path, "start", open_browser=False)
    launcher.control(tmp_path, "start", open_browser=False)


def test_stop_never_signals_unowned_pid(tmp_path, monkeypatch):
    import json

    runtime = tmp_path / ".state/launcher"
    runtime.mkdir(parents=True)
    (runtime / "service.json").write_text(
        json.dumps({"pid": 123, "identity": "old process"})
    )
    monkeypatch.setattr(launcher, "identity", lambda pid: "unrelated process")
    monkeypatch.setattr(
        launcher.os,
        "kill",
        lambda *args: (_ for _ in ()).throw(AssertionError("unowned kill")),
    )
    launcher.control(tmp_path, "stop")
    assert not (runtime / "service.json").exists()


def test_ownership_requires_exact_identity(monkeypatch):
    stamp = "today python -m marketmind_orchestrator.launcher supervise"
    monkeypatch.setattr(launcher, "identity", lambda pid: stamp)
    assert launcher.owned({"pid": 1, "identity": stamp})
    assert not launcher.owned({"pid": 1, "identity": "yesterday " + stamp})


def test_start_reserves_owned_service_and_waits(tmp_path, monkeypatch):
    import json

    states = iter([False, False, True])
    monkeypatch.setattr(launcher, "ready", lambda: next(states))
    monkeypatch.setattr(
        launcher,
        "identity",
        lambda pid: "today python -m marketmind_orchestrator.launcher supervise",
    )

    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def connect_ex(self, address):
            assert address == ("127.0.0.1", 8765)
            return 1

    import socket

    monkeypatch.setattr(socket, "socket", Socket)
    calls = []

    class Child:
        pid = 321

    def spawn(argv, **kwargs):
        calls.append(argv)
        assert kwargs["start_new_session"] is True
        return Child()

    monkeypatch.setattr(launcher.subprocess, "Popen", spawn)
    monkeypatch.setattr(launcher.time, "sleep", lambda seconds: None)
    launcher.control(tmp_path, "start", open_browser=False)
    assert len(calls) == 1
    assert (
        json.loads((tmp_path / ".state/launcher/service.json").read_text())["pid"]
        == 321
    )


def test_stop_signals_only_matching_owner(tmp_path, monkeypatch):
    import json

    runtime = tmp_path / ".state/launcher"
    runtime.mkdir(parents=True)
    stamp = "today python -m marketmind_orchestrator.launcher supervise"
    (runtime / "service.json").write_text(json.dumps({"pid": 321, "identity": stamp}))
    states = iter([stamp, None, None])
    monkeypatch.setattr(launcher, "identity", lambda pid: next(states))
    signals = []
    monkeypatch.setattr(
        launcher.os, "kill", lambda pid, sig: signals.append((pid, sig))
    )
    launcher.control(tmp_path, "stop")
    assert signals == [(321, launcher.signal.SIGTERM)]


def test_identity_survives_macos_interpreter_path_rewrite(monkeypatch):
    from types import SimpleNamespace

    stamps = iter(
        [
            "Tue Oct  6 23:41:16 2026 /repo/.venv/bin/python -m marketmind_orchestrator.launcher supervise",
            "Tue Oct  6 23:41:16 2026 /Library/Python.app/Contents/MacOS/Python -m marketmind_orchestrator.launcher supervise",
        ]
    )
    monkeypatch.setattr(
        launcher.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=0, stdout=next(stamps)),
    )
    assert launcher.identity(123) == launcher.identity(123)
