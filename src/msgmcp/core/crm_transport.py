"""One ingest POST with the contract's opt-in retry rule.

The listener answers a 200 ingest_result or the nested {"error":{"code","message"}} envelope;
only a code from the contract's errors table is surfaced and the message is dropped because it
may echo request content. A rejection index outside the request it answers is a ProtocolError.
"""

from __future__ import annotations

import re
from typing import Any, Callable, List, Optional, Tuple

from . import codec as _json
from .transport import Transport
from .errors import HttpError, MsgmcpError, NetworkError, ProtocolError

ERROR_CODES = frozenset(
    "validation_failed invalid_json invalid_event_name invalid_event_id invalid_anonymous_id invalid_user_id "
    "invalid_timestamp identity_missing properties_invalid properties_too_large traits_invalid trait_reserved "
    "consent_invalid context_invalid context_too_large item_invalid too_old attribute_unregistered "
    "attribute_limit_reached event_name_blocked event_name_limit_reached event_name_unregistered unauthorized "
    "identity_token_invalid forbidden origin_not_allowed app_id_not_allowed identity_token_required "
    "consent_not_allowed consent_wording_required not_found method_not_allowed event_id_conflict crm_identity_conflict profile_erasing "
    "phone_unlink_denied_consent payload_too_large batch_too_large unsupported_media_type rate_limited crm_quota_exceeded profile_cap_reached "
    "internal_error crm_unavailable".split())
REJECTION_CODES = frozenset(
    "item_invalid invalid_event_id invalid_timestamp invalid_anonymous_id invalid_user_id identity_missing "
    "invalid_event_name properties_invalid properties_too_large traits_invalid trait_reserved consent_invalid "
    "context_invalid context_too_large identity_token_required consent_not_allowed consent_wording_required too_old event_id_conflict "
    "dropped_consent attribute_unregistered attribute_limit_reached event_name_blocked event_name_limit_reached "
    "event_name_unregistered crm_identity_conflict profile_erasing profile_cap_reached "
    "phone_unlink_denied_consent".split())
_JSON_TYPE = re.compile(r"application/json(?:\s*;.*)?", re.IGNORECASE)
_RETRY_AFTER = re.compile(r"[0-9]{1,6}")
MAX_DELAY = 60.0

Result = Tuple[int, int, List[Tuple[int, str]]]


def backoff(attempt: int, random: float, retry_after: float = 0.0) -> float:
    """Seconds to wait: min(60, 2^attempt) with equal jitter, at least Retry-After, capped at 60."""
    delay = min(MAX_DELAY, float(2 ** min(attempt, 16)))
    return min(MAX_DELAY, max(delay / 2 + random * delay / 2, retry_after))


def _count(value: Any, maximum: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= maximum:
        raise ProtocolError()
    return value


def _exact(value: Any, keys: Tuple[str, ...]) -> bool:
    """An object carrying every named member; members it does not name are tolerated."""
    return isinstance(value, dict) and all(key in value for key in keys)


def error_code(body: Any) -> Optional[str]:
    inner = body.get("error") if _exact(body, ("error",)) else None
    if _exact(inner, ("code", "message")) and isinstance(inner["message"], str) and inner["code"] in ERROR_CODES:
        return inner["code"]
    return None


def ingest_result(body: Any, items: int) -> Result:
    if not _exact(body, ("accepted", "duplicate", "rejected")) or not isinstance(body["rejected"], list):
        raise ProtocolError()
    accepted, duplicate = _count(body["accepted"], items), _count(body["duplicate"], items)
    if len(body["rejected"]) > items:
        raise ProtocolError()
    rows = []
    for row in body["rejected"]:
        if not _exact(row, ("index", "code")) or row["code"] not in REJECTION_CODES:
            raise ProtocolError()
        rows.append((_count(row["index"], items - 1), row["code"]))
    if accepted + duplicate + len(rows) > items:
        raise ProtocolError()
    return accepted, duplicate, rows


class IngestTransport:
    def __init__(self, base: str, key: str, http: Transport, max_retries: int,
                 sleep: Callable[[float], None], random: Callable[[], float]) -> None:
        self._base, self._key, self._http = base, key, http
        self._max_retries, self._sleep, self._random = max_retries, sleep, random

    def _attempt(self, path: str, body: bytes) -> Tuple[Optional[int], Any, float]:
        try:
            response = self._http.request(self._base + path, "POST", body)
        except NetworkError:
            return None, None, 0.0
        header = response.headers.get("retry-after", "")
        retry_after = float(header) if _RETRY_AFTER.fullmatch(header) else 0.0
        try:
            if not _JSON_TYPE.fullmatch(response.headers.get("content-type", "")):
                raise ProtocolError()
            if self._key.encode("utf-8") in response.body:
                raise ProtocolError()
            return response.status, _json.parse(response.body), retry_after
        except MsgmcpError:
            # An intermediary's 429 or 5xx often carries an HTML page; it is still retryable.
            if response.status == 429 or response.status >= 500:
                return response.status, None, retry_after
            raise

    def post(self, path: str, body: Callable[[], bytes], items: int) -> Result:
        """Sends one body; the builder runs per attempt so sent_at states that attempt's moment."""
        attempt = 0
        while True:
            status, value, retry_after = self._attempt(path, body())
            if status == 200:
                return ingest_result(value, items)
            code = error_code(value) if value is not None else None
            # A 429 profile_cap_reached is that item's rejection, not back-pressure.
            retryable = status is None or (status == 429 and code != "profile_cap_reached") or status >= 500
            if not retryable or attempt >= self._max_retries:
                if status is None:
                    raise NetworkError()
                raise HttpError(status, code)
            self._sleep(backoff(attempt, self._random(), retry_after))
            attempt += 1
