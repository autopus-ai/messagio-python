"""Local CRM item checks in the contract's x-rejection-precedence order.

An item this client refuses carries exactly the code the server would answer. The shared
vectors under contracts/v1/crm-vectors pin every rule; the server stays authoritative.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence

from . import codec as _json

_EVENT_NAME = re.compile(r"[a-z][a-z0-9_.:]{0,63}")
_DIGITS = re.compile(r"[0-9]{6}")
_EVENT_ID = re.compile(r"[!-~]{1,128}")
_ANONYMOUS_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
USER_ID = re.compile(r"[^\x00-\x1f\x7f]{1,128}")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,3})?Z")
_PROPERTY_KEY = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
_TRAIT_KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
_PII = re.compile(r"(\A|[_.:-])(phone|mobile|tel|email|mail|rrn|jumin|ssn|card|password|passwd)([_.:-]|\Z)",
                  re.IGNORECASE)
_RESERVED = frozenset(("email", "name", "external_id"))
_KEYS = {
    "track": frozenset(("type", "event_id", "event", "anonymous_id", "user_id", "timestamp", "properties", "context")),
    "identify": frozenset(("type", "event_id", "anonymous_id", "user_id", "timestamp", "traits", "consent", "context")),
}
_CONTEXT = {"library": ("name", "version"), "app": ("id", "version", "build"), "os": ("name", "version")}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def json_bytes(value: Any) -> int:
    return len(_json.write_bytes(value))


def is_valid_event_name(name: Any) -> bool:
    return isinstance(name, str) and _EVENT_NAME.fullmatch(name) is not None and _DIGITS.search(name) is None


def pii_hint(key: str) -> bool:
    """Advice for a caller's own lint: the key looks like personal data. Nothing blocks on it."""
    return _PII.search(key) is not None


def _scalar(value: Any) -> bool:
    return value is None or isinstance(value, (bool, str)) or _json.finite_number(value)


def _property(value: Any, depth: int) -> bool:
    # Depth counts the properties object as 1 and each nested container as one more level.
    if isinstance(value, str):
        return len(value.encode("utf-8", "surrogatepass")) <= 1024
    if _scalar(value):
        return True
    if depth >= 2:
        return False
    if isinstance(value, (list, tuple)):
        return len(value) <= 64 and all(_property(item, depth + 1) for item in value)
    return isinstance(value, dict) and _object(value, depth + 1)


def _object(value: Dict[Any, Any], depth: int) -> bool:
    return len(value) <= 64 and all(
        isinstance(key, str) and _PROPERTY_KEY.fullmatch(key) is not None and _property(item, depth)
        for key, item in value.items())


def _properties(value: Any) -> Optional[str]:
    if not isinstance(value, dict) or not _object(value, 1):
        return "properties_invalid"
    return "properties_too_large" if json_bytes(value) > 8192 else None


def _traits(value: Any, secret: bool) -> Optional[str]:
    # A secret key's identify may carry traits.email (a non-empty string, or null to remove the
    # address) where the email channel runs; a publishable key's is reserved
    # (x-semantics.email_trait).
    if not isinstance(value, dict) or len(value) > 100:
        return "traits_invalid"
    for key, item in value.items():
        if not isinstance(key, str) or _TRAIT_KEY.fullmatch(key) is None or not _scalar(item):
            return "traits_invalid"
        if isinstance(item, str) and len(item) > 256:
            return "traits_invalid"
    email = value.get("email")
    if secret and email is not None and (not isinstance(email, str) or email == ""):
        return "traits_invalid"
    reserved = any(key in _RESERVED and not (secret and key == "email") for key in value)
    return "trait_reserved" if reserved else None


def _consent(value: Any) -> Optional[str]:
    if not isinstance(value, dict) or not value:
        return "consent_invalid"
    for key, item in value.items():
        if key not in ("analytics", "marketing") or item not in ("GRANTED", "DENIED"):
            return "consent_invalid"
    return None


