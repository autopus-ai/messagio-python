"""Typed, sanitized failures.

An error never carries the API key, a URL, request data, upstream prose or the original
exception: only a closed kind, the HTTP status, a declared refusal code and, when the server
stated one, its request id. A network failure after a mutation may have an unknown outcome;
reconcile with the persisted idempotency key instead of retrying with a new one.
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional

KINDS = ("validation", "http", "network", "aborted", "protocol")
_IDENT = re.compile(r"[!-~]{1,128}")
_REASON = re.compile(r"[a-z_]{1,32}")

# Codes the P5 and public customer routes declare (mirrors packages/sdk/src/errors.ts).
P5_CODES = frozenset(
    "message_export_limit body_search_not_enabled validation_failed invalid_utf8 body_required "
    "sms_body_too_large message_body_too_large title_too_large type_content_mismatch variable_invalid "
    "variable_missing variable_unused media_invalid unsupported_scope unauthorized authentication_busy "
    "insufficient_scope not_found method_not_allowed idempotency_conflict sender_version_conflict "
    "suppression_version_conflict suppression_release_forbidden sender_not_approved "
    "sender_review_not_approved sender_blocked recipient_suppressed product_not_found rate_not_found "
    "money_overflow quote_expired insufficient_funds not_ready media_contract_unavailable "
    "policy_unavailable billing_busy internal_error rate_limited compliance_overloaded content_blocked "
    "content_held content_hold_failed".split()
)
# The step-up gate's refusals (전송자격인증), which ride the nested envelope with detail fields.
GATE_CODES = frozenset(
    "send_auth_required mfa_required step_up_required identity_verification_required "
    "credential_binding_mismatch unbound_credential_blocked connector_approval_pending "
    "connector_send_blocked post_approval_conflict post_approval_rate_limited send_body_unreadable "
    "send_body_too_large send_sender_required send_body_noncanonical step_up_unavailable".split()
)
# The edge's foreign-access gate answers a flat {"error": "<code>", ...} body.
EDGE_CODES = frozenset(("foreign_access_denied", "foreign_access_unavailable"))


class MsgmcpError(Exception):
    """Base of every SDK failure. ``kind`` is one of KINDS; ``code`` is a bounded token."""

    def __init__(self, kind: str, status: Optional[int] = None, code: Optional[str] = None,
                 request_id: Optional[str] = None) -> None:
        super().__init__(f"msgmcp {kind} error")
        self.kind = kind
        self.status = status
        self.code = code or kind
        self.request_id = request_id
        # The Idempotency-Key the failed call sent (the caller's or a generated one), else None.
        self.idempotency_key: Optional[str] = None
        # How many attempts the call started, on a failure of a generated operation.
        self.attempts: Optional[int] = None

    def __repr__(self) -> str:
        return f"{type(self).__name__}(kind={self.kind!r}, status={self.status!r}, code={self.code!r})"


class ValidationError(MsgmcpError):
    """The caller's input was refused locally; nothing was sent."""

    def __init__(self, code: Optional[str] = None) -> None:
        super().__init__("validation", None, code)


class HttpError(MsgmcpError):
    """The server answered with a refusal status.

    ``envelope`` names the body shape (p1 flat, p2 nested, error_string) when one was recognised
    and ``retry_after`` carries a Retry-After header in whole seconds.
    """

    def __init__(self, status: int, code: Optional[str] = None, request_id: Optional[str] = None) -> None:
        super().__init__("http", status, code or "http_error", request_id)
        self.envelope: Optional[str] = None
        self.retry_after: Optional[int] = None
        # A P1 guidance of retryable false, the one guidance value the client obeys.
        self.no_retry = False


class NetworkError(MsgmcpError):
    """No answer arrived. After a mutation the outcome is unknown; do not mint a new key."""

    def __init__(self) -> None:
        super().__init__("network")


class ProtocolError(MsgmcpError):
    """The answer did not match the declared contract (shape, size, framing or encoding)."""

    def __init__(self, code: Optional[str] = None, status: Optional[int] = None) -> None:
        super().__init__("protocol", status, code)


class RedirectError(ProtocolError):
    """A 3xx answer: redirects are never followed, so nothing else was requested."""

    def __init__(self, status: int) -> None:
        super().__init__("redirect", status)


class ResponseTooLargeError(ProtocolError):
    """The answer exceeded the operation's response byte cap and was abandoned."""

    def __init__(self) -> None:
        super().__init__("response_too_large")


class DecodeError(ProtocolError):
    """The body is not strict JSON of the declared shape (``code``: duplicate_key,
    depth_exceeded, token_limit, invalid_json or shape)."""

    def __init__(self, code: str = "invalid_json") -> None:
        super().__init__(code)


class BodySearchNotEnabledError(HttpError):
    """The workspace has not opted in to message body search; the query itself was valid."""


