"""The contract operation runtime generated methods call: one Operation spec per OpenAPI
operation and ApiCore, which binds origins, credentials and the workspace, escapes the path,
encodes the query and body once per call, sends it and decodes the declared result.

A call the contract marks safe may repeat under the rule in retry.py, always with the same key and
bytes. Nothing here follows a redirect. A held send (202 post_approval_pending) raises
PostApprovalPendingError; a refusal raises HttpError with the declared code, envelope,
request id and Retry-After seconds.
"""

from __future__ import annotations

import enum
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple, Union
from urllib.parse import quote

from . import codec as _json
from .errors import DecodeError, ProtocolError, ValidationError, pending_approval, refusal
from .idempotency import key_for, reporting
from .model import decode, encode
from .defaults_generated import DEFAULT_DEPTH, DEFAULT_RESPONSE_LIMIT, DEFAULT_TIMEOUT
from .retry import DEFAULT_MAX_RETRIES, DEFAULT_TOTAL_TIMEOUT, Clock, RetryRun
from .transport import JSON_TYPE, Exchange, base_headers, exchange_once, http_exchange, origin
from .validate import time as _time, visible

# DEFAULT_RESPONSE_LIMIT, DEFAULT_DEPTH and DEFAULT_TIMEOUT are generated: every SDK shares them.
OPERATIONS: Dict[str, "Operation"] = {}


@dataclass(frozen=True)
class Param:
    wire: str
    name: str
    type: tuple
    required: bool = False


@dataclass(frozen=True)
class Operation:
    """One contract operation. ``results`` maps a status ("200", "2XX") to a descriptor or to
    "empty" / "bytes"; ``codes`` are the refusal codes it declares (empty: any code token)."""

    id: str
    name: str
    method: str
    path: str
    origin: str
    credential: str
    path_params: Tuple[Param, ...] = ()
    query: Tuple[Param, ...] = ()
    headers: Tuple[Param, ...] = ()
    body: Optional[Any] = None
    body_required: bool = False
    results: Mapping[str, Any] = field(default_factory=dict)
    # True: the caller's Idempotency-Key is required; "optional": generated when omitted.
    idempotency: Union[bool, str] = False
    pending: bool = False
    workspace: bool = False
    codes: str = ""
    credential_query: Optional[str] = None
    bounds: Mapping[str, int] = field(default_factory=dict)
    # The contract's x-msgmcp-retry: "safe", "keyed" or "never".
    retry: str = "never"

    def __post_init__(self) -> None:
        OPERATIONS[self.id] = self


@dataclass(frozen=True)
class Part:
    """One multipart/form-data part."""

    name: str
    content_type: str
    data: bytes
    filename: Optional[str] = None


def escape(value: Any) -> str:
    """One path segment: every byte outside A-Z a-z 0-9 - . _ ~ is percent-encoded; empty and
    dot segments are refused so a value can never change the route."""
    if not isinstance(value, str) or value in ("", ".", "..") or len(value) > 1024:
        raise ValidationError()
    try:
        return quote(value.encode("utf-8"), safe="")
    except UnicodeError:
        raise ValidationError() from None


def query_value(param: Param, value: Any) -> str:
    if isinstance(value, enum.Enum):
        value = value.value
    if isinstance(value, datetime):
        return _time(value)
    encode(param.type, value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float, str)):
        return str(value)
    raise ValidationError()


