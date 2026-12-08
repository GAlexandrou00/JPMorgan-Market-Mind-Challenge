"""Official OAuth shapes and secret-free persistence; all HTTP is mocked."""

import asyncio
import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlparse
import httpx2 as httpx
import pytest
from marketmind_orchestrator.auth.credentials import (
    MemoryCredentialStore,
    SystemCredentialStore,
)
from marketmind_orchestrator.auth.oauth import (
    OAuthService,
    SCOPES,
    ISSUER,
    TERMINAL_REFRESH,
)
from marketmind_orchestrator.auth.plan_usage import (
    FailureKind,
    PlanFailure,
    PlanUsageGate,
    classify,
)
from marketmind_orchestrator.runtime.store import LocalStore


@pytest.fixture
def auth(tmp_path):
    store = LocalStore(tmp_path / "app")
    credentials = MemoryCredentialStore()
    calls = []
    state = {"scope": SCOPES, "refresh_error": None}

    def handle(request):
        calls.append(request)
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(
                200,
                json=dict(
                    issuer=ISSUER,
                    authorization_endpoint=ISSUER + "/api/accounts/authorize",
                    token_endpoint=ISSUER + "/api/accounts/oauth/token",
                    jwks_uri=ISSUER + "/.well-known/jwks.json",
                ),
            )
        if state["refresh_error"]:
            return httpx.Response(
                state.get("status", 400), json={"error": state["refresh_error"]}
            )
        return httpx.Response(
            200,
            json=dict(
                access_token="OAUTH_ACCESS_SECRET",
                refresh_token="ROTATED_REFRESH_SECRET",
                id_token="ID_TOKEN_SECRET",
                token_type="Bearer",
                expires_in=3600,
                scope=state["scope"],
            ),
        )

    async def verify(token, client_id, nonce):
        assert token == "ID_TOKEN_SECRET" and client_id == "oaiapp_fixture" and nonce
        return dict(sub="fixture-sub", email="fixture@example.invalid")

    oauth = OAuthService(
        store,
        credentials=credentials,
        http=httpx.AsyncClient(transport=httpx.MockTransport(handle)),
        identity_verifier=verify,
    )
    return oauth, store, credentials, calls, state


async def sign_in(oauth):
    url = await oauth.begin("http://127.0.0.1:8765/auth/callback")
    query = parse_qs(urlparse(url).query)
    return await oauth.callback(
        dict(state=query["state"][0], code="fixture-code", client_id="oaiapp_fixture")
    )


def test_dynamic_registration_pkce_and_stable_host(auth):
    oauth, store, credentials, calls, state = auth

    async def scenario():
        original = store.get("host_id")
        url = await oauth.begin("http://127.0.0.1:8765/auth/callback")
        query = parse_qs(urlparse(url).query)
        assert query["client_id"] == ["dynamic_agent_client"]
        assert query["agent_name_hint"] == ["MarketMind Orchestrator"]
        attempt = oauth.pending[query["state"][0]]
        challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(attempt["verifier"].encode()).digest()
            )
            .decode()
            .rstrip("=")
        )
        assert challenge == query["code_challenge"][0]
        assert query["nonce"][0] == attempt["nonce"]
        account = await oauth.callback(
            dict(state=query["state"][0], code="code", client_id="oaiapp_fixture")
        )
        body = parse_qs(calls[-1].content.decode())
        assert body["client_id"] == ["oaiapp_fixture"] and body["code_verifier"] == [
            attempt["verifier"]
        ]
        assert body["redirect_uri"] == ["http://127.0.0.1:8765/auth/callback"]
        assert await oauth.access_token() == "OAUTH_ACCESS_SECRET"
        rebuilt = OAuthService(
            LocalStore(store.root),
            credentials=credentials,
            http=oauth.http,
            identity_verifier=oauth.identity_verifier,
        )
        assert rebuilt.store.get("host_id") == original
        assert rebuilt.account == account
        returning = parse_qs(
            urlparse(await rebuilt.begin("http://127.0.0.1:9999/auth/callback")).query
        )
        assert (
            returning["client_id"] == ["oaiapp_fixture"]
            and "agent_name_hint" not in returning
        )

    asyncio.run(scenario())
    raw = store.path.read_bytes()
    for secret in [
        b"OAUTH_ACCESS_SECRET",
        b"ROTATED_REFRESH_SECRET",
        b"ID_TOKEN_SECRET",
    ]:
        assert secret not in raw


