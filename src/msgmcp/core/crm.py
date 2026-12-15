"""CRM event ingest from a customer backend with a secret key (contracts/v1/crm-ingest).

The routes are write-only. Items are checked locally in the contract's precedence order and a
batch is cut into requests within the 500-item and 512 KB caps. Like the rest of this SDK it
does not retry unless asked: ingest deduplicates on event_id, so a caller may opt in to up to
ten retries of 429, 5xx and network failures with the contract's backoff.
"""

from __future__ import annotations

import random as _random
import re
import time as _time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from . import codec as _json
from .crm_transport import IngestTransport
from .defaults_generated import DEFAULT_TIMEOUT
from .validate import require
from .transport import Transport, origin
from .crm_validation import (TIMESTAMP, adjust_crm_clock, format_instant, json_bytes, split_crm_batch,
                             validate_crm_item)
from .errors import MsgmcpError, ValidationError

_SECRET_KEY = re.compile(r"msk_ev_[0-9a-f]{32}\.[A-Za-z0-9_-]{43}")
SINGLE_MAX_BYTES, BATCH_MAX_ITEMS, BATCH_MAX_BYTES, CALL_MAX_ITEMS = 32768, 500, 524288, 10000
_ENVELOPE = json_bytes({"batch": [], "sent_at": "0000-00-00T00:00:00.000Z"})


@dataclass(frozen=True)
class CrmRejection:
    """index points into the caller's own list; dropped_consent is not a failure."""

    index: int
    code: str


@dataclass(frozen=True)
class CrmSingleResult:
    accepted: int
    duplicate: int
    rejected: Tuple[CrmRejection, ...]
    event_id: str


@dataclass(frozen=True)
class CrmBatchResult:
    """unsent lists caller indexes never delivered because a request failed; error is that failure."""

    accepted: int
    duplicate: int
    rejected: Tuple[CrmRejection, ...]
    event_ids: Tuple[str, ...]
    unsent: Tuple[int, ...]
    error: Optional[MsgmcpError]


class CrmIngestClient:
    """track / identify / batch with a secret ingest key (``msk_ev_<id>.<secret>``)."""

    def __init__(self, base_url: str, secret_key: str, *, max_retries: int = 0, timeout: float = DEFAULT_TIMEOUT,
                 now: Optional[Callable[[], datetime]] = None, sleep: Optional[Callable[[float], None]] = None,
                 random: Optional[Callable[[], float]] = None) -> None:
        base = origin(base_url)
        require(isinstance(secret_key, str) and _SECRET_KEY.fullmatch(secret_key) is not None)
        require(isinstance(max_retries, int) and not isinstance(max_retries, bool) and 0 <= max_retries <= 10)
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._transport = IngestTransport(base, secret_key, Transport(secret_key, timeout), max_retries,
                                          sleep or _time.sleep, random or _random.random)

    def __repr__(self) -> str:
        return "CrmIngestClient(credentials=redacted)"

    def track(self, item: Mapping[str, Any]) -> CrmSingleResult:
        return self._single("/v1/track", "track", item)

    def identify(self, item: Mapping[str, Any]) -> CrmSingleResult:
        return self._single("/v1/identify", "identify", item)

    def batch(self, items: Sequence[Mapping[str, Any]]) -> CrmBatchResult:
        """Sends every valid item in order; each needs ``type`` "track" or "identify"."""
        require(isinstance(items, (list, tuple)) and 0 < len(items) <= CALL_MAX_ITEMS)
        prepared = [self._prepare(item.get("type") if isinstance(item, Mapping) else None, item) for item in items]
        rejected: List[CrmRejection] = []
        valid: List[int] = []
        for index, (_, code) in enumerate(prepared):
            if code:
                rejected.append(CrmRejection(index, code))
            else:
                valid.append(index)
        split = split_crm_batch([json_bytes(prepared[i][0]) for i in valid], BATCH_MAX_ITEMS, BATCH_MAX_BYTES, _ENVELOPE)
        rejected += [CrmRejection(valid[position], "item_too_large") for position in split["oversize"]]
        accepted = duplicate = 0
        unsent: List[int] = []
        error: Optional[MsgmcpError] = None
        for positions in split["chunks"]:
            chunk = [valid[position] for position in positions]
            if error is not None:
                unsent += chunk
                continue
            batch = [prepared[index][0] for index in chunk]
            try:
                answer = self._transport.post(
                    "/v1/batch", lambda: _json.write_bytes({"batch": batch, "sent_at": self._instant()}), len(chunk))
            except MsgmcpError as failure:
                error = failure
                unsent += chunk
                continue
            accepted += answer[0]
            duplicate += answer[1]
            rejected += [CrmRejection(chunk[index], code) for index, code in answer[2]]
        rejected.sort(key=lambda row: row.index)
        ids = tuple(str(item["event_id"]) for item, _ in prepared)
        return CrmBatchResult(accepted, duplicate, tuple(rejected), ids, tuple(unsent), error)

    def _single(self, path: str, kind: str, source: Any) -> CrmSingleResult:
        item, code = self._prepare(kind, source)
        if code:
            raise ValidationError(code)
        body = lambda: _json.write_bytes({**item, "sent_at": self._instant()})  # noqa: E731
        if len(body()) > SINGLE_MAX_BYTES:
            raise ValidationError("item_too_large")
        accepted, duplicate, rows = self._transport.post(path, body, 1)
        return CrmSingleResult(accepted, duplicate, tuple(CrmRejection(i, c) for i, c in rows), item["event_id"])

    def _prepare(self, kind: Any, source: Any) -> Tuple[Dict[str, Any], Optional[str]]:
        """Copies the caller's members, mints event_id and timestamp when absent, then validates.

        A caller-supplied id is kept as given, even malformed, so validation refuses it rather
        than this client silently replacing the caller's dedup identity.
        """
        members = dict(source) if isinstance(source, Mapping) else {}
        item: Dict[str, Any] = {"type": kind}
        item.update((key, value) for key, value in members.items() if key != "type")
        item["event_id"] = members["event_id"] if "event_id" in members else str(uuid.uuid4())
        stamp = members.get("timestamp")
        if isinstance(stamp, datetime):
            item["timestamp"] = format_instant(stamp) if stamp.tzinfo is not None else ""
        elif stamp is None:
            item["timestamp"] = self._instant()
        if not isinstance(source, Mapping) or kind not in ("track", "identify"):
            return item, "item_invalid"
        code = validate_crm_item(item, "secret")
        if code:
            return item, code
        now = self._instant()
        window = adjust_crm_clock(now, now, item["timestamp"])
        return item, "too_old" if window["outcome"] == "too_old" else None

    def _instant(self) -> str:
        value = format_instant(self._now())
        if TIMESTAMP.fullmatch(value) is None:
            raise ValidationError()
        return value