class SendAuthRequiredError(HttpError):
    """추가인증 is needed before this sender can send; ``reason`` says why."""

    def __init__(self, status: int, reason: Optional[str], sender_id: Optional[str], bulk: bool,
                 request_id: Optional[str] = None) -> None:
        super().__init__(status, "send_auth_required", request_id)
        self.reason = reason
        self.sender_id = sender_id
        self.bulk = bulk


class PostApprovalPendingError(HttpError):
    """A 202 that is a hold, not an acceptance: nothing was sent until an OWNER or ADMIN approves."""

    def __init__(self, approval_id: str, expires_at: str, replayed: bool) -> None:
        super().__init__(202, "post_approval_pending")
        self.approval_id = approval_id
        self.expires_at = expires_at
        self.replayed = replayed


class ForeignAccessDeniedError(HttpError):
    """The edge refused a request from outside the allowed countries."""

    def __init__(self, status: int, reason: Optional[str]) -> None:
        super().__init__(status, "foreign_access_denied")
        self.reason = reason


def _ident(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and _IDENT.fullmatch(value) else None


def pending_approval(status: int, body: Any) -> Optional[PostApprovalPendingError]:
    """A held send's 202 as the typed error, or None when the answer is not a hold."""
    if status != 202 or not isinstance(body, dict) or body.get("status") != "post_approval_pending":
        return None
    approval, expires = body.get("approval_id"), body.get("expires_at")
    if _ident(approval) is None or not isinstance(expires, str) or len(expires) > 64:
        raise ProtocolError()
    return PostApprovalPendingError(approval, expires, body.get("replayed") is True)


_TOKEN = re.compile(r"[a-z][a-z0-9_]{0,63}")


def _known(code: Any, known: Optional[frozenset]) -> bool:
    # known=None (an operation that declares no codes) accepts any bounded code token.
    return isinstance(code, str) and (code in GATE_CODES or (_TOKEN.fullmatch(code) is not None if known is None
                                                             else code in known))


# The flat P1 envelope: code and a non-empty message, plus only these optional members. impact,
# next_action, actor, retryable and retry_after_seconds are the email guidance;
# they only keep the body P1, their values are not kept.
_P1_OPTIONAL = {"field": str, "reason": str, "index": int, "request_id": str, "impact": str, "next_action": str,
                "actor": str, "retryable": bool, "retry_after_seconds": int}


def _p1(body: Any) -> bool:
    """Whether ``body`` is a flat P1 envelope; any other member or a wrong type means it is not."""
    if not isinstance(body, dict) or not isinstance(body.get("code"), str):
        return False
    message = body.get("message")
    if not isinstance(message, str) or not message:
        return False
    for name, value in body.items():
        if name in ("code", "message"):
            continue
        kind = _P1_OPTIONAL.get(name)
        if kind is None or not isinstance(value, kind) or (kind is not bool and isinstance(value, bool)):
            return False
        if kind is int and value < 0:
            return False
    return True


def http_error(status: int, body: Any, known: Optional[frozenset] = P5_CODES) -> HttpError:
    """Maps a refusal body in any envelope the product uses to a typed error."""
    error = _classify(status, body, known)
    if isinstance(body, dict):
        inner = body.get("error")
        error.envelope = "p2" if isinstance(inner, dict) else "error_string" if isinstance(inner, str) else (
            "p1" if _p1(body) else None)
    return error


def refusal(status: int, body: Any, headers: Mapping[str, str], known: Optional[frozenset]) -> HttpError:
    """http_error plus the transport facts: X-Request-Id when the body named none, Retry-After."""
    error = http_error(status, body, known)
    if error.request_id is None:
        error.request_id = _ident(headers.get("x-request-id"))
    after = headers.get("retry-after", "")
    if after.isdigit() and len(after) <= 9:
        error.retry_after = int(after)
    error.no_retry = error.envelope == "p1" and body.get("retryable") is False
    return error


def _classify(status: int, body: Any, known: Optional[frozenset]) -> HttpError:
    if not isinstance(body, dict):
        return HttpError(status)
    inner = body.get("error")
    if isinstance(inner, str) and inner in EDGE_CODES:
        if inner == "foreign_access_denied":
            reason = body.get("reason")
            return ForeignAccessDeniedError(status, reason if isinstance(reason, str) and _REASON.fullmatch(reason) else None)
        return HttpError(status, inner)
    if isinstance(inner, dict):
        code, request_id = inner.get("code"), _ident(inner.get("request_id"))
        if code == "send_auth_required":
            reason = inner.get("reason")
            return SendAuthRequiredError(status, reason if isinstance(reason, str) and _REASON.fullmatch(reason) else None,
                                         _ident(inner.get("sender_id")), inner.get("bulk") is True, request_id)
        if _known(code, known):
            if code == "body_search_not_enabled":
                return BodySearchNotEnabledError(status, code, request_id)
            return HttpError(status, code, request_id)
        return HttpError(status, None, request_id)
    # The flat public envelope: {"code", "message"} plus the optional P1 members only.
    code = body.get("code")
    if _p1(body) and _known(code, known):
        return HttpError(status, code, _ident(body.get("request_id")))
    return HttpError(status)
