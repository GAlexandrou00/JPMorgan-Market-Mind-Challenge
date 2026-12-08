"""Tokens are held by the OS credential store, never application databases."""

import json
from typing import Protocol


class CredentialStore(Protocol):
    def get(self, account: str) -> dict | None: ...
    def put(self, account: str, credentials: dict) -> None: ...
    def delete(self, account: str) -> None: ...


class MemoryCredentialStore:
    """Explicit test dependency; never selected by production automatically."""

    def __init__(self):
        self.records = {}

    def get(self, account):
        return (
            json.loads(json.dumps(self.records[account]))
            if account in self.records
            else None
        )

    def put(self, account, credentials):
        self.records[account] = json.loads(json.dumps(credentials))

    def delete(self, account):
        self.records.pop(account, None)


class SystemCredentialStore:
    SERVICE = "MarketMind Orchestrator ChatGPT"

    def _backend(self):
        import keyring

        # Whitelist secure OS implementations. Fail closed on plaintext and
        # third-party/chainer backends, even if their priority is positive.
        backend = keyring.get_keyring()
        if type(backend).__module__ not in {
            "keyring.backends.macOS",
            "keyring.backends.Windows",
            "keyring.backends.SecretService",
        }:
            raise RuntimeError(
                "A secure OS credential backend is required. Configure Keychain/keyring."
            )
        return backend

    def get(self, account):
        value = self._backend().get_password(self.SERVICE, account)
        return json.loads(value) if value else None

    def put(self, account, credentials):
        self._backend().set_password(self.SERVICE, account, json.dumps(credentials))

    def delete(self, account):
        backend = self._backend()
        if backend.get_password(self.SERVICE, account) is not None:
            backend.delete_password(self.SERVICE, account)


class ProtectedFileCredentialStore:
    """Explicit self-hosted single-registration backend. Never prints/export tokens.

    Operator securely provisions {account: public metadata, credentials: token
    bundle}. Parent is owned mode 0700; regular file is owned mode 0600. VM host
    identity remains in local OAuth metadata and is not imported from this file.
    """

    def __init__(self, path):
        from pathlib import Path

        self.path = Path(path).expanduser().absolute()
        self._read()

    def _read(self):
        import os, stat

        if self.path.is_symlink() or self.path.parent.is_symlink():
            raise RuntimeError("Protected credentials cannot use symlinks")
        parent = self.path.parent.stat()
        if parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) != 0o700:
            raise RuntimeError("Credential directory must be service-owned mode 0700")
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            st = os.fstat(fd)
            if (
                not stat.S_ISREG(st.st_mode)
                or st.st_uid != os.getuid()
                or stat.S_IMODE(st.st_mode) != 0o600
                or st.st_nlink != 1
                or st.st_size > 64000
            ):
                raise RuntimeError(
                    "Credential file must be service-owned regular mode 0600"
                )
            with os.fdopen(fd, "r") as stream:
                fd = None
                record = json.load(stream)
            if (
                set(record) != {"account", "credentials"}
                or not record["account"].get("credential_id")
                or not record["account"].get("client_id")
            ):
                raise RuntimeError("Incomplete protected registration")
            return record
        finally:
            if fd is not None:
                os.close(fd)

    def metadata(self):
        allowed = {
            "client_id",
            "subject",
            "email",
            "scopes",
            "expires_at",
            "connected",
            "credential_id",
        }
        account = self._read()["account"]
        if set(account) - allowed:
            raise RuntimeError("Invalid registration metadata")
        return dict(account)

    def get(self, account):
        record = self._read()
        return (
            record["credentials"]
            if record["account"]["credential_id"] == account
            else None
        )

    def put(self, account, credentials):
        import os, tempfile

        record = self._read()
        if record["account"]["credential_id"] != account:
            raise RuntimeError("Protected file belongs to another registration")
        record["credentials"] = credentials
        fd, temp = tempfile.mkstemp(dir=self.path.parent, prefix=".credential-")
        try:
            with os.fdopen(fd, "w") as stream:
                os.fchmod(stream.fileno(), 0o600)
                json.dump(record, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)

    def delete(self, account):
        record = self._read()
        if record["account"]["credential_id"] == account:
            self.put(account, {})
