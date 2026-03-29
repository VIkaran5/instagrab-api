"""
In-memory rate limiter.

Tracks request timestamps per IP and rejects requests
that exceed the configured limit within the time window.
"""

import threading
from time import time
from typing import Dict, List


class RateLimiter:
    """Thread-safe sliding-window rate limiter."""

    def __init__(self, max_requests: int = 10, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window = window_seconds
        self._log: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def is_rate_limited(self, ip: str) -> bool:
        """
        Check if `ip` has exceeded the rate limit.
        Returns True if the request should be rejected.
        """
        now = time()

        with self._lock:
            if ip not in self._log:
                self._log[ip] = []

            # Prune timestamps outside the window
            self._log[ip] = [
                t for t in self._log[ip] if now - t < self.window
            ]

            if len(self._log[ip]) >= self.max_requests:
                return True

            self._log[ip].append(now)
            return False

    def remaining(self, ip: str) -> int:
        """Return how many requests remain for this IP in the current window."""
        now = time()
        with self._lock:
            timestamps = self._log.get(ip, [])
            active = [t for t in timestamps if now - t < self.window]
            return max(0, self.max_requests - len(active))
