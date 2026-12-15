"""The Idempotency-Key of one call.

A required key (the message, billing and workspace writes) is the caller's own, 1-128 visible
ASCII, and a call without one is refused before anything is sent. An optional key (the customer
email writes) is 1-256 visible ASCII when the caller supplies it; when the caller names none the
SDK generates a lowercase UUID v4 for the call. Every attempt of a retried call repeats the key; a
failure after the key is fixed reports it as ``idempotency_key`` so the caller can reconcile, or
call again, with that same key. The idempotency key deduplicates acceptance of a request; it does
not make delivery exactly-once.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from typing import Any, Iterator, Optional

from .errors import MsgmcpError, ValidationError
from .validate import visible

REQUIRED_MAX = 128
OPTIONAL_MAX = 256


def generate() -> str:
    """A fresh lowercase UUID v4 from the operating system's CSPRNG."""
    return str(uuid.uuid4())


def key_for(op: Any, supplied: Optional[str]) -> Optional[str]:
    """The key ``op`` sends: the supplied one (checked), a generated one, or None."""
    mode = op.idempotency
    if mode == "optional":
        return generate() if supplied is None else visible(supplied, OPTIONAL_MAX)
    if mode:
        return visible(supplied, REQUIRED_MAX)
    if supplied is not None:
        raise ValidationError()
    return None


@contextmanager
def reporting(key: Optional[str]) -> Iterator[None]:
    """Reports ``key`` on every failure of the call except a local input refusal."""
    try:
        yield
    except MsgmcpError as error:
        if key is not None and not isinstance(error, ValidationError):
            error.idempotency_key = key
        raise


__all__ = ["OPTIONAL_MAX", "REQUIRED_MAX", "generate", "key_for", "reporting"]
