"""Typed models for generated code: a small descriptor language, strict decoding and encoding.

A descriptor is a tuple: ("s",) string, ("i",) integer, ("n",) number, ("b",) boolean, ("any",)
opaque JSON, ("null",), ("ref", name), ("arr", d), ("map", d), ("opt", d) nullable,
("enum", values), ("lit", value) and ("union", members, discriminator, values). Named object
types are dataclasses deriving from Model and named enums are str/int Enum classes, both
registered under their contract name so descriptors can refer to them before they are defined.

Decoding is strict about declared fields (presence, JSON type, enum membership) and keeps
undeclared members in ``extra`` so a model re-encodes to exactly the JSON it came from.
A shape mismatch raises DecodeError("shape"); a refused input raises ValidationError.
"""

from __future__ import annotations

import enum
import math
from typing import Any, ClassVar, Dict, Mapping, Optional, Tuple

from .errors import DecodeError, ValidationError

S, I, N, B, ANY, NULL = ("s",), ("i",), ("n",), ("b",), ("any",), ("null",)
_TYPES: Dict[str, Any] = {}


def ref(name: str) -> tuple:
    return ("ref", name)


def arr(item: tuple) -> tuple:
    return ("arr", item)


def dmap(value: tuple) -> tuple:
    return ("map", value)


def opt(inner: tuple) -> tuple:
    return ("opt", inner)


def enum_of(*values: Any) -> tuple:
    return ("enum", values)


def lit(value: Any) -> tuple:
    return ("lit", value)


def union(*members: tuple, disc: Optional[str] = None, values: Tuple[Any, ...] = ()) -> tuple:
    return ("union", members, disc, values)


def register(name: str):
    """Class decorator: registers a Model or Enum class under its contract type name."""
    def apply(cls: Any) -> Any:
        cls._type_name = name
        _TYPES[name] = cls
        return cls
    return apply


def resolve(name: str) -> Any:
    return _TYPES[name]


class Model:
    """Base of every generated object type. ``_fields`` is (attribute, wire name, descriptor,
    required) per declared property; ``extra`` holds undeclared members seen when decoding."""

    _fields: ClassVar[Tuple[Tuple[str, str, tuple, bool], ...]] = ()
    _type_name: ClassVar[str] = ""

    @property
    def extra(self) -> Dict[str, Any]:
        return dict(getattr(self, "_extra", {}))

    def to_json(self) -> Dict[str, Any]:
        return encode(("ref", self._type_name), self)

    @classmethod
    def from_json(cls, value: Any) -> Any:
        return decode(("ref", cls._type_name), value)


def _same(value: Any, expected: Any) -> bool:
    return type(value) is type(expected) and value == expected


def _scalar(kind: str, value: Any) -> bool:
    if kind == "s":
        return isinstance(value, str)
    if kind == "b":
        return isinstance(value, bool)
    if isinstance(value, bool):
        return False
    if kind == "i":
        return isinstance(value, int)
    return isinstance(value, int) or (isinstance(value, float) and math.isfinite(value))


def decode(d: tuple, value: Any) -> Any:
    kind = d[0]
    if kind in ("s", "i", "n", "b"):
        return value if _scalar(kind, value) else _shape()
    if kind == "any":
        return value
    if kind == "null":
        return None if value is None else _shape()
    if kind == "opt":
        return None if value is None else decode(d[1], value)
    if kind == "arr":
        return [decode(d[1], item) for item in value] if isinstance(value, list) else _shape()
    if kind == "map":
        return {k: decode(d[1], v) for k, v in value.items()} if isinstance(value, dict) else _shape()
    if kind == "enum":
        return value if any(_same(value, v) for v in d[1]) else _shape()
    if kind == "lit":
        return value if _same(value, d[1]) else _shape()
    if kind == "union":
        return _decode_union(d, value)
    target = _TYPES[d[1]]
    if isinstance(target, type) and issubclass(target, enum.Enum):
        for member in target:
            if _same(value, member.value):
                return member
        return _shape()
    return _decode_object(target, value)


def _decode_union(d: tuple, value: Any) -> Any:
    _, members, disc, values = d
    if disc is not None and isinstance(value, dict):
        for member, tag in zip(members, values):
            if _same(value.get(disc), tag):
                return decode(member, value)
    for member in members:
        try:
            return decode(member, value)
        except DecodeError:
            continue
    return _shape()


def _decode_object(cls: Any, value: Any) -> Any:
    if not isinstance(value, dict):
        return _shape()
    values, nulls = {}, []
    for attr, wire, d, required in cls._fields:
        if wire not in value:
            if required:
                _shape()
            continue
        values[attr] = decode(d, value[wire])
        if value[wire] is None:
            nulls.append(wire)
    known = {wire for _, wire, _, _ in cls._fields}
    result = cls(**values)
    result._extra = {k: v for k, v in value.items() if k not in known}
    result._nulls = frozenset(nulls)
    return result


def _shape() -> Any:
    raise DecodeError("shape")


def encode(d: tuple, value: Any) -> Any:
    """The JSON value of ``value`` under descriptor ``d``; a model or a plain JSON value."""
    kind = d[0]
    if isinstance(value, enum.Enum):
        value = value.value
    if kind in ("s", "i", "n", "b"):
        return value if _scalar(kind, value) else _refuse()
    if kind == "any":
        return _plain(value)
    if kind == "null":
        return None if value is None else _refuse()
    if kind == "opt":
        return None if value is None else encode(d[1], value)
    if kind == "arr":
        return [encode(d[1], item) for item in value] if isinstance(value, (list, tuple)) else _refuse()
    if kind == "map":
        if not isinstance(value, Mapping) or not all(isinstance(k, str) for k in value):
            return _refuse()
        return {k: encode(d[1], v) for k, v in value.items()}
    if kind in ("enum", "lit"):
        options = d[1] if kind == "enum" else (d[1],)
        return value if any(_same(value, v) for v in options) else _refuse()
    if kind == "union":
        for member in d[1]:
            try:
                return encode(member, value)
            except ValidationError:
                continue
        return _refuse()
    target = _TYPES[d[1]]
    if isinstance(target, type) and issubclass(target, enum.Enum):
        return value if any(_same(value, m.value) for m in target) else _refuse()
    return _encode_object(target, value)


def _encode_object(cls: Any, value: Any) -> Dict[str, Any]:
    if isinstance(value, Mapping):
        if not all(isinstance(k, str) for k in value):
            return _refuse()
        out = {k: _plain(v) for k, v in value.items()}
        for _, wire, d, required in cls._fields:
            if wire in out:
                out[wire] = encode(d, out[wire])
            elif required:
                _refuse()
        return out
    if type(value) is not cls:
        return _refuse()
    out: Dict[str, Any] = {}
    nulls = getattr(value, "_nulls", frozenset())
    for attr, wire, d, required in cls._fields:
        item = getattr(value, attr)
        if item is not None:
            out[wire] = encode(d, item)
        elif required or wire in nulls:
            out[wire] = encode(d, None)
    for key, item in getattr(value, "_extra", {}).items():
        out.setdefault(key, item)
    return out


def _plain(value: Any) -> Any:
    if isinstance(value, Model):
        return value.to_json()
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    return value


def _refuse() -> Any:
    raise ValidationError()
