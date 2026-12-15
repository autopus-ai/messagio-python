"""Pages, sender and suppression rows, and the reconciled reporting reads."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .results import instant, message, money, number, obj, protocol, string, timestamp
from .models import (CHANNELS, STATES, Page, Sender, SenderHistoryEntry, SenderHistoryPage, Suppression)

_VISIBLE = re.compile(r"[!-~]+")
_MASK = re.compile(r"\*{8}[0-9]{4}")
_SUPPRESSION_MASK = re.compile(r"\+\*{2,11}[0-9]{4}")
REGISTRATION = ("pending", "approved", "rejected")
REVIEW = ("pending", "in_review", "approved", "rejected")
EFFECTIVE = REVIEW + ("blocked",)
OPERATIONS = ("created", "assigned", "approved", "rejected", "blocked", "unblocked")
REASONS = ("identity_unverified", "ownership_unverified", "policy_risk", "risk_hold", "security_hold",
           "operator_hold", "issue_resolved", "false_positive")
SEOUL = timezone(timedelta(hours=9))


def sender(row: Any) -> Sender:
    row = obj(row)
    value = Sender(string(row, "sender_id"), string(row, "sender_mask"), string(row, "registration_status"),
                   number(row, "registration_version"), string(row, "review_state"), number(row, "policy_version"),
                   string(row, "effective_state"))
    protocol(value.sender_id != "" and _MASK.fullmatch(value.sender_mask) is not None
             and value.registration_status in REGISTRATION and value.registration_version > 0
             and value.review_state in REVIEW and value.policy_version > 0 and value.effective_state in EFFECTIVE)
    return value


def sender_history(row: Any, limit: Optional[int]) -> SenderHistoryPage:
    row = obj(row)
    rows = row.get("events")
    protocol(isinstance(rows, list) and len(rows) <= (limit or 50))
    cursor = None
    if "next_cursor" in row:
        cursor = string(row, "next_cursor")
        protocol(len(cursor) <= 256 and _VISIBLE.fullmatch(cursor) is not None)
    events = []
    for item in rows:
        item = obj(item)
        reason = string(item, "reason") if "reason" in item else None
        entry = SenderHistoryEntry(number(item, "policy_version"), string(item, "operation"), reason,
                                   string(item, "registration_status"), string(item, "review_state"),
                                   string(item, "effective_state"))
        protocol(entry.policy_version > 0
                 and entry.operation in OPERATIONS and (reason is None or reason in REASONS)
                 and entry.registration_status in REGISTRATION and entry.review_state in REVIEW
                 and entry.effective_state in EFFECTIVE)
        events.append(entry)
    return SenderHistoryPage(tuple(events), cursor)


def suppression(row: Any) -> Suppression:
    row = obj(row)
    value = Suppression(string(row, "suppression_id"), string(row, "sender_id"), string(row, "recipient_mask"),
                        string(row, "source"), string(row, "state"), number(row, "version"))
    protocol(value.suppression_id != "" and value.sender_id != ""
             and _SUPPRESSION_MASK.fullmatch(value.recipient_mask) is not None
             and value.source in ("customer", "provider_opt_out") and value.state in ("ACTIVE", "RELEASED")
             and value.version > 0)
    return value


def page(row: Any, rows_key: str, cursor_key: str, recent: bool = False) -> Page:
    """A bounded page whose message cursor must name its last row (compound key when recent)."""
    row = obj(row)
    rows = row.get(rows_key)
    protocol(isinstance(rows, list) and len(rows) <= 100)
    cursor = row.get(cursor_key)
    limit = 128 if cursor_key == "next_after_id" else 256
    protocol(cursor is None or (isinstance(cursor, str) and len(cursor) <= limit and _VISIBLE.fullmatch(cursor)))
    items: List[Dict[str, Any]] = [obj(item) for item in rows]
    seen = set()
    for item in items:
        if rows_key == "messages":
            copy = {key: value for key, value in item.items() if key != "created_at"}
            copy["replayed"] = False
            message(copy)
            protocol(item["title_bytes"] <= 64 and 1 <= item["body_bytes"] <= 2000 and item["media_count"] <= 1)
            timestamp(item.get("created_at"))
        elif rows_key == "senders":
            sender(item)
        else:
            ident = suppression(item).suppression_id
            protocol(ident not in seen)
            seen.add(ident)
    if rows_key == "messages" and cursor is not None:
        protocol(bool(items))
        expected = items[-1]["message_id"]
        if recent:
            at = timestamp(items[-1]["created_at"])
            micros = (at - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1)
            expected = f"{micros}:{expected}"
        protocol(cursor == expected)
    return Page(tuple(items), cursor)


def _states(counts: Any) -> int:
    counts = obj(counts)
    return sum(number(counts, state) for state in STATES)


def channels(value: Any, total: int) -> None:
    """Every channel's states add up to its total, and the channels to the whole."""
    breakdown = obj(value)
    accounted = 0
    for slice_ in breakdown.values():
        slice_ = obj(slice_)
        inner = _states(slice_.get("state_counts"))
        protocol(inner == number(slice_, "total"))
        accounted += inner
    protocol(accounted == total)


