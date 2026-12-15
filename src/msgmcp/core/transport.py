"""One HTTP exchange with the SDK's fixed rules.

http.client is used directly: it does not follow redirects, repeat a request, read proxy
settings or decode a compressed body, so each of those is a decision made here rather
than a library default. Responses are bounded while they are read, and an overall deadline
covers connect, send and read together.
"""

from __future__ import annotations

import http.client
import re
import socket
import ssl
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import urlsplit

from . import codec as _json
from .defaults_generated import DEFAULT_TIMEOUT
from .errors import (MsgmcpError, NetworkError, ProtocolError, RedirectError, ResponseTooLargeError,
                     ValidationError, http_error, pending_approval)

VERSION = "0.1.0"
USER_AGENT = f"msgmcp-sdk-python/{VERSION}"
JSON_LIMIT = 65536
_LOOPBACK = ("localhost", "127.0.0.1", "::1")
JSON_TYPE = re.compile(r"application/json(?:\s*;.*)?", re.IGNORECASE)

# exchange(method, url, headers, body, limit, deadline) -> (status, lower-cased headers, body).
# The default sends one request with http.client; a test passes a fake with the same shape.
Exchange = Callable[[str, str, Dict[str, str], Optional[bytes], int, float], Tuple[int, Dict[str, str], bytes]]


def origin(value: Any) -> str:
    """An explicit scheme://authority with no credentials, path, query or fragment.

    HTTP is allowed only for a literal loopback host, so a production key never crosses the
    network in clear text.
    """
    if not isinstance(value, str) or not value or any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise ValidationError()
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        raise ValidationError() from None
    host = parts.hostname
    if (not host or parts.username is not None or parts.password is not None or parts.query
            or parts.fragment or parts.path not in ("", "/") or "@" in parts.netloc
            or (port is not None and not 0 < port <= 65535)):
        raise ValidationError()
    if parts.scheme != "https" and not (parts.scheme == "http" and host in _LOOPBACK):
        raise ValidationError()
    return f"{parts.scheme}://{parts.netloc}"


@dataclass(frozen=True)
class Response:
    status: int
    headers: Dict[str, str]
    body: bytes


def http_exchange(connect_timeout: float) -> Exchange:
    """The network exchange: one connection, no redirect, body bounded while it streams."""

    def run(method: str, url: str, headers: Dict[str, str], body: Optional[bytes], limit: int,
            deadline: float) -> Tuple[int, Dict[str, str], bytes]:
        parts = urlsplit(url)
        target = parts.path + ("?" + parts.query if parts.query else "")
        if parts.scheme == "https":
            connection: http.client.HTTPConnection = http.client.HTTPSConnection(
                parts.hostname, parts.port, timeout=min(connect_timeout, _remaining(deadline)),
                context=ssl.create_default_context())
        else:
            connection = http.client.HTTPConnection(parts.hostname, parts.port,
                                                    timeout=min(connect_timeout, _remaining(deadline)))
        try:
            connection.connect()
            connection.sock.settimeout(_remaining(deadline))
            connection.request(method, target, body=body, headers=headers)
            answer = connection.getresponse()
            received = {key.lower(): value for key, value in answer.getheaders()}
            chunks, size = [], 0
            while True:
                if connection.sock is not None:
                    connection.sock.settimeout(_remaining(deadline))
                chunk = answer.read1(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > limit:
                    raise ResponseTooLargeError()
                chunks.append(chunk)
            return answer.status, received, b"".join(chunks)
        finally:
            connection.close()

    return run


def exchange_once(exchange: Exchange, method: str, url: str, headers: Dict[str, str], body: Optional[bytes],
                  limit: int, timeout: float, now: Callable[[], float] = time.monotonic) -> Response:
    """Runs one exchange and applies the framing rules every answer must meet."""
    deadline = now() + timeout
    try:
        status, received, payload = exchange(method, url, headers, body, limit, deadline)
    except MsgmcpError:
        raise
    except (OSError, http.client.HTTPException, socket.timeout):
        raise NetworkError() from None
    if 300 <= status < 400:
        raise RedirectError(status)
    if len(payload) > limit:
        raise ResponseTooLargeError()
    if "content-encoding" in received:
        raise ProtocolError()
    length = received.get("content-length")
    if length is not None and length != str(len(payload)):
        raise ProtocolError()
    return Response(status, received, payload)


def base_headers(credential: Optional[str]) -> Dict[str, str]:
    headers = {"Accept": "application/json", "Accept-Encoding": "identity", "Cache-Control": "no-store",
               "User-Agent": USER_AGENT}
    if credential is not None:
        headers["Authorization"] = "Bearer " + credential
    return headers


class Transport:
    """Sends one request per call. ``timeout`` is the overall deadline in seconds."""

    def __init__(self, credential: str, timeout: float = DEFAULT_TIMEOUT, connect_timeout: float = 10.0,
                 exchange: Optional[Exchange] = None) -> None:
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not 0 < timeout <= 600:
            raise ValidationError()
        self._credential = credential
        self._timeout = float(timeout)
        self._exchange = exchange or http_exchange(min(float(connect_timeout), self._timeout))

    def __repr__(self) -> str:
        return "Transport(credential=redacted)"

    def request(self, url: str, method: str, body: Optional[bytes] = None,
                idempotency_key: Optional[str] = None, content_type: str = "application/json",
                limit: int = JSON_LIMIT) -> Response:
        headers = base_headers(self._credential)
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        if body is not None:
            headers["Content-Type"] = content_type
            headers["Content-Length"] = str(len(body))
        return exchange_once(self._exchange, method, url, headers, body, limit, self._timeout)

    def json(self, url: str, method: str, expected: Tuple[int, ...], body: Optional[bytes] = None,
             idempotency_key: Optional[str] = None, content_type: str = "application/json",
             known: Optional[frozenset] = None) -> Tuple[int, Any]:
        """A JSON exchange: framing, credential echo, hold and refusal mapping, then the status."""
        response = self.request(url, method, body, idempotency_key, content_type)
        if not JSON_TYPE.fullmatch(response.headers.get("content-type", "")):
            raise ProtocolError()
        value = _json.parse(response.body)
        if self._credential.encode("utf-8") in response.body:
            raise ProtocolError()
        held = pending_approval(response.status, value)
        if held is not None:
            raise held
        if response.status not in expected:
            raise http_error(response.status, value, *(() if known is None else (known,)))
        return response.status, value


def _remaining(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise NetworkError()
    return left
