from app.auth.ratelimit import SlidingWindowLimiter


class FakeClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def test_not_blocked_below_limit():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=3, window_s=60, clock=clock)
    for _ in range(2):
        limiter.add("k")
    assert limiter.retry_after("k") == 0


def test_blocks_at_limit_with_retry_after():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_s=60, clock=clock)
    limiter.add("k")
    clock.t += 10
    limiter.add("k")
    clock.t += 5
    assert limiter.retry_after("k") == 45  # sự kiện cũ nhất hết hạn sau 60 - 15 giây


def test_unblocks_after_window():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_s=60, clock=clock)
    limiter.add("k")
    limiter.add("k")
    clock.t += 61
    assert limiter.retry_after("k") == 0


def test_keys_are_independent_and_clear_resets():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=1, window_s=60, clock=clock)
    limiter.add("a")
    assert limiter.retry_after("a") > 0
    assert limiter.retry_after("b") == 0
    limiter.clear("a")
    assert limiter.retry_after("a") == 0
