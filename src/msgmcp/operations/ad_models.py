"""Advertising answer values: the server's composition of an ADVERTISEMENT, its price and the
night deferral (ad-optout contract section 3)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

# The contract's compliance_warning enum in answer order (contracts/v1 message-composition).
WARNING_CODES = ("ad_prefix_missing", "ad_optout_missing", "ad_sender_missing", "ad_night_window",
                 "ad_label_changed_type", "ad_night_deferred", "looks_like_advertisement")
AD_COMPOSE_MODES = ("auto", "manual")
NIGHT_POLICIES = ("defer", "refuse", "allow")
LABEL_FIXES = ("exact", "leading_space_removed", "lookalike_replaced", "inserted")


@dataclass(frozen=True)
class Deferral:
    """An advertising send asked inside 20:50-08:01 KST and reserved for the next 08:01."""

    status: str
    scheduled_at: datetime
    deferred_from: datetime


@dataclass(frozen=True)
class AdvertisingComposition:
    """What the server did to an ADVERTISEMENT: rendered_prefix and rendered_suffix are the exact
    text put before and after the member's body; added_bytes may be negative."""

    applied: bool
    title_label_fix: str
    sender_inserted: bool
    footer_appended: bool
    rendered_prefix: str
    rendered_suffix: str
    added_bytes: int
    compose: Optional[str] = None
    sender_name: Optional[str] = None
    opt_out_number: Optional[str] = None
    label_fix: Optional[str] = None
    type_before: Optional[str] = None
    type_after: Optional[str] = None


@dataclass(frozen=True)
class PriceBefore:
    resolved_type: str
    unit_minor: Optional[int] = None


@dataclass(frozen=True)
class MessagePrice:
    """KRW minor units (scale 2); unit and cost are None while the product has no published rate,
    and ``before`` is set only when the advertising text changed the type."""

    resolved_type: str
    unit_minor: Optional[int] = None
    cost_minor: Optional[int] = None
    before: Optional[PriceBefore] = None
