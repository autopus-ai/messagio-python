"""Operation request bodies and query values, built on the core checks in core.validate."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any, Dict, Mapping, Optional

from ..core import codec as _json
from ..core.validate import (e164, integer, query, require, segment, text, time,
                              visible)
from .ad_models import AD_COMPOSE_MODES, NIGHT_POLICIES
from .models import CHANNELS, REQUEST_TYPES, STATES, Composition, GroupComposition, MessageFilter

_VARIABLE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")
# The ledger cursor is the signed envelope "<payload>.<signature>", both base64url, at most 512 characters.
WALLET_CURSOR = re.compile(r"(?=.{1,512}\Z)[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
QUOTE_PRODUCTS = ("message.sms", "message.lms")


def _variables(values: Optional[Mapping[str, str]]) -> Dict[str, str]:
    values = dict(values or {})
    require(len(values) <= 16)
    for key, value in values.items():
        require(isinstance(key, str) and _VARIABLE.fullmatch(key) is not None)
        text(value, 512, False)
    return values


def composition(item: Any) -> bytes:
    """The send/preview body of either addressing form, at most 16 KiB."""
    require(isinstance(item, (Composition, GroupComposition)))
    text(item.sender_id, 128, True)
    require(item.classification in ("TRANSACTIONAL", "ADVERTISEMENT") and item.mode in ("NORMAL", "TEST")
            and item.requested_type in REQUEST_TYPES)
    text(item.body, 2000, True)
    body: Dict[str, Any] = {"sender_id": item.sender_id}
    if isinstance(item, Composition):
        require(e164(item.recipient))
        body["recipient"] = item.recipient
        variables = _variables(item.variables)
        if variables:
            body["variables"] = variables
    else:
        recipients = tuple(item.recipients or ())
        require(1 <= len(recipients) <= 100)
        seen, entries = set(), []
        for entry in recipients:
            require(e164(getattr(entry, "recipient", None)) and entry.recipient not in seen)
            seen.add(entry.recipient)
            one: Dict[str, Any] = {"recipient": entry.recipient}
            variables = _variables(entry.variables)
            if variables:
                one["variables"] = variables
            entries.append(one)
        body["recipients"] = entries
    body.update(classification=item.classification, mode=item.mode, requested_type=item.requested_type, body=item.body)
    if item.title is not None:
        body["title"] = text(item.title, 64, False)
    if item.asset_id is not None:
        visible(item.asset_id, 128)
        require(item.requested_type in ("MMS", "AUTO"))
        body["media"] = [{"asset_id": item.asset_id}]
    else:
        require(item.requested_type != "MMS")
    _advertising(item, body)
    encoded = _json.write_bytes(body)
    require(len(encoded) <= 16384)
    return encoded


def _advertising(item: Any, body: Dict[str, Any]) -> None:
    """The advertising request fields, refused on a TRANSACTIONAL send as the server refuses them."""
    values = (item.ad_compose, item.ad_sender_name, item.night_policy)
    if all(value is None for value in values):
        return
    require(item.classification == "ADVERTISEMENT")
    if item.ad_compose is not None:
        require(item.ad_compose in AD_COMPOSE_MODES)
        body["ad_compose"] = item.ad_compose
    if item.ad_sender_name is not None:
        require(1 <= len(text(item.ad_sender_name, 60, True)) <= 20)
        body["ad_sender_name"] = item.ad_sender_name
    if item.night_policy is not None:
        require(item.night_policy in NIGHT_POLICIES)
        body["night_policy"] = item.night_policy


def message_filter(window: Any) -> Dict[str, str]:
    require(isinstance(window, MessageFilter))
    time(window.start), time(window.end)
    require(window.start < window.end and window.end - window.start <= timedelta(days=31))
    values = {"from": time(window.start), "to": time(window.end)}
    if window.status is not None:
        require(window.status in STATES)
        values["status"] = window.status
    if window.type is not None:
        require(window.type in CHANNELS)
        values["type"] = window.type
    return values


def page(limit: Optional[int], cursor: Optional[str], name: str) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if limit is not None:
        values["limit"] = str(integer(limit, 1, 100))
    if cursor is not None:
        values[name] = visible(cursor, 256 if name == "cursor" else 128)
    return values


def wallet_page(limit: Optional[int], cursor: Optional[str], sort: Optional[str] = None,
                order: Optional[str] = None) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if limit is not None:
        values["limit"] = str(integer(limit, 1, 100))
    if cursor is not None:
        require(isinstance(cursor, str) and WALLET_CURSOR.fullmatch(cursor) is not None)
        values["cursor"] = cursor
    require(sort in (None, "created_at") and order in (None, "asc", "desc"))
    if sort is not None:
        values["sort"] = sort
    if order is not None:
        values["order"] = order
    return values


