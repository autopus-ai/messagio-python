"""Shared request checks every operation uses: visible tokens, path segments, UTF-8 bounds,
RFC 3339 instants and query encoding. A refused input raises ValidationError before anything is
sent. This module belongs to the hand-written core; generated operations import it."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Mapping
from urllib.parse import quote

from .errors import ValidationError

_VISIBLE = re.compile(r"[!-~]+")
_E164 = re.compile(r"\+[1-9][0-9]{7,14}")


def require(valid: bool) -> None:
    if not valid:
        raise ValidationError()


def visible(value: Any, maximum: int) -> str:
    require(isinstance(value, str) and len(value) <= maximum and _VISIBLE.fullmatch(value) is not None)
    return value


def integer(value: Any, low: int, high: int) -> int:
    require(isinstance(value, int) and not isinstance(value, bool) and low <= value <= high)
    return value


def segment(value: Any) -> str:
    """One path segment. Separators, dot segments and escapes are refused, then it is encoded."""
    visible(value, 128)
    require(value not in (".", "..") and not any(c in value for c in "\\/?#%"))
    return quote(value, safe="")


def e164(value: Any) -> bool:
    return isinstance(value, str) and _E164.fullmatch(value) is not None


def text(value: Any, maximum: int, required: bool) -> str:
    require(isinstance(value, str) and (not required or value != ""))
    try:
        require(len(value.encode("utf-8")) <= maximum)
    except UnicodeError:
        raise ValidationError() from None
    return value


def time(value: Any) -> str:
    """An RFC 3339 UTC instant with trailing fractional zeros removed, as the server echoes it."""
    require(isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None)
    at = value.astimezone(timezone.utc)
    require(at.year > 1)
    stamp = at.strftime("%Y-%m-%dT%H:%M:%S")
    if at.microsecond:
        stamp += ("." + f"{at.microsecond:06d}").rstrip("0")
    return f"{at.year:04d}" + stamp[stamp.index("-"):] + "Z"


def query(values: Mapping[str, str]) -> str:
    if not values:
        return ""
    return "?" + "&".join(quote(key, safe="") + "=" + quote(value, safe="") for key, value in values.items())