def _short(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 64


def _context(value: Any) -> Optional[str]:
    if not isinstance(value, dict):
        return "context_invalid"
    for key, item in value.items():
        if key in ("locale", "timezone"):
            if not _short(item):
                return "context_invalid"
            continue
        fields = _CONTEXT.get(key) if isinstance(key, str) else None
        if fields is None or not isinstance(item, dict):
            return "context_invalid"
        if not all(field in fields and _short(entry) for field, entry in item.items()):
            return "context_invalid"
        if key == "library" and not (item.get("name") and item.get("version")):
            return "context_invalid"
    return "context_too_large" if json_bytes(value) > 1024 else None


def parse_instant(value: str) -> datetime:
    head = value[:-1]
    if "." in head:
        base, fraction = head.split(".")
        head = base + "." + (fraction + "000")[:3] + "000"
    return datetime.fromisoformat(head + "+00:00")


def _timestamp(value: Any) -> bool:
    if not isinstance(value, str) or TIMESTAMP.fullmatch(value) is None:
        return False
    try:
        parse_instant(value)
        return True
    except ValueError:
        return False


def validate_crm_item(item: Any, mode: str = "secret", identity_token: bool = False) -> Optional[str]:
    """The first refusal in precedence order, or None. ``mode`` is "secret" or "client"."""
    if not isinstance(item, dict) or not isinstance(item.get("type"), str) or item["type"] not in _KEYS:
        return "item_invalid"
    if any(key not in _KEYS[item["type"]] for key in item):
        return "item_invalid"
    event_id = item.get("event_id")
    if not isinstance(event_id, str) or _EVENT_ID.fullmatch(event_id) is None:
        return "invalid_event_id"
    if not _timestamp(item.get("timestamp")):
        return "invalid_timestamp"
    anonymous, user = "anonymous_id" in item, "user_id" in item
    if anonymous and not (isinstance(item["anonymous_id"], str) and _ANONYMOUS_ID.fullmatch(item["anonymous_id"])):
        return "invalid_anonymous_id"
    if user and not (isinstance(item["user_id"], str) and USER_ID.fullmatch(item["user_id"])):
        return "invalid_user_id"
    if not anonymous and not user:
        return "identity_missing"
    if item["type"] == "track":
        checks = [lambda: None if is_valid_event_name(item.get("event")) else "invalid_event_name",
                  lambda: _properties(item["properties"]) if "properties" in item else None]
    else:
        checks = [lambda: _traits(item["traits"], mode != "client") if "traits" in item else None,
                  lambda: _consent(item["consent"]) if "consent" in item else None]
    checks.append(lambda: _context(item["context"]) if "context" in item else None)
    for check in checks:
        code = check()
        if code:
            return code
    if mode == "client":
        if (user or "traits" in item) and not identity_token:
            return "identity_token_required"
        consent = item.get("consent")
        if isinstance(consent, dict) and consent.get("marketing") == "GRANTED":
            return "consent_not_allowed"
    return None


def format_instant(at: datetime) -> str:
    at = at.astimezone(timezone.utc)
    return at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{at.microsecond // 1000:03d}Z"


def _millis(value: str) -> int:
    return (parse_instant(value) - _EPOCH) // timedelta(milliseconds=1)


def adjust_crm_clock(received_at: str, sent_at: Optional[str], timestamp: str) -> Dict[str, Any]:
    """The server's skew correction and time window for one item timestamp."""
    received, occurred, adjusted = _millis(received_at), _millis(timestamp), False
    if sent_at:
        offset = received - _millis(sent_at)
        if abs(offset) > 60000:
            occurred += offset
            adjusted = True
    instant = lambda ms: format_instant(_EPOCH + timedelta(milliseconds=ms))  # noqa: E731
    if occurred < received - 2592000000:
        return {"outcome": "too_old", "timestamp": None, "clock_adjusted": adjusted}
    if occurred > received + 600000:
        return {"outcome": "clamped", "timestamp": instant(received), "clock_adjusted": True}
    return {"outcome": "accepted", "timestamp": instant(occurred), "clock_adjusted": adjusted}


def split_crm_batch(sizes: Sequence[int], max_items: int, max_bytes: int, overhead: int) -> Dict[str, List[Any]]:
    """Greedy in-order cutting: overhead plus every item plus one comma after the first."""
    chunks: List[List[int]] = []
    oversize: List[int] = []
    current: List[int] = []
    used = overhead
    for index, size in enumerate(sizes):
        if overhead + size > max_bytes:
            oversize.append(index)
            continue
        if len(current) == max_items or used + (size + 1 if current else size) > max_bytes:
            chunks.append(current)
            current, used = [], overhead
        used += size + 1 if current else size
        current.append(index)
    if current:
        chunks.append(current)
    return {"chunks": chunks, "oversize": oversize}
