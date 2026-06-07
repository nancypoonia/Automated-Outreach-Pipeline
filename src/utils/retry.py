from __future__ import annotations

import random

from tenacity.wait import wait_base


class HeaderAwareWait(wait_base):
    def __init__(self, multiplier: float, max_wait: int) -> None:
        self.multiplier = multiplier
        self.max_wait = max_wait

    def __call__(self, retry_state) -> float:
        exception = retry_state.outcome.exception() if retry_state.outcome else None
        if exception is not None:
            retry_after = getattr(exception, "retry_after", None)
            if retry_after:
                return min(float(retry_after), float(self.max_wait))

        base = min(self.multiplier * (2 ** (retry_state.attempt_number - 1)), self.max_wait)
        jitter = random.uniform(0, min(1.0, self.max_wait / 10))
        return min(base + jitter, float(self.max_wait))