class ApiCore:
    """Origins, credentials and the bound workspace for generated operation methods."""

    def __init__(self, *, public_origin: Optional[str] = None, p5_origin: Optional[str] = None,
                 crm_ingest_origin: Optional[str] = None, api_key: Optional[str] = None,
                 ingest_key: Optional[str] = None, publishable_key: Optional[str] = None,
                 workspace_id: Optional[str] = None, timeout: float = DEFAULT_TIMEOUT,
                 exchange: Optional[Exchange] = None, max_retries: int = DEFAULT_MAX_RETRIES,
                 total_timeout: float = DEFAULT_TOTAL_TIMEOUT, clock: Optional[Clock] = None) -> None:
        self._origins = {name: origin(value) for name, value in (("public", public_origin), ("p5", p5_origin),
                                                                  ("crm_ingest", crm_ingest_origin)) if value is not None}
        self._credentials = {name: visible(value, 512) for name, value in (
            ("api_key", api_key), ("crm_ingest_key", ingest_key), ("crm_publishable_key", publishable_key))
            if value is not None}
        if workspace_id is not None:
            escape(workspace_id)
        self._workspace = workspace_id
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not 0 < timeout <= 600:
            raise ValidationError()
        self._timeout = float(timeout)
        self._exchange = exchange or http_exchange(min(10.0, self._timeout))
        # max_retries 0-5 and total_timeout (0, 90] seconds are checked when a call uses them.
        self._max_retries, self._total_timeout, self._clock = max_retries, total_timeout, clock

    def __repr__(self) -> str:
        return f"{type(self).__name__}(credentials=redacted)"

    def _call(self, op: Operation, path: Mapping[str, Any], query: Mapping[str, Any], body: Any = None,
              idempotency_key: Optional[str] = None, headers: Optional[Mapping[str, Any]] = None, *,
              max_retries: Optional[int] = None) -> Any:
        key = key_for(op, idempotency_key)
        with reporting(key):
            status, value = self._send(op, path, query, body, key, headers, False, max_retries)
            kind = self._result(op, status)
            if kind in ("empty", "bytes"):
                return value
            return decode(kind, value)

    def _call_raw(self, op: Operation, path: Mapping[str, Any], query: Mapping[str, Any], body: Any = None,
                  idempotency_key: Optional[str] = None, headers: Optional[Mapping[str, Any]] = None, *,
                  encoded: bool = True) -> Tuple[int, Any]:
        """Sends ``op`` and answers (status, JSON value | bytes | None) with the same rules
        as a generated method. Hand-written methods pass an encoded (bytes, content type) body
        and query strings they already checked, then project the JSON themselves."""
        key = key_for(op, idempotency_key)
        with reporting(key):
            return self._send(op, path, query, body, key, headers, encoded)

    def _send(self, op: Operation, path: Mapping[str, Any], query: Mapping[str, Any], body: Any,
              key: Optional[str], headers: Optional[Mapping[str, Any]], encoded: bool,
              max_retries: Optional[int] = None) -> Tuple[int, Any]:
        run = RetryRun(op, self._timeout, self._max_retries, self._total_timeout, max_retries, self._clock)
        url, sent, payload = self._request(op, path, query, body, key, headers, encoded)
        return run.drive(lambda timeout: self._attempt(op, url, sent, payload, timeout, run.clock))

    def _attempt(self, op: Operation, url: str, sent: Dict[str, str], payload: Optional[bytes], timeout: float,
                 clock: Clock) -> Tuple[int, Any]:
        limit = op.bounds.get("maxResponseBytes", DEFAULT_RESPONSE_LIMIT)
        response = exchange_once(self._exchange, op.method, url, sent, payload, limit, timeout, clock.now)
        status, answer = response.status, response.headers
        success = 200 <= status < 300
        kind = self._result(op, status) if success else None
        if kind == "bytes":
            return status, response.body
        if kind == "empty":
            return status, None
        value = None
        if JSON_TYPE.fullmatch(answer.get("content-type", "")):
            value = _json.parse(response.body, True, op.bounds.get("maxResponseJsonDepth", DEFAULT_DEPTH),
                                op.bounds.get("maxResponseJsonTokens"))
        elif success:
            raise ProtocolError()
        if any(c.encode("utf-8") in response.body for c in self._credentials.values()):
            raise ProtocolError()
        held = pending_approval(status, value)
        if held is not None:
            raise held
        if not success:
            raise refusal(status, value, answer, frozenset(op.codes.split()) or None)
        return status, value

    def _result(self, op: Operation, status: int) -> Any:
        result = op.results.get(str(status), op.results.get("2XX"))
        if result is None:
            raise ProtocolError()
        return result

    def _request(self, op: Operation, path: Mapping[str, Any], query: Mapping[str, Any], body: Any,
                 idempotency_key: Optional[str], extra: Optional[Mapping[str, Any]],
                 encoded: bool) -> Tuple[str, Dict[str, str], Optional[bytes]]:
        base = self._origins.get(op.origin)
        credential = self._credentials.get(op.credential)
        if base is None or credential is None or (op.workspace and self._workspace is None):
            raise ValidationError()
        target = op.path.replace("{workspace_id}", escape(self._workspace)) if op.workspace else op.path
        for param in op.path_params:
            target = target.replace("{" + param.wire + "}", escape(encode(param.type, path.get(param.wire))))
        # An encoded call passes query values the caller already checked, in its own order.
        values: Dict[str, str] = dict(query) if encoded else {}
        for param in () if encoded else op.query:
            value = query.get(param.wire)
            if value is None:
                if param.required:
                    raise ValidationError()
                continue
            values[param.wire] = query_value(param, value)
        headers = base_headers(None if op.credential_query else credential)
        if op.credential_query:
            values[op.credential_query] = credential
        for param in op.headers:
            value = (extra or {}).get(param.wire)
            if value is not None:
                headers[param.wire] = visible(encode(param.type, value), 1024)
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        payload = self._body(op, body, encoded, headers)
        if payload is not None and len(payload) > op.bounds.get("maxBodyBytes", 1 << 30):
            raise ValidationError()
        url = base + target
        if values:
            url += "?" + "&".join(quote(k, safe="") + "=" + quote(v, safe="") for k, v in values.items())
        return url, headers, payload

    def _body(self, op: Operation, body: Any, encoded: bool, headers: Dict[str, str]) -> Optional[bytes]:
        if body is None:
            if op.body_required:
                raise ValidationError()
            return None
        if encoded:
            payload, content_type = body
        elif op.body == "multipart":
            payload, content_type = multipart(body)
        elif op.body == "binary":
            payload, content_type = binary(body)
        else:
            payload, content_type = _json.canonical(encode(op.body, body)), "application/json"
        headers["Content-Type"] = content_type
        headers["Content-Length"] = str(len(payload))
        return payload


