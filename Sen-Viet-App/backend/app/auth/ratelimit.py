import math
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """Đếm sự kiện trong cửa sổ trượt, theo khoá. Nằm trong bộ nhớ nên mất khi restart."""

    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = limit
        self._window = window_s
        self._clock = clock
        self._events: dict[str, deque[float]] = {}

    def _live(self, key: str, now: float) -> deque[float] | None:
        events = self._events.get(key)
        if events is None:
            return None
        while events and events[0] <= now - self._window:
            events.popleft()
        if not events:
            del self._events[key]
            return None
        return events

    def retry_after(self, key: str) -> int:
        """0 nếu chưa bị chặn; ngược lại số giây phải chờ."""
        now = self._clock()
        events = self._live(key, now)
        if events is None or len(events) < self._limit:
            return 0
        oldest_that_must_expire = events[len(events) - self._limit]
        return max(1, math.ceil(oldest_that_must_expire + self._window - now))

    def add(self, key: str) -> None:
        self._events.setdefault(key, deque()).append(self._clock())

    def clear(self, key: str) -> None:
        self._events.pop(key, None)
