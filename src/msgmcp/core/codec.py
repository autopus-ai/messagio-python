"""Strict JSON reading and the compact writer every SDK agrees on byte for byte."""

from __future__ import annotations

import json
import math
from typing import Any, Optional, Tuple

from .errors import DecodeError, ValidationError

_INT64 = 2 ** 63


class _Duplicate(ValueError):
    pass


def _pairs(pairs: list) -> dict:
    result: dict = {}
    for key, value in pairs:
        if key in result:
            raise _Duplicate("duplicate member")
        result[key] = value
    return result


def _integer(text: str) -> int:
    value = int(text)
    if not -_INT64 <= value < _INT64:
        raise ValueError("integer out of range")
    return value


def _refuse(_: str) -> Any:
    raise ValueError("non-integral number")


def _fraction(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("number out of range")
    return value


def _check_strings(value: Any, depth: int = 0) -> None:
    # A lone surrogate escape decodes to a string that has no UTF-8 form; refuse it.
    if depth > 128:
        raise ValueError("too deep")
    if isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, list):
        for item in value:
            _check_strings(item, depth + 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _check_strings(item, depth + 1)


def measure(text: str) -> Tuple[int, int]:
    """(nesting depth, value tokens) of JSON text, scanned before it is parsed: every object and
    array is one level; every container and every scalar is one token."""
    depth = deepest = tokens = 0
    in_string = escaped = scalar = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char in "{[":
            depth += 1
            deepest = max(deepest, depth)
            tokens += 1
            scalar = False
        elif char in "}]":
            depth -= 1
            scalar = False
        elif char == '"':
            in_string = True
            tokens += 1
        elif char in ",: \t\r\n":
            scalar = False
        elif not scalar:
            scalar = True
            tokens += 1
    return deepest, tokens


def parse(raw: bytes, fractions: bool = False, max_depth: int = 32, max_tokens: Optional[int] = None) -> Any:
    """Parses UTF-8 JSON, refusing duplicate members, NaN and (unless ``fractions``) fractions and
    exponents. The depth and token caps are checked on the text before it is parsed."""
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise DecodeError() from None
    depth, tokens = measure(text)
    if depth > max_depth:
        raise DecodeError("depth_exceeded")
    if max_tokens is not None and tokens > max_tokens:
        raise DecodeError("token_limit")
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_float=_fraction if fractions else _refuse,
                           parse_int=_integer, parse_constant=_refuse)
        _check_strings(value)
        return value
    except _Duplicate:
        raise DecodeError("duplicate_key") from None
    except (ValueError, UnicodeError, RecursionError):
        raise DecodeError() from None


def finite_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _normalise(value: Any) -> Any:
    # JavaScript prints an integral double without a fraction; match it so byte counts and
    # identity-token segments are identical across SDKs.
    if isinstance(value, bool) or value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValidationError()
        return int(value) if value == int(value) and abs(value) < 1e15 else value
    if isinstance(value, (list, tuple)):
        return [_normalise(item) for item in value]
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise ValidationError()
        return {key: _normalise(item) for key, item in value.items()}
    raise ValidationError()


def write(value: Any) -> str:
    """Compact JSON in JavaScript's JSON.stringify form (no whitespace, raw non-ASCII)."""
    try:
        return json.dumps(_normalise(value), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError):
        raise ValidationError() from None


def write_bytes(value: Any) -> bytes:
    try:
        return write(value).encode("utf-8")
    except UnicodeError:
        raise ValidationError() from None


def canonical(value: Any) -> bytes:
    """write_bytes for a request body, refusing object keys that collide case-insensitively."""
    _distinct(value)
    return write_bytes(value)


def _distinct(value: Any) -> None:
    if isinstance(value, dict):
        if len({str(key).lower() for key in value}) != len(value):
            raise ValidationError()
        for item in value.values():
            _distinct(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _distinct(item)