@pytest.mark.parametrize(
    "bad", ["state", "missing-client", "wrong-client", "denied", "nonce"]
)
def test_invalid_callback_and_identity_are_rejected(auth, bad):
    oauth, store, credentials, calls, state = auth

    async def scenario():
        q = parse_qs(
            urlparse(await oauth.begin("http://127.0.0.1:8765/auth/callback")).query
        )
        params = dict(state=q["state"][0], code="code", client_id="oaiapp_fixture")
        if bad == "state":
            params["state"] = "wrong"
        if bad == "missing-client":
            params.pop("client_id")
        if bad == "wrong-client":
            oauth.pending[params["state"]]["client_id"] = "oaiapp_selected"
        if bad == "denied":
            params["error"] = "access_denied"
        if bad == "nonce":

            async def verifier(*args):
                raise ValueError("nonce mismatch")

            oauth.identity_verifier = verifier
        with pytest.raises((ValueError, PlanFailure)):
            await oauth.callback(params)
        assert oauth.account is None
        assert not credentials.records

    asyncio.run(scenario())


def test_missing_scope_no_key_fallback(auth, monkeypatch):
    oauth, store, credentials, calls, state = auth
    monkeypatch.setenv("OPENAI_API_KEY", "unused-paid-key")
    state["scope"] = "openid profile email offline_access"

    async def scenario():
        account = await sign_in(oauth)
        assert account["connected"]
        with pytest.raises(PlanFailure) as error:
            await oauth.access_token()
        assert error.value.kind == FailureKind.PLAN_PERMISSION_MISSING
        q = parse_qs(
            urlparse(
                await oauth.begin(
                    "http://127.0.0.1:8765/auth/callback", enable_plan=True
                )
            ).query
        )
        assert q["prompt"] == ["consent"] and q["client_id"] == ["oaiapp_fixture"]

    asyncio.run(scenario())


def test_refresh_rotation_serialized_and_signout_preserves_state(auth):
    oauth, store, credentials, calls, state = auth

    async def scenario():
        await sign_in(oauth)
        account = oauth.account
        bundle = credentials.get(account["credential_id"])
        bundle["expires_at"] = 0
        bundle["refresh_token"] = "OLD_REFRESH_SECRET"
        credentials.put(account["credential_id"], bundle)
        result = await asyncio.gather(*(oauth.access_token() for _ in range(8)))
        assert result == ["OAUTH_ACCESS_SECRET"] * 8
        refresh = [r for r in calls if b"grant_type=refresh_token" in r.content]
        assert len(refresh) == 1
        assert (
            b"OLD_REFRESH_SECRET" in refresh[0].content
            and b"scope=" not in refresh[0].content
        )
        assert (
            credentials.get(account["credential_id"])["refresh_token"]
            == "ROTATED_REFRESH_SECRET"
        )
        store.put("saved-work", {"version": "research-snapshot-v1:fixture"})
        await oauth.sign_out()
        assert not credentials.records and not oauth.account["connected"]
        assert store.get("saved-work")

    asyncio.run(scenario())


@pytest.mark.parametrize("code", sorted(TERMINAL_REFRESH) + ["temporary_error"])
def test_terminal_refresh_distinct_from_transient(auth, code):
    oauth, store, credentials, calls, state = auth

    async def scenario():
        await sign_in(oauth)
        account = oauth.account
        bundle = credentials.get(account["credential_id"])
        bundle["expires_at"] = 0
        credentials.put(account["credential_id"], bundle)
        state["refresh_error"] = code
        state["status"] = 503 if code == "temporary_error" else 400
        with pytest.raises(PlanFailure):
            await oauth.access_token()
        assert bool(credentials.get(account["credential_id"])) == (
            code == "temporary_error"
        )
        assert oauth.account["connected"] == (code == "temporary_error")

    asyncio.run(scenario())


