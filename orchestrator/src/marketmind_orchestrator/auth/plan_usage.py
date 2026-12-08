"""Stable error categories and a durable global admission gate."""

from enum import StrEnum
import time


class FailureKind(StrEnum):
    USAGE_LIMIT_REACHED = "USAGE_LIMIT_REACHED"
    USAGE_AVAILABILITY_TEMPORARY = "USAGE_AVAILABILITY_TEMPORARY"
    PLAN_PERMISSION_MISSING = "PLAN_PERMISSION_MISSING"
    USER_NOT_ELIGIBLE = "USER_NOT_ELIGIBLE"
    AUTH_RECONNECT_REQUIRED = "AUTH_RECONNECT_REQUIRED"
    UNSUPPORTED_PLAN_CAPABILITY = "UNSUPPORTED_PLAN_CAPABILITY"
    TRANSIENT_NETWORK_ERROR = "TRANSIENT_NETWORK_ERROR"
    MODEL_ERROR = "MODEL_ERROR"
    INTERRUPTED = "INTERRUPTED"


class PlanFailure(RuntimeError):
    def __init__(self, kind, *, code=None, status=None, request_id=None, param=None):
        self.kind = FailureKind(kind)
        self.code, self.status, self.request_id, self.param = (
            code,
            status,
            request_id,
            param,
        )
        super().__init__(
            self.kind.value
            + (f" ({param})" if isinstance(param, str) and param.isidentifier() else "")
        )


CODES = {
    "subscription_sharing_usage_limit_exceeded": FailureKind.USAGE_LIMIT_REACHED,
    "subscription_sharing_usage_unavailable": FailureKind.USAGE_AVAILABILITY_TEMPORARY,
    "subscription_sharing_user_unavailable": FailureKind.USAGE_AVAILABILITY_TEMPORARY,
    "subscription_sharing_user_not_eligible": FailureKind.USER_NOT_ELIGIBLE,
    "subscription_sharing_unsupported_capability": FailureKind.UNSUPPORTED_PLAN_CAPABILITY,
    "subscription_sharing_route_not_supported": FailureKind.UNSUPPORTED_PLAN_CAPABILITY,
    "chatpass_v2_scope_not_authorized": FailureKind.PLAN_PERMISSION_MISSING,
    "chatpass_v2_invalid_authorization_context": FailureKind.PLAN_PERMISSION_MISSING,
    "subscription_sharing_invalid_user": FailureKind.AUTH_RECONNECT_REQUIRED,
}


def classify(code=None, status=None, request_id=None, param=None):
    kind = CODES.get(code)
    if kind is None:
        kind = (
            FailureKind.AUTH_RECONNECT_REQUIRED
            if status == 401
            else FailureKind.PLAN_PERMISSION_MISSING
            if status == 403
            else FailureKind.USAGE_AVAILABILITY_TEMPORARY
            if status == 503
            else FailureKind.MODEL_ERROR
        )
    return PlanFailure(
        kind, code=code, status=status, request_id=request_id, param=param
    )


class PlanUsageGate:
    def __init__(self, store):
        self.store = store

    @property
    def state(self):
        return self.store.get("plan_gate") or {"state": "AVAILABLE"}

    def check(self):
        state = self.state
        if state["state"] == "PAUSED_USAGE_LIMIT":
            raise PlanFailure(FailureKind.USAGE_LIMIT_REACHED)
        if state["state"] == "PAUSED_TEMPORARY" and time.time() < state["retry_after"]:
            raise PlanFailure(FailureKind.USAGE_AVAILABILITY_TEMPORARY)

    def fail(self, failure):
        if failure.kind == FailureKind.USAGE_LIMIT_REACHED:
            self.store.put("plan_gate", {"state": "PAUSED_USAGE_LIMIT"})
        elif failure.kind in {
            FailureKind.USAGE_AVAILABILITY_TEMPORARY,
            FailureKind.TRANSIENT_NETWORK_ERROR,
        }:
            # No scheduler or automatic inference retry. A subsequent request
            # may be admitted after this bounded infrastructure cooldown.
            self.store.put(
                "plan_gate",
                {"state": "PAUSED_TEMPORARY", "retry_after": time.time() + 15},
            )

    def allow_manual_probe(self):
        self.store.put("plan_gate", {"state": "AVAILABLE"})