def multipart(parts: Sequence[Part]) -> Tuple[bytes, str]:
    """A multipart/form-data body with a boundary that occurs in no part."""
    if not isinstance(parts, (list, tuple)) or not parts or not all(isinstance(p, Part) for p in parts):
        raise ValidationError()
    for part in parts:
        visible(part.name, 64)
        visible(part.content_type, 128)
        if not isinstance(part.data, (bytes, bytearray)) or any(c in part.name for c in '"\\'):
            raise ValidationError()
    boundary = "msgmcp-" + secrets.token_hex(16)
    while any(boundary.encode("ascii") in bytes(p.data) for p in parts):
        boundary = "msgmcp-" + secrets.token_hex(16)
    out = b""
    for part in parts:
        disposition = f'form-data; name="{part.name}"'
        if part.filename is not None:
            disposition += f'; filename="{visible(part.filename, 128)}"'
        out += (f"--{boundary}\r\nContent-Disposition: {disposition}\r\nContent-Type: {part.content_type}\r\n\r\n"
                .encode("ascii") + bytes(part.data) + b"\r\n")
    return out + f"--{boundary}--\r\n".encode("ascii"), "multipart/form-data; boundary=" + boundary


_MEDIA_TYPE = re.compile(r"[A-Za-z0-9!#$&^_.+-]{1,64}/[A-Za-z0-9!#$&^_.+-]{1,64}(?:; ?[A-Za-z0-9_.-]{1,32}=[A-Za-z0-9_.-]{1,64}){0,4}")


def binary(parts: Sequence[Part]) -> Tuple[bytes, str]:
    """The one part of a binary upload (an image) sent as the raw body with its own content type;
    its name and file name are not sent."""
    if not isinstance(parts, (list, tuple)) or len(parts) != 1 or not isinstance(parts[0], Part):
        raise ValidationError()
    part = parts[0]
    # The media type may carry parameters, e.g. text/csv; charset=utf-8.
    if not isinstance(part.content_type, str) or _MEDIA_TYPE.fullmatch(part.content_type) is None:
        raise ValidationError()
    if not isinstance(part.data, (bytes, bytearray)):
        raise ValidationError()
    return bytes(part.data), part.content_type


__all__ = ["ApiCore", "Operation", "Param", "Part", "OPERATIONS", "DecodeError", "binary", "escape", "multipart"]
