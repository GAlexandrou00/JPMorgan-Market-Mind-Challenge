"""Official public-client SIWC flow, documented 2026-10-05.

https://developers.openai.com/siwc/token-sharing-open-source/sign-in
https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions
"""

import asyncio
import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode, urlparse
from uuid import uuid4
import httpx2 as httpx
import jwt
from .credentials import SystemCredentialStore
from .plan_usage import PlanFailure, FailureKind, classify

ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
TERMINAL_REFRESH = {
    "invalid_grant",
    "invalid_refresh_token",
    "token_expired",
    "refresh_token_expired",
    "refresh_token_invalidated",
    "refresh_token_reused",
}


class OAuthService:
    def __init__(self, store, *, credentials=None, http=None, identity_verifier=None):
        self.store = store
        self.credentials = (
            credentials if credentials is not None else SystemCredentialStore()
        )
        self.http = http or httpx.AsyncClient(
            timeout=20, follow_redirects=False, trust_env=False
        )
        self.identity_verifier = identity_verifier or self._verify
        self.pending = {}
        self.lock = asyncio.Lock()
        self.store.put_if_absent("host_id", "urn:uuid:" + str(uuid4()))

    @property
    def account(self):
        return self.store.get("account")

    async def discovery(self):
        try:
            response = await self.http.get(ISSUER + "/.well-known/openid-configuration")
        except httpx.TransportError:
            raise PlanFailure(FailureKind.TRANSIENT_NETWORK_ERROR) from None
        if response.status_code != 200:
            raise classify(status=response.status_code)
        data = response.json()
        if data.get("issuer") != ISSUER:
            raise ValueError("Unexpected identity issuer")
        for name in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            url = urlparse(data[name])
            if url.scheme != "https" or url.netloc != "auth.openai.com":
                raise ValueError("Unexpected OAuth endpoint")
        return data

    async def begin(self, redirect_uri, *, enable_plan=False, new_account=False):
        uri = urlparse(redirect_uri)
        if (
            uri.scheme != "http"
            or uri.hostname != "127.0.0.1"
            or uri.path != "/auth/callback"
            or not uri.port
            or uri.query
            or uri.fragment
            or uri.username
        ):
            raise ValueError(
                "An exact 127.0.0.1 loopback /auth/callback URI is required"
            )
        self.credentials._backend() if isinstance(
            self.credentials, SystemCredentialStore
        ) else None
        config = await self.discovery()
        account = None if new_account else self.account
        registration = self.store.get("registration")
        client_id = (
            account["client_id"]
            if account
            else (registration or {}).get("client_id", "dynamic_agent_client")
        )
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        self.pending = {
            state: dict(
                nonce=nonce,
                verifier=verifier,
                redirect_uri=redirect_uri,
                client_id=client_id,
                account=account,
                expires=time.time() + 600,
            )
        }
        params = dict(
            client_id=client_id,
            ext_agent_host_id=self.store.get("host_id"),
            response_type="code",
            redirect_uri=redirect_uri,
            scope=SCOPES,
            resource=RESOURCE,
            state=state,
            nonce=nonce,
            code_challenge_method="S256",
            code_challenge=base64.urlsafe_b64encode(
                hashlib.sha256(verifier.encode()).digest()
            )
            .decode()
            .rstrip("="),
        )
        if client_id == "dynamic_agent_client":
            params["agent_name_hint"] = "MarketMind Orchestrator"
        if enable_plan:
            params["prompt"] = "consent"  # force_reconsent rollout not assumed.
        return config["authorization_endpoint"] + "?" + urlencode(params)

    async def _verify(self, token, client_id, nonce):
        config = await self.discovery()
        response = await self.http.get(config["jwks_uri"])
        response.raise_for_status()
        header = jwt.get_unverified_header(token)
        if header.get("alg") not in {"RS256", "ES256"}:
            raise ValueError("Unsupported ID-token signing algorithm")
        keys = [k for k in response.json()["keys"] if k.get("kid") == header.get("kid")]
        if len(keys) != 1:
            raise ValueError("Unknown identity signing key")
        key = jwt.PyJWK.from_dict(keys[0], algorithm=header["alg"]).key
        claims = jwt.decode(
            token,
            key,
            algorithms=[header["alg"]],
            issuer=ISSUER,
            audience=client_id,
            leeway=5,
            options={"require": ["sub", "exp", "iat", "nonce"]},
        )
        if (
            not isinstance(claims["sub"], str)
            or not claims["sub"]
            or not secrets.compare_digest(claims["nonce"], nonce)
        ):
            raise ValueError("Identity/nonce validation failed")
        return claims

    async def _token(self, data):
        config = await self.discovery()
        try:
            response = await self.http.post(config["token_endpoint"], data=data)
        except httpx.TransportError:
            raise PlanFailure(FailureKind.TRANSIENT_NETWORK_ERROR) from None
        if response.status_code != 200:
            try:
                code = response.json().get("error")
            except ValueError:
                code = None
            if not isinstance(code, str):
                code = None
            if code in TERMINAL_REFRESH:
                raise PlanFailure(
                    FailureKind.AUTH_RECONNECT_REQUIRED,
                    code=code,
                    status=response.status_code,
                )
            raise classify(
                code, response.status_code, response.headers.get("x-request-id")
            )
        return response.json()

    def _bundle(self, data, old=None):
        # A refreshed scope may be omitted to retain the original grant.
        scopes = data.get("scope", " ".join((old or {}).get("scopes", []))).split()
        if (
            data.get("token_type", "").lower() != "bearer"
            or not data.get("access_token")
            or not data.get("refresh_token")
            or float(data.get("expires_in", 0)) <= 0
        ):
            raise ValueError("Incomplete token response")
        return dict(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            id_token=data.get("id_token", (old or {}).get("id_token")),
            scopes=scopes,
            expires_at=time.time() + float(data["expires_in"]),
            earliest_refresh_at=data.get("earliest_refresh_at"),
        )

    async def callback(self, params):
        async with self.lock:
            state = params.get("state", "")
            attempt = self.pending.pop(
                state, None
            )  # Single use, including denied/invalid callbacks.
            if not attempt or attempt["expires"] < time.time():
                raise ValueError("Invalid or expired OAuth state")
            if params.get("error"):
                raise PlanFailure(FailureKind.PLAN_PERMISSION_MISSING)
            issued = params.get("client_id") or attempt["client_id"]
            if (
                not issued
                or issued == "dynamic_agent_client"
                or attempt["client_id"] != "dynamic_agent_client"
                and issued != attempt["client_id"]
            ):
                raise ValueError("Invalid issued OAuth client ID")
            if not params.get("code"):
                raise ValueError("Missing authorization code")
            # Retain issued registration even if a code expires before exchange.
            self.store.put("registration", {"client_id": issued})
            data = await self._token(
                dict(
                    grant_type="authorization_code",
                    client_id=issued,
                    code=params["code"],
                    code_verifier=attempt["verifier"],
                    redirect_uri=attempt["redirect_uri"],
                    resource=RESOURCE,
                )
            )
            claims = await self.identity_verifier(
                data["id_token"], issued, attempt["nonce"]
            )
            if attempt["account"] and claims["sub"] != attempt["account"]["subject"]:
                raise ValueError("Returning account identity changed")
            bundle = self._bundle(data)
            account = dict(
                client_id=issued,
                subject=claims["sub"],
                email=claims.get("email", ""),
                scopes=bundle["scopes"],
                expires_at=bundle["expires_at"],
                connected=True,
            )
            account_key = hashlib.sha256(
                (ISSUER + "\0" + issued + "\0" + claims["sub"]).encode()
            ).hexdigest()
            self.credentials.put(account_key, bundle)
            account["credential_id"] = account_key
            self.store.put("account", account)
            return account

    async def access_token(self):
        async with self.lock:
            account = self.account
            if not account or not account.get("connected"):
                raise PlanFailure(FailureKind.AUTH_RECONNECT_REQUIRED)
            bundle = self.credentials.get(account["credential_id"])
            if not bundle:
                raise PlanFailure(FailureKind.AUTH_RECONNECT_REQUIRED)
            if "chatgpt.tokens.use.direct" not in bundle["scopes"]:
                raise PlanFailure(FailureKind.PLAN_PERMISSION_MISSING)
            if time.time() >= bundle["expires_at"] - 60:
                try:
                    data = await self._token(
                        dict(
                            grant_type="refresh_token",
                            client_id=account["client_id"],
                            refresh_token=bundle["refresh_token"],
                            resource=RESOURCE,
                        )
                    )
                except PlanFailure as failure:
                    if failure.code in TERMINAL_REFRESH:
                        self.credentials.delete(account["credential_id"])
                        self.store.put("account", account | {"connected": False})
                    raise
                replacement = self._bundle(data, bundle)
                self.credentials.put(account["credential_id"], replacement)
                self.store.put(
                    "account",
                    account
                    | {
                        "scopes": replacement["scopes"],
                        "expires_at": replacement["expires_at"],
                    },
                )
                bundle = replacement
            if "chatgpt.tokens.use.direct" not in bundle["scopes"]:
                raise PlanFailure(FailureKind.PLAN_PERMISSION_MISSING)
            return bundle["access_token"]

    async def sign_out(self):
        async with self.lock:
            account = self.account
            if account:
                self.credentials.delete(account["credential_id"])
                self.store.put("account", account | {"connected": False})
            self.pending.clear()
        # Deliberately LOCAL sign-out. Remote revocation is not claimed.
