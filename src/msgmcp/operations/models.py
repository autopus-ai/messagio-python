"""Immutable request and answer values of the API-key client."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .ad_models import AdvertisingComposition, Deferral, MessagePrice

# Composition requests use one of these four types; the reporting axes accept every channel.
REQUEST_TYPES = ("SMS", "LMS", "MMS", "AUTO")
CHANNELS = ("SMS", "LMS", "MMS", "ALIMTALK", "FRIENDTALK", "RCS", "NAVERTALK")
STATES = ("accepted", "dispatching", "provider_accepted", "sent", "delivered", "failed", "delivery_unknown")


@dataclass(frozen=True)
class Composition:
    """One message to a single recipient. ``variables`` fill the body's placeholders."""

    sender_id: str
    recipient: str
    body: str
    classification: str = "TRANSACTIONAL"
    mode: str = "NORMAL"
    requested_type: str = "SMS"
    title: Optional[str] = None
    variables: Mapping[str, str] = field(default_factory=dict)
    asset_id: Optional[str] = None
    # ADVERTISEMENT only (any of them on a TRANSACTIONAL send is a ValidationError); None means
    # the server default: ad_compose "auto", the workspace display name, night_policy "defer".
    ad_compose: Optional[str] = None
    ad_sender_name: Optional[str] = None
    night_policy: Optional[str] = None

    def __repr__(self) -> str:
        return "Composition(redacted)"


@dataclass(frozen=True)
class RecipientVariables:
    recipient: str
    variables: Mapping[str, str] = field(default_factory=dict)

    def __repr__(self) -> str:
        return "RecipientVariables(redacted)"


@dataclass(frozen=True)
class GroupComposition:
    """One request to one to a hundred distinct recipients that each own their variables."""

    sender_id: str
    recipients: Tuple[RecipientVariables, ...]
    body: str
    classification: str = "TRANSACTIONAL"
    mode: str = "NORMAL"
    requested_type: str = "SMS"
    title: Optional[str] = None
    asset_id: Optional[str] = None
    # ADVERTISEMENT only (any of them on a TRANSACTIONAL send is a ValidationError); None means
    # the server default: ad_compose "auto", the workspace display name, night_policy "defer".
    ad_compose: Optional[str] = None
    ad_sender_name: Optional[str] = None
    night_policy: Optional[str] = None

    def __repr__(self) -> str:
        return "GroupComposition(redacted)"


@dataclass(frozen=True)
class MessageFilter:
    """A closed window of at most 31 days; ``start`` and ``end`` must be timezone-aware."""

    start: datetime
    end: datetime
    status: Optional[str] = None
    type: Optional[str] = None


@dataclass(frozen=True)
class Message:
    message_id: str
    state: str
    replayed: bool
    resolved_type: str
    mode: str
    title_bytes: int
    body_bytes: int
    media_count: int
    recipient_mask: str
    # Send answers only: the night deferral, findings, advertising composition and price.
    deferral: Optional[Deferral] = None
    compliance_warnings: Tuple["ComplianceWarning", ...] = ()
    advertising: Optional[AdvertisingComposition] = None
    price: Optional[MessagePrice] = None


@dataclass(frozen=True)
class MessageStatus:
    message_id: str
    state: str
    resolved_type: str
    mode: str
    title_bytes: int
    body_bytes: int
    media_count: int
    recipient_mask: str


@dataclass(frozen=True)
class MessageGroup:
    """An excluded recipient is a status with state "excluded", its mask and empty other fields."""

    replayed: bool
    statuses: Tuple[MessageStatus, ...]
    deferral: Optional[Deferral] = None
    compliance_warnings: Tuple["ComplianceWarning", ...] = ()


@dataclass(frozen=True)
class ComplianceWarning:
    code: str
    severity: str


@dataclass(frozen=True)
class Preview:
    resolved_type: str
    title: str
    body: str
    title_bytes: int
    body_bytes: int
    media_count: int
    composition_digest: str
    compliance_warnings: Tuple[ComplianceWarning, ...] = ()
    ad_keywords: Tuple[str, ...] = ()  # present only with looks_like_advertisement
    advertising: Optional[AdvertisingComposition] = None
    price: Optional[MessagePrice] = None

    def __repr__(self) -> str:
        return "Preview(redacted)"


@dataclass(frozen=True)
class MediaAsset:
    asset_id: str
    mime_type: str
    byte_count: int


@dataclass(frozen=True)
class Money:
    currency: str
    scale: int
    amount_minor: int


@dataclass(frozen=True)
class WalletBalance:
    posted: Money
    held: Money
    available: Money


@dataclass(frozen=True)
class Quote:
    quote_id: str
    product_code: str
    quantity: int
    unit: Money
    total: Money
    expires_at: datetime
    replayed: bool


@dataclass(frozen=True)
class WalletEntry:
    entry_id: str
    delta: Money
    created_at: datetime


@dataclass(frozen=True)
class WalletEntriesPage:
    entries: Tuple[WalletEntry, ...]
    next_cursor: Optional[str]


@dataclass(frozen=True)
class Sender:
    sender_id: str
    sender_mask: str
    registration_status: str
    registration_version: int
    review_state: str
    policy_version: int
    effective_state: str


@dataclass(frozen=True)
class SenderHistoryEntry:
    policy_version: int
    operation: str
    reason: Optional[str]
    registration_status: str
    review_state: str
    effective_state: str


@dataclass(frozen=True)
class SenderHistoryPage:
    events: Tuple[SenderHistoryEntry, ...]
    next_cursor: Optional[str]


@dataclass(frozen=True)
class Suppression:
    suppression_id: str
    sender_id: str
    recipient_mask: str
    source: str
    state: str
    version: int


@dataclass(frozen=True)
class Page:
    """A bounded page of validated JSON rows; pass ``next_cursor`` to request the next one."""

    items: Tuple[Dict[str, Any], ...]
    next_cursor: Optional[str]


@dataclass(frozen=True)
class Download:
    content: bytes
    filename: str
    content_type: str

    def __repr__(self) -> str:
        return f"Download(filename={self.filename!r})"


JsonObject = Dict[str, Any]
JsonList = List[Any]
