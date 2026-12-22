"""
A second line of defense, behind the limits of the BFF. Each instance counts on its own,
in memory, so this stops floods and loops. What has to be exact is counted in the
database.
"""

import os
import time

from fastapi import HTTPException, Request, status

MAX_KEYS = 10_000


class RateLimit:
    def __init__(self, times: int, seconds: int = 60):
        self.times = times
        self.seconds = seconds
        self._windows: dict[str, tuple[float, int]] = {}
        """When each key starts again, and how many times it was used until then"""

    def consume(self, key: str) -> None:
        """Counts one use, and refuses it when there were too many."""
        now = time.monotonic()
        ends_at, used = self._windows.get(key, (0, 0))
        if now >= ends_at:
            self._make_room(now)
            ends_at, used = now + self.seconds, 0
        if used >= self.times:
            wait = int(ends_at - now) + 1
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Too many requests. Wait {wait} seconds.",
                headers={"Retry-After": str(wait)},
            )
        self._windows[key] = (ends_at, used + 1)

    def _make_room(self, now: float) -> None:
        if len(self._windows) < MAX_KEYS:
            return
        self._windows = {k: v for k, v in self._windows.items() if v[0] > now}
        if len(self._windows) >= MAX_KEYS:
            self._windows.clear()


def address_of(request: Request) -> str:
    # Vercel sets this one and replaces what the client sends. Elsewhere it can be a lie.
    if os.getenv("VERCEL") and "x-real-ip" in request.headers:
        return request.headers["x-real-ip"]
    return request.client.host if request.client else "unknown"


WRONG_KEYS = RateLimit(20)
"""From one address"""
REQUESTS = RateLimit(600)
"""From all the accounts, as only the Orch calls this service"""


def requests_limit_dependency() -> None:
    """Goes after the one that checks the API-KEY."""
    REQUESTS.consume("")
