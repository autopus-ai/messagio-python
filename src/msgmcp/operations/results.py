"""Projections of declared answers. Anything outside the declared shape is a ProtocolError."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from ..core import validate as _inputs
from ..core.errors import ProtocolError
from . import ad_results as _ad
from .ad_models import WARNING_CODES  # noqa: F401  (kept importable from here)
from .models import (CHANNELS, STATES, MediaAsset, Message, MessageGroup, MessageStatus, Money, Preview, Quote,
                     WalletBalance, WalletEntriesPage, WalletEntry)

_IDENT = re.compile(r"[!-~]{1,128}")
_MASK = re.compile(r"\*{8}[0-9]{4}")
_WALLET_CURSOR = re.compile(r"(?=.{1,512}\Z)[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
# A send answer adds the night reservation's scheduled state to the read states.
ACCEPT_STATES = ("scheduled",) + STATES


def protocol(valid: bool) -> None:
    if not valid:
        raise ProtocolError()


def obj(value: Any) -> Dict[str, Any]:
    protocol(isinstance(value, dict))
    return value


def string(row: Dict[str, Any], key: str) -> str:
    value = row.get(key)
    protocol(isinstance(value, str))
    return value


def number(row: Dict[str, Any], key: str, signed: bool = False) -> int:
    value = row.get(key)
    protocol(isinstance(value, int) and not isinstance(value, bool) and (signed or value >= 0))
    return value


def timestamp(value: Any) -> datetime:
    """An instant that must be written exactly as the canonical form of itself."""
    protocol(isinstance(value, str) and value.endswith("Z") and len(value) <= 40)
    try:
        at = datetime.fromisoformat(_micro(value[:-1]) + "+00:00")
    except ValueError:
        raise ProtocolError() from None
    protocol(_inputs.time(at) == value)
    return at


def instant(value: Any) -> datetime:
    """A lenient RFC 3339 UTC instant (any fractional precision up to nanoseconds)."""
    protocol(isinstance(value, str) and value.endswith("Z") and len(value) <= 40)
    try:
        return datetime.fromisoformat(_micro(value[:-1]) + "+00:00")
    except ValueError:
        raise ProtocolError() from None


def _micro(text: str) -> str:
    # Python before 3.11 parses exactly three or six fractional digits; nanoseconds truncate.
    if "." not in text:
        return text
    head, fraction = text.split(".", 1)
    protocol(fraction.isdigit() and 1 <= len(fraction) <= 9)
    return head + "." + (fraction + "000000")[:6]


def resolved_type(row: Dict[str, Any]) -> str:
    value = string(row, "resolved_type")
    protocol(value in CHANNELS)
    return value


def status(row: Dict[str, Any], states: Tuple[str, ...] = STATES) -> MessageStatus:
    state, mode, ident = string(row, "state"), string(row, "mode"), string(row, "message_id")
    protocol(state in states and mode in ("NORMAL", "TEST") and _IDENT.fullmatch(ident) is not None
             and _MASK.fullmatch(string(row, "recipient_mask")) is not None)
    return MessageStatus(ident, state, resolved_type(row), mode, number(row, "title_bytes"),
                         number(row, "body_bytes"), number(row, "media_count"), row["recipient_mask"])


def message(row: Any) -> Message:
    row = obj(row)
    protocol(isinstance(row.get("replayed"), bool))
    s = status(row, ACCEPT_STATES)
    deferral = _ad.deferral(row)
    protocol(deferral is None or s.state == "scheduled")
    return Message(s.message_id, s.state, row["replayed"], s.resolved_type, s.mode, s.title_bytes,
                   s.body_bytes, s.media_count, s.recipient_mask, deferral, _ad.warnings(row),
                   _ad.advertising(row), _ad.price(row))


def detail(row: Any) -> Message:
    """GET /v1/messages/{id}: the message status a read carries; a read is never a replay."""
    s = status(obj(row))
    return Message(s.message_id, s.state, False, s.resolved_type, s.mode, s.title_bytes,
                   s.body_bytes, s.media_count, s.recipient_mask)


def group(row: Any) -> MessageGroup:
    """A group answer; a recipient the consent rules skip is state excluded with only its mask."""
    row = obj(row)
    rows = row.get("statuses")
    protocol(isinstance(row.get("replayed"), bool) and isinstance(rows, list)
             and 1 <= len(rows) <= 100)
    statuses = []
    for one in rows:
        one = obj(one)
        if one.get("state") == "excluded":
            mask = string(one, "recipient_mask")
            protocol(_MASK.fullmatch(mask) is not None)
            statuses.append(MessageStatus("", "excluded", "", "", 0, 0, 0, mask))
        else:
            statuses.append(status(one, ACCEPT_STATES))
    return MessageGroup(row["replayed"], tuple(statuses), _ad.deferral(row), _ad.warnings(row))


def preview(row: Any) -> Preview:
    row = obj(row)
    return Preview(resolved_type(row), string(row, "title"), string(row, "body"), number(row, "title_bytes"),
                   number(row, "body_bytes"), number(row, "media_count"), string(row, "composition_digest"),
                   _ad.warnings(row), _ad.ad_keywords(row), _ad.advertising(row), _ad.price(row))


def media(row: Any) -> MediaAsset:
    row = obj(row)
    ident, size = string(row, "asset_id"), number(row, "byte_count")
    protocol(_IDENT.fullmatch(ident) is not None and 0 < size <= 200000
             and string(row, "mime_type") == "image/jpeg")
    return MediaAsset(ident, "image/jpeg", size)


def money(value: Any, signed: bool = False) -> Money:
    row = obj(value)
    protocol(string(row, "currency") == "KRW" and number(row, "scale") == 2)
    return Money("KRW", 2, number(row, "amount_minor", signed))


def wallet(row: Any) -> WalletBalance:
    row = obj(row)
    posted, held, available = money(row.get("posted")), money(row.get("held")), money(row.get("available"))
    protocol(posted.amount_minor - held.amount_minor == available.amount_minor)
    return WalletBalance(posted, held, available)


def quote(status_code: int, row: Any, product: str, quantity: int) -> Quote:
    """A quote bound to its request: product, quantity, exact total, and 201/fresh or 200/replayed."""
    row = obj(row)
    ident, code, count = string(row, "quote_id"), string(row, "product_code"), number(row, "quantity")
    unit, total, replayed = money(row.get("unit")), money(row.get("total")), row.get("replayed")
    protocol(_IDENT.fullmatch(ident) is not None and code == product and count == quantity
             and unit.amount_minor > 0 and total.amount_minor > 0 and isinstance(replayed, bool)
             and unit.amount_minor * count == total.amount_minor
             and ((status_code == 201 and not replayed) or (status_code == 200 and replayed)))
    return Quote(ident, code, count, unit, total, timestamp(row.get("expires_at")), replayed)


def wallet_entries(row: Any, limit: Optional[int]) -> WalletEntriesPage:
    row = obj(row)
    rows = row.get("entries")
    protocol(isinstance(rows, list)
             and len(rows) <= (limit or 50))
    cursor = None
    if "next_cursor" in row:
        cursor = string(row, "next_cursor")
        protocol(_WALLET_CURSOR.fullmatch(cursor) is not None)
    entries = []
    for item in rows:
        item = obj(item)
        protocol(string(item, "entry_id") != "")
        entries.append(WalletEntry(item["entry_id"], money(item.get("delta"), True), timestamp(item.get("created_at"))))
    return WalletEntriesPage(tuple(entries), cursor)