def test_secure_backend_fails_closed(monkeypatch):
    import keyring

    class Plaintext:
        pass

    monkeypatch.setattr(keyring, "get_keyring", lambda: Plaintext())
    with pytest.raises(RuntimeError, match="secure OS"):
        SystemCredentialStore().put("fixture", {})


@pytest.mark.parametrize(
    "code,kind",
    [
        ("subscription_sharing_usage_limit_exceeded", FailureKind.USAGE_LIMIT_REACHED),
        (
            "subscription_sharing_usage_unavailable",
            FailureKind.USAGE_AVAILABILITY_TEMPORARY,
        ),
        ("subscription_sharing_user_not_eligible", FailureKind.USER_NOT_ELIGIBLE),
        (
            "subscription_sharing_unsupported_capability",
            FailureKind.UNSUPPORTED_PLAN_CAPABILITY,
        ),
        ("chatpass_v2_scope_not_authorized", FailureKind.PLAN_PERMISSION_MISSING),
    ],
)
def test_plan_error_classification(code, kind):
    assert classify(code).kind == kind


def test_gate_persists_limit_without_reset_time(tmp_path):
    store = LocalStore(tmp_path / "app")
    gate = PlanUsageGate(store)
    gate.fail(classify("subscription_sharing_usage_limit_exceeded"))
    restored = PlanUsageGate(LocalStore(store.root))
    assert restored.state == {"state": "PAUSED_USAGE_LIMIT"}
    with pytest.raises(PlanFailure):
        restored.check()
    restored.allow_manual_probe()
    restored.check()


@pytest.mark.parametrize(
    "bad", ["nonce", "audience", "issuer", "expired", "signature", None]
)
def test_actual_oidc_signature_and_claim_validation(tmp_path, bad):
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk["kid"] = "fixture-key"

    def handle(request):
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(
                200,
                json=dict(
                    issuer=ISSUER,
                    authorization_endpoint=ISSUER + "/api/accounts/authorize",
                    token_endpoint=ISSUER + "/api/accounts/oauth/token",
                    jwks_uri=ISSUER + "/.well-known/jwks.json",
                ),
            )
        return httpx.Response(200, json={"keys": [jwk]})

    oauth = OAuthService(
        LocalStore(tmp_path / "auth"),
        credentials=MemoryCredentialStore(),
        http=httpx.AsyncClient(transport=httpx.MockTransport(handle)),
    )
    claims = dict(
        iss=ISSUER,
        aud="oaiapp_fixture",
        sub="fixture-sub",
        nonce="expected",
        iat=int(time.time()),
        exp=int(time.time()) + 60,
    )
    if bad == "nonce":
        claims["nonce"] = "wrong"
    if bad == "audience":
        claims["aud"] = "other"
    if bad == "issuer":
        claims["iss"] = "https://other.invalid"
    if bad == "expired":
        claims["exp"] = int(time.time()) - 100
    signing_key = (
        rsa.generate_private_key(public_exponent=65537, key_size=2048)
        if bad == "signature"
        else key
    )
    token = jwt.encode(
        claims, signing_key, algorithm="RS256", headers={"kid": "fixture-key"}
    )
    if bad:
        with pytest.raises((ValueError, jwt.PyJWTError)):
            asyncio.run(oauth._verify(token, "oaiapp_fixture", "expected"))
    else:
        assert (
            asyncio.run(oauth._verify(token, "oaiapp_fixture", "expected"))["sub"]
            == "fixture-sub"
        )


@pytest.mark.parametrize(
    "label,accepted",
    [("Logged in using ChatGPT", True), ("Logged in using an API key", False)],
)
def test_application_codex_auth_must_identify_chatgpt(fake_codex, label, accepted):
    from marketmind_orchestrator.model_implementation.codex_cli import CodexCLI
    from marketmind_orchestrator.model_implementation.errors import ImplementationError

    path = fake_codex(auth_label=label)
    cli = CodexCLI(str(path), require_chatgpt_plan=True)
    if accepted:
        assert cli.preflight() == "codex-cli 0.160.0"
    else:
        with pytest.raises(ImplementationError, match="ChatGPT login"):
            cli.preflight()
