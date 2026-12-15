"""Identity tokens a device presents with a publishable ingest key.

The customer's backend signs with the workspace identity secret; the device holds only the
token. The format is the contract's identity_token: a compact HS256 JWS whose header is exactly
{"alg","kid"} and whose claims are exactly {"wid","sub","iat","exp"}, in that order, without
whitespace, so every SDK emits byte-identical tokens for the same input.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import time
from datetime import datetime
from typing import Optional, Union

from . import codec as _json
from .validate import require
from .crm_validation import USER_ID

MAX_TTL = 604800
_SECRET = re.compile(r"msk_id_[A-Za-z0-9_-]{43}")
_KID = re.compile(r"ik_[0-9a-f]{16}")
_WORKSPACE = re.compile(r"[!-~]{1,128}")


def _segment(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def sign_identity_token(external_id: str, workspace_id: str, ttl: int, secret: str, kid: str, *,
                        issued_at: Optional[Union[int, datetime]] = None) -> str:
    """Signs a token for ``external_id``; ``ttl`` is whole seconds from 1 to 604800.

    The HMAC key is the UTF-8 bytes of the whole secret, prefix included. The secret never
    appears in an error.
    """
    require(isinstance(secret, str) and _SECRET.fullmatch(secret) is not None)
    require(isinstance(kid, str) and _KID.fullmatch(kid) is not None)
    require(isinstance(external_id, str) and USER_ID.fullmatch(external_id) is not None)
    require(isinstance(workspace_id, str) and _WORKSPACE.fullmatch(workspace_id) is not None)
    require(isinstance(ttl, int) and not isinstance(ttl, bool) and 1 <= ttl <= MAX_TTL)
    if issued_at is None:
        iat = int(time.time())
    elif isinstance(issued_at, datetime):
        require(issued_at.tzinfo is not None)
        iat = int(issued_at.timestamp())
    else:
        require(isinstance(issued_at, int) and not isinstance(issued_at, bool))
        iat = issued_at
    require(0 <= iat < 2 ** 53 - ttl)
    header = _segment(_json.write_bytes({"alg": "HS256", "kid": kid}))
    claims = _segment(_json.write_bytes({"wid": workspace_id, "sub": external_id, "iat": iat, "exp": iat + ttl}))
    signing = f"{header}.{claims}"
    signature = hmac.new(secret.encode("utf-8"), signing.encode("ascii"), hashlib.sha256).digest()
    return f"{signing}.{_segment(signature)}"
