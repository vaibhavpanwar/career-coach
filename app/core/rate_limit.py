import threading
import time

from app.core.errors import AppError


class FixedWindowRateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # key -> (window_start_epoch, count)
        self._buckets: dict[str, tuple[float, int]] = {}

    def check(self, key: str, *, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        with self._lock:
            start, count = self._buckets.get(key, (now, 0))
            if now - start >= window_seconds:
                start, count = now, 0
            count += 1
            self._buckets[key] = (start, count)
            if count > limit:
                retry_after = int(window_seconds - (now - start)) + 1
                raise AppError(
                    "Too many requests. Slow down.",
                    code="RATE_LIMITED",
                    status_code=429,
                    details={"retry_after_seconds": retry_after},
                    retryable=True,
                )


limiter = FixedWindowRateLimiter()
