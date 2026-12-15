"""The synchronous API-key client: hand-written conveniences over the generated operations.

Each method checks its inputs, then sends through the generated Operation spec of the same
contract operation (route, authority, idempotency, bounds) on ``MsgmcpApiClient`` and projects
the answer. Safe calls retry under the contract's rule (``max_retries=0`` turns that off); after an
ambiguous failure, reconcile with the same persisted idempotency key. ``delivery_unknown`` is a message state, not a retry signal. Public and P5 origins are
separate and explicit; inputs cannot change either authority.
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime
from typing import Any, Dict, Optional, Tuple, Union, overload

from ..core import codec as _json
from . import exports as _exports, inputs as _inputs, reports as _reports, results as _results
from ..core.defaults_generated import DEFAULT_TIMEOUT
from ..core.retry import DEFAULT_MAX_RETRIES, DEFAULT_TOTAL_TIMEOUT, Clock
from ..core.validate import require, visible
from ..core.transport import Transport, origin
from ..generated import MsgmcpApiClient
from .models import (Composition, Download, GroupComposition, MediaAsset, Message, MessageFilter, MessageGroup,
                     Page, Preview, Quote, Sender, SenderHistoryPage, Suppression, WalletBalance, WalletEntriesPage)

_API_KEY = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")


class MsgmcpClient:
    """API-key client for the public customer API and the P5 message API."""

    def __init__(self, public_base_url: str, p5_base_url: str, api_key: str, *, timeout: float = DEFAULT_TIMEOUT,
                 max_retries: int = DEFAULT_MAX_RETRIES, total_timeout: float = DEFAULT_TOTAL_TIMEOUT,
                 clock: Optional[Clock] = None) -> None:
        self._public = origin(public_base_url)
        self._p5 = origin(p5_base_url)
        require(isinstance(api_key, str) and len(api_key) <= 249 and _API_KEY.fullmatch(api_key) is not None)
        self._key = api_key
        self._http = Transport(api_key, timeout)
        self._api = MsgmcpApiClient(public_origin=self._public, p5_origin=self._p5, api_key=api_key, timeout=timeout,
                                    max_retries=max_retries, total_timeout=total_timeout, clock=clock)

    def __repr__(self) -> str:
        return "MsgmcpClient(credentials=redacted)"

    def _send(self, operation: str, path: Optional[Dict[str, str]] = None, query: Optional[Dict[str, str]] = None,
              body: Optional[bytes] = None, idempotency_key: Optional[str] = None,
              content_type: str = "application/json") -> Tuple[int, Any]:
        """One call of the generated spec ``operation`` with already checked, encoded inputs."""
        spec = getattr(self._api, "_op_" + operation)
        return self._api._call_raw(spec, path or {}, query or {}, None if body is None else (body, content_type),
                                   idempotency_key, encoded=True)

    def _get(self, operation: str, path: Optional[Dict[str, str]] = None, query: Optional[Dict[str, str]] = None) -> Any:
        return self._send(operation, path, query)[1]

    # -- P5 message API ---------------------------------------------------------------------

    @overload
    def send(self, message: Composition, idempotency_key: str) -> Message: ...

    @overload
    def send(self, message: GroupComposition, idempotency_key: str) -> MessageGroup: ...

    def send(self, message: Union[Composition, GroupComposition], idempotency_key: str) -> Union[Message, MessageGroup]:
        """POST /v1/messages. Persist the key first; a held send raises PostApprovalPendingError."""
        visible(idempotency_key, 128)
        body = _inputs.composition(message)
        answer = self._send("send", body=body, idempotency_key=idempotency_key)[1]
        return _results.group(answer) if isinstance(message, GroupComposition) else _results.message(answer)

    def preview(self, message: Composition) -> Preview:
        require(isinstance(message, Composition))
        body = _inputs.composition(message)
        return _results.preview(self._send("preview", body=body)[1])

    def get_message(self, message_id: str) -> Message:
        _inputs.segment(message_id)
        return _results.detail(self._get("get_message", {"message_id": message_id}))

    def list_messages(self, *, limit: Optional[int] = None, after_id: Optional[str] = None) -> Page:
        answer = self._get("list_messages", query=_inputs.page(limit, after_id, "after_id"))
        return _reports.page(answer, "messages", "next_after_id")

    def search_messages(self, window: MessageFilter, *, limit: Optional[int] = None, after_id: Optional[str] = None,
                        sort: str = "identifier", body_contains: Optional[str] = None) -> Page:
        """Searches one window. ``body_contains`` needs the workspace's body-search opt-in."""
        values = _inputs.message_filter(window)
        values.update(_inputs.page(limit, after_id, "after_id"))
        require(sort in ("identifier", "recent"))
        if sort == "recent":
            values["sort"] = "recent"
        if body_contains is not None:
            require(isinstance(body_contains, str) and 2 <= len(body_contains) <= 100)
            values["body_contains"] = body_contains
        answer = self._get("search_messages", query=values)
        result = _reports.page(answer, "messages", "next_after_id", sort == "recent")
        for item in result.items:
            _results.protocol(item["resolved_type"] != "MMS" and item["media_count"] == 0)
        return result

    def summarize_messages(self, window: MessageFilter) -> Dict[str, Any]:
        values = _inputs.message_filter(window)
        answer = self._get("summarize_messages", query=values)
        return _reports.summary(answer, values["from"], values["to"])

    def message_metrics(self, until: datetime, *, months: int = 1, type: Optional[str] = None) -> Dict[str, Any]:
        values = {"until": _inputs.time(until), "months": str(_inputs.integer(months, 1, 12))}
        if type is not None:
            require(type in _reports.CHANNELS)
            values["type"] = type
        return _reports.metrics(self._get("message_metrics", query=values), months)

    def aggregate_messages(self, dimension: str, window: MessageFilter) -> Dict[str, Any]:
        require(dimension in ("day", "sender"))
        values = {"dimension": dimension, **_inputs.message_filter(window)}
        answer = self._get("aggregate_messages", query=values)
        return _reports.aggregate(answer, dimension, window.start, window.end)

    def export_messages(self, window: MessageFilter) -> Download:
        url = self._p5 + "/v1/messages/export" + _inputs.query(_inputs.message_filter(window))
        return _exports.download(self._http, self._key, url, "message-results.xlsx")

    def create_media(self, content: bytes, idempotency_key: str) -> MediaAsset:
        """Uploads one JPEG of at most 200,000 bytes as multipart/form-data."""
        visible(idempotency_key, 128)
        require(isinstance(content, (bytes, bytearray)) and 0 < len(content) <= 200000)
        snapshot = bytes(content)
        boundary = "msgmcp-" + secrets.token_hex(16)
        while boundary.encode("ascii") in snapshot:
            boundary = "msgmcp-" + secrets.token_hex(16)
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="media"\r\nContent-Type: image/jpeg\r\n\r\n'
                .encode("ascii") + snapshot + f"\r\n--{boundary}--\r\n".encode("ascii"))
        answer = self._send("create_media", body=body, idempotency_key=idempotency_key, content_type="multipart/form-data; boundary=" + boundary)[1]
        return _results.media(answer)

    def get_media(self, asset_id: str) -> MediaAsset:
        _inputs.segment(asset_id)
        return _results.media(self._get("get_media", {"media_id": asset_id}))

    # -- Public customer API ----------------------------------------------------------------

    def list_senders(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Page:
        answer = self._get("list_senders", query=_inputs.page(limit, cursor, "cursor"))
        return _reports.page(answer, "senders", "next_cursor")

    def create_sender(self, canonical_sender: str) -> Sender:
        require(_inputs.e164(canonical_sender))
        body = _json.write_bytes({"canonical_sender": canonical_sender})
        result = _reports.sender(self._send("create_sender", body=body)[1])
        _results.protocol(result.sender_mask[8:] == canonical_sender[-4:])
        return result

    def get_sender(self, sender_id: str) -> Sender:
        _inputs.segment(sender_id)
        result = _reports.sender(self._get("get_sender", {"sender_id": sender_id}))
        _results.protocol(result.sender_id == sender_id)
        return result

    def list_sender_history(self, sender_id: str, *, limit: Optional[int] = None,
                            cursor: Optional[str] = None) -> SenderHistoryPage:
        _inputs.segment(sender_id)
        answer = self._get("list_sender_history", {"sender_id": sender_id}, _inputs.page(limit, cursor, "cursor"))
        return _reports.sender_history(answer, limit)

    def list_suppressions(self, *, sender_id: Optional[str] = None, limit: Optional[int] = None,
                          cursor: Optional[str] = None) -> Page:
        values = _inputs.page(limit, cursor, "cursor")
        if sender_id is not None:
            values["sender_id"] = visible(sender_id, 128)
        answer = self._get("list_suppressions", query=values)
        result = _reports.page(answer, "suppressions", "next_cursor")
        _results.protocol(len(result.items) <= (limit or 50))
        _results.protocol(sender_id is None or all(row["sender_id"] == sender_id for row in result.items))
        return result

    def create_suppression(self, sender_id: str, recipient: str) -> Suppression:
        visible(sender_id, 128)
        require(_inputs.e164(recipient))
        body = _json.write_bytes({"sender_id": sender_id, "recipient": recipient})
        status, answer = self._send("create_suppression", body=body)
        result = _reports.suppression(answer)
        mask = result.recipient_mask
        _results.protocol(result.sender_id == sender_id and len(mask) == len(recipient) and mask[-4:] == recipient[-4:]
                          and result.state == "ACTIVE"
                          and (status == 200 or (result.source == "customer" and result.version == 1)))
        return result

    def release_suppression(self, suppression_id: str, expected_version: int) -> Suppression:
        _inputs.segment(suppression_id)
        version = _inputs.integer(expected_version, 1, 2 ** 63 - 2)
        body = _json.write_bytes({"expected_version": version})
        result = _reports.suppression(self._send("release_suppression", {"suppression_id": suppression_id},
                                                 body=body)[1])
        _results.protocol(result.suppression_id == suppression_id and result.source == "customer"
                          and result.state == "RELEASED" and result.version == version + 1)
        return result

    def get_wallet_balance(self) -> WalletBalance:
        return _results.wallet(self._get("get_wallet_balance"))

    def get_current_pricing(self) -> Dict[str, Any]:
        return _reports.pricing(self._get("get_current_pricing"))

    def create_quote(self, product_code: str, quantity: int, idempotency_key: str) -> Quote:
        """Prices SMS or LMS; creation does not debit the wallet."""
        visible(idempotency_key, 128)
        require(product_code in _inputs.QUOTE_PRODUCTS)
        _inputs.integer(quantity, 1, 1000000)
        body = _json.write_bytes({"product_code": product_code, "quantity": quantity})
        status, answer = self._send("create_quote", body=body, idempotency_key=idempotency_key)
        return _results.quote(status, answer, product_code, quantity)

    def list_wallet_entries(self, *, limit: Optional[int] = None, cursor: Optional[str] = None,
                            sort: Optional[str] = None, order: Optional[str] = None) -> WalletEntriesPage:
        """One ledger page sorted by ``sort`` ("created_at" or None) in ``order`` ("asc", "desc" or None for newest
        first). A cursor only continues the sort and order it was made for."""
        answer = self._get("list_wallet_entries", query=_inputs.wallet_page(limit, cursor, sort, order))
        return _results.wallet_entries(answer, limit)

    def export_wallet_entries(self, start: datetime, until: datetime) -> Download:
        values = _inputs.message_filter(MessageFilter(start, until))
        query = _inputs.query({"from": values["from"], "until": values["to"]})
        return _exports.download(self._http, self._key, self._public + "/v1/wallet/entries/export" + query,
                                 "wallet-ledger.xlsx")
