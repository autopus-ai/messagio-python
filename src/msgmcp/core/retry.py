"""The retry rule of generated operations.

The contract's x-msgmcp-retry on the descriptor decides whether a call may repeat at all; this
module never looks at the method or the key. Only 429, 5xx and network failures repeat, the key
and the body bytes stay the ones the first attempt sent, and ``max_retries`` 0 is one attempt.
"""

from __future__ import annotations

import random
import time
from typing import Any, Callable, Optional, TypeVar

from .errors import HttpError, MsgmcpError, NetworkError, ValidationError

DEFAULT_MAX_RETRIES = 2
DEFAULT_TOTAL_TIMEOUT = 60.0
MAX_TOTAL_TIMEOUT = 90.0
# A longer Retry-After is not waited out: the failure returns at once, with retry_after.
MAX_RETRY_AFTER_WAIT = 30.0
BACKOFF_BASE = 0.5
BACKOFF_CAP = 8.0

T = TypeVar("T")


class Clock:
    """The monotonic time, sleep and randomness the rule runs on."""

    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def random(self) -> float:
        return random.random()


SYSTEM_CLOCK = Clock()


def _count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 5


class RetryRun:
    """One call: how many attempts it started and when its deadline falls."""

    def __init__(self, op: Any, timeout: float, max_retries: int, total_timeout: float, call_max_retries: Optional[int],
                 clock: Optional[Clock]) -> None:
        wanted = max_retries if call_max_retries is None else call_max_retries
        valid_total = isinstance(total_timeout, (int, float)) and not isinstance(total_timeout, bool) and \
            0 < total_timeout <= MAX_TOTAL_TIMEOUT
        if not _count(wanted) or not valid_total:
            raise ValidationError()
        self.clock = clock or SYSTEM_CLOCK
        self.attempts = 0
        self._timeout = timeout
        self._max_retries = wanted if op.retry in ("safe", "keyed") else 0
        self._deadline = None if self._max_retries == 0 else self.clock.now() + total_timeout

    def begin(self) -> float:
        """Starts an attempt and answers its timeout: what remains of the deadline when shorter."""
        self.attempts += 1
        return self._timeout if self._deadline is None else min(self._timeout, self._deadline - self.clock.now())

    def wait_after(self, error: MsgmcpError) -> Optional[float]:
        """How long to wait before the next attempt, or None when the failure is final."""
        if self.attempts > self._max_retries or not _retryable(error):
            return None
        base = min(BACKOFF_CAP, BACKOFF_BASE * 2 ** (self.attempts - 1))
        wait = base / 2 + self.clock.random() * (base / 2)
        after = getattr(error, "retry_after", None)
        if after is not None:
            wait = max(wait, float(after))
        if wait > MAX_RETRY_AFTER_WAIT or wait >= self._deadline - self.clock.now():
            return None
        return wait

    def expired(self) -> bool:
        return self._deadline is not None and self._deadline - self.clock.now() <= 0

    def drive(self, attempt: Callable[[float], T]) -> T:
        """Runs ``attempt`` until it answers or a failure is final, which then reports the attempts."""
        while True:
            try:
                return attempt(self.begin())
            except MsgmcpError as error:
                error.attempts = self.attempts
                wait = self.wait_after(error)
                if wait is None:
                    raise
                self.clock.sleep(wait)
                if self.expired():
                    raise


def _retryable(error: MsgmcpError) -> bool:
    if isinstance(error, NetworkError):
        return True
    return isinstance(error, HttpError) and (error.status == 429 or (error.status or 0) >= 500) and not error.no_retry


__all__ = ["Clock", "RetryRun", "SYSTEM_CLOCK"]
