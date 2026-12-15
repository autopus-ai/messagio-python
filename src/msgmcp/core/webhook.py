"""Receiver-side verification of a webhook delivery (head 106).

The signed content is ``<Msgmcp-Timestamp>.<raw body>``, HMAC-SHA256 keyed by the UTF-8 bytes of
the whole ``whsec_`` secret. ``Msgmcp-Signature`` may carry several comma-separated
``v1=<lowercase hex>`` entries; any matching v1 entry is accepted and other schemes are skipped.

Everything that arrived with the request is untrusted, so a missing, oversized or malformed
header, a stale or future timestamp and a mismatch all answer ``False`` and never raise. Only the
caller's own misuse (a malformed secret, a non-bytes payload, a negative tolerance, or both
header forms at once) raises ValidationError, so a mis-copied secret surfaces as a defect.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import time as _time
from datetime import datetime
from typing import Any, Mapping, Optional, Union

from .validate import require

DEFAULT_TOLERANCE = 300
_SECRET = re.compile(r"whsec_[A-Za-z0-9_-]{43}")
_TIMESTAMP = re.compile(r"[0-9]{1,12}")
_ENTRY = re.compile(r"v1=([0-9a-f]{64})")
_MAXIMUM_HEADER = 2048


def _header(headers: Mapping[str, Any], name: str) -> Any:
    for key, value in headers.items():
        if isinstance(key, str) and key.lower() == name:
            return value
    return None


def verify_webhook_signature(payload: Union[bytes, bytearray, str], secret: str, *,
                             signature: Optional[str] = None, timestamp: Optional[str] = None,
                             headers: Optional[Mapping[str, Any]] = None,
                             tolerance_seconds: int = DEFAULT_TOLERANCE,
                             now: Optional[Union[datetime, float, int]] = None) -> bool:
    """True when one v1 entry matches and the timestamp is within the tolerance window.

    Pass the raw body exactly as received (bytes, or text signed as its UTF-8 bytes), never a
    re-serialisation of parsed JSON. Headers are matched case-insensitively.
    """
    require(isinstance(secret, str) and _SECRET.fullmatch(secret) is not None)
    require(isinstance(payload, (bytes, bytearray, str)))
    require(isinstance(tolerance_seconds, int) and not isinstance(tolerance_seconds, bool) and tolerance_seconds >= 0)
    if headers is not None:
        require(signature is None and timestamp is None and hasattr(headers, "items"))
        signature = _header(headers, "msgmcp-signature")
        timestamp = _header(headers, "msgmcp-timestamp")
    if now is None:
        current = int(_time.time())
    elif isinstance(now, datetime):
        require(now.tzinfo is not None)
        current = int(now.timestamp())
    else:
        require(isinstance(now, (int, float)) and not isinstance(now, bool))
        current = int(now)

    if not isinstance(timestamp, str) or _TIMESTAMP.fullmatch(timestamp) is None:
        return False
    if not isinstance(signature, str) or len(signature) > _MAXIMUM_HEADER:
        return False
    candidates = []
    for entry in signature.split(","):
        match = _ENTRY.fullmatch(entry.strip())
        if match:
            candidates.append(bytes.fromhex(match.group(1)))
    if not candidates:
        return False
    body = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    expected = hmac.new(secret.encode("utf-8"), timestamp.encode("ascii") + b"." + body, hashlib.sha256).digest()
    # Every candidate is compared in constant time, and the signature is checked even for a
    # stale delivery, so timing does not reveal which check refused it.
    matched = False
    for candidate in candidates:
        matched |= hmac.compare_digest(candidate, expected)
    return matched and abs(current - int(timestamp)) <= tolerance_seconds
