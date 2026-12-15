"""msgmcp server SDK for Python: API-key client, CRM ingest, identity tokens and webhook checks.

``msgmcp.core`` is the hand-written runtime (transport, origins, errors, strict JSON, request
checks, typed-model codec, operation runtime, webhook verification, CRM ingest, identity
tokens). ``msgmcp.generated`` is generated from the OpenAPI contract: every operation on
``MsgmcpApiClient`` and a typed model for every contract type. ``msgmcp.operations`` keeps the
hand-written ``MsgmcpClient`` conveniences, which delegate to the generated operation specs.
Everything public is re-exported here; generated models stay in ``msgmcp.generated``.
"""

from .core.crm import CrmBatchResult, CrmIngestClient, CrmRejection, CrmSingleResult
from .core.crm_validation import adjust_crm_clock, is_valid_event_name, pii_hint, split_crm_batch, validate_crm_item
from .core.errors import (BodySearchNotEnabledError, DecodeError, ForeignAccessDeniedError, HttpError, MsgmcpError,
                          NetworkError, PostApprovalPendingError, ProtocolError, RedirectError, ResponseTooLargeError,
                          SendAuthRequiredError, ValidationError)
from .core.identity_token import sign_identity_token
from .core.operation import Part
from .core.transport import VERSION as __version__
from .core.webhook import verify_webhook_signature
from .generated import MsgmcpApiClient
from .operations.ad_models import AdvertisingComposition, Deferral, MessagePrice, PriceBefore
from .operations.client import MsgmcpClient
from .operations.models import (ComplianceWarning, Composition, Download, GroupComposition, MediaAsset, Message,
                                MessageFilter, MessageGroup, MessageStatus, Money, Page, Preview, Quote,
                                RecipientVariables, Sender, SenderHistoryEntry, SenderHistoryPage, Suppression,
                                WalletBalance, WalletEntriesPage, WalletEntry)

__all__ = [
    "__version__", "MsgmcpClient", "MsgmcpApiClient", "Part", "RedirectError", "ResponseTooLargeError", "DecodeError",
    "CrmIngestClient", "CrmBatchResult", "CrmRejection", "CrmSingleResult",
    "adjust_crm_clock", "is_valid_event_name", "pii_hint", "split_crm_batch", "validate_crm_item",
    "MsgmcpError", "ValidationError", "HttpError", "NetworkError", "ProtocolError", "BodySearchNotEnabledError",
    "SendAuthRequiredError", "PostApprovalPendingError", "ForeignAccessDeniedError", "sign_identity_token",
    "AdvertisingComposition", "Deferral", "MessagePrice", "PriceBefore",
    "ComplianceWarning", "Composition", "Download", "GroupComposition", "MediaAsset", "Message", "MessageFilter",
    "MessageGroup", "MessageStatus", "Money", "Page", "Preview", "Quote", "RecipientVariables", "Sender",
    "SenderHistoryEntry", "SenderHistoryPage", "Suppression", "WalletBalance", "WalletEntriesPage", "WalletEntry",
    "verify_webhook_signature",
]