def summary(row: Any, start: str, end: str) -> Dict[str, Any]:
    row = obj(row)
    protocol(row.get("from") == start and row.get("to") == end)
    total = _states(row.get("state_counts"))
    protocol(total == number(row, "total"))
    channels(row.get("channels"), total)
    return row


def metrics(row: Any, months: int) -> Dict[str, Any]:
    row = obj(row)
    timestamp(row.get("from")), timestamp(row.get("to"))
    rows = row.get("months")
    protocol(isinstance(rows, list) and len(rows) == months)
    total, previous = 0, ""
    for month in rows:
        month = obj(month)
        label = string(month, "month")
        protocol(label != "" and label > previous)
        previous = label
        inner = _states(month.get("state_counts"))
        protocol(inner == number(month, "total"))
        channels(month.get("channels"), inner)
        total += inner
    protocol(total == number(row, "total"))
    return row


def _day_keys(start: datetime, end: datetime) -> List[str]:
    day: date = start.astimezone(SEOUL).date()
    last = (end - timedelta(microseconds=1)).astimezone(SEOUL).date()
    keys = []
    while day <= last:
        keys.append(day.isoformat())
        protocol(len(keys) <= 200)
        day += timedelta(days=1)
    return keys


def aggregate(row: Any, dimension: str, start: datetime, end: datetime) -> Dict[str, Any]:
    row = obj(row)
    protocol(row.get("dimension") == dimension)
    protocol(timestamp(row.get("from")) == start and timestamp(row.get("to")) == end)
    buckets = row.get("buckets")
    protocol(isinstance(buckets, list) and len(buckets) <= 200)
    keys, total = [], 0
    for bucket in buckets:
        bucket = obj(bucket)
        key = string(bucket, "key")
        protocol(1 <= len(key) <= 128 and _VISIBLE.fullmatch(key) is not None)
        keys.append(key)
        declared = number(bucket, "total")
        protocol(_states(bucket.get("state_counts")) == declared)
        channels(bucket.get("channels"), declared)
        total += declared
    protocol(total == number(row, "total"))
    protocol(keys == _day_keys(start, end) if dimension == "day" else len(set(keys)) == len(keys))
    return row


def pricing(row: Any) -> Dict[str, Any]:
    row = obj(row)
    now = instant(row.get("as_of"))
    rates = row.get("rates")
    protocol(isinstance(rates, list) and 2 <= len(rates) <= 3)
    products = set()
    for rate in rates:
        rate = obj(rate)
        code = string(rate, "product_code")
        protocol(code in ("message.sms", "message.lms", "message.mms") and code not in products
                 and string(rate, "scope") in ("GLOBAL", "WORKSPACE") and string(rate, "rate_id") != ""
                 and string(rate, "version_id") != "" and money(rate.get("unit")).amount_minor > 0
                 and now >= instant(rate.get("effective_from")))
        if rate.get("effective_until") is not None:
            protocol(now < instant(rate.get("effective_until")))
        products.add(code)
    protocol({"message.sms", "message.lms"} <= products)
    return row
