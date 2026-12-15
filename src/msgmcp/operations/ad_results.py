"""Projections of the advertising answer members; absent members project to None or ().

results imports this module, so the shared readers are reached through the module at call time."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

from .ad_models import (AD_COMPOSE_MODES, LABEL_FIXES, WARNING_CODES, AdvertisingComposition, Deferral,
                        MessagePrice, PriceBefore)
from . import results as _r
from .models import ComplianceWarning


def string(row: Dict[str, Any], key: str) -> str:
    return _r.string(row, key)


def number(row: Dict[str, Any], key: str, signed: bool = False) -> int:
    return _r.number(row, key, signed)


def obj(value: Any) -> Dict[str, Any]:
    return _r.obj(value)


def protocol(valid: bool) -> None:
    _r.protocol(valid)


def instant(value: Any):
    return _r.instant(value)

_OPT_OUT = re.compile(r"080[0-9]{5,10}")
_SEND_TYPES = ("SMS", "LMS", "MMS")


def _optional(row: Dict[str, Any], key: str) -> Optional[str]:
    return string(row, key) if key in row else None


def _send_type(row: Dict[str, Any], key: str, optional: bool = False) -> Optional[str]:
    if optional and key not in row:
        return None
    value = string(row, key)
    protocol(value in _SEND_TYPES)
    return value


def warnings(row: Dict[str, Any]) -> Tuple[ComplianceWarning, ...]:
    """An optional compliance_warnings member: 1-7 distinct known codes."""
    if "compliance_warnings" not in row:
        return ()
    rows = row["compliance_warnings"]
    protocol(isinstance(rows, list) and 1 <= len(rows) <= len(WARNING_CODES))
    seen, result = set(), []
    for item in rows:
        item = obj(item)
        code, severity = string(item, "code"), string(item, "severity")
        protocol(code in WARNING_CODES and severity in ("ADVISORY", "ENFORCED") and code not in seen)
        seen.add(code)
        result.append(ComplianceWarning(code, severity))
    return tuple(result)


def advertising(row: Dict[str, Any]) -> Optional[AdvertisingComposition]:
    if "advertising" not in row:
        return None
    a = obj(row["advertising"])
    flags = [a.get(key) for key in ("applied", "sender_inserted", "footer_appended")]
    protocol(all(isinstance(flag, bool) for flag in flags))
    ad = AdvertisingComposition(
        flags[0], string(a, "title_label_fix"), flags[1], flags[2], string(a, "rendered_prefix"),
        string(a, "rendered_suffix"), number(a, "added_bytes", True), _optional(a, "compose"),
        _optional(a, "sender_name"), _optional(a, "opt_out_number"), _optional(a, "label_fix"),
        _send_type(a, "type_before", True), _send_type(a, "type_after", True))
    protocol((ad.compose is None or ad.compose in AD_COMPOSE_MODES)
             and (ad.label_fix is None or ad.label_fix in LABEL_FIXES)
             and (ad.title_label_fix == "" or ad.title_label_fix in LABEL_FIXES)
             and (ad.sender_name is None or 1 <= len(ad.sender_name) <= 20)
             and (ad.opt_out_number is None or _OPT_OUT.fullmatch(ad.opt_out_number) is not None))
    return ad


def _optional_number(row: Dict[str, Any], key: str) -> Optional[int]:
    return number(row, key) if key in row else None


def price(row: Dict[str, Any]) -> Optional[MessagePrice]:
    if "price" not in row:
        return None
    p = obj(row["price"])
    before = None
    if "before" in p:
        b = obj(p["before"])
        before = PriceBefore(_send_type(b, "resolved_type"), _optional_number(b, "unit_minor"))
    return MessagePrice(_send_type(p, "resolved_type"), _optional_number(p, "unit_minor"),
                        _optional_number(p, "cost_minor"), before)


def deferral(row: Dict[str, Any]) -> Optional[Deferral]:
    """The night deferral members, which come together or not at all."""
    if not any(key in row for key in ("status", "scheduled_at", "deferred_from")):
        return None
    protocol(string(row, "status") == "SCHEDULED")
    return Deferral("SCHEDULED", instant(row.get("scheduled_at")), instant(row.get("deferred_from")))


def ad_keywords(row: Dict[str, Any]) -> Tuple[str, ...]:
    """An optional ad_keywords list: 1-32 words of 1-32 characters."""
    if "ad_keywords" not in row:
        return ()
    words = row["ad_keywords"]
    protocol(isinstance(words, list) and 1 <= len(words) <= 32
             and all(isinstance(word, str) and 1 <= len(word) <= 32 for word in words))
    return tuple(words)
