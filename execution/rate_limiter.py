import time


class TokenBucket:
    def __init__(self, rate: float, burst: int):
        self.rate = rate
        self.capacity = burst
        self.tokens = float(burst)
        self.last_refill = time.monotonic()

    @property
    def available(self) -> float:
        self._refill()
        return self.tokens

    def consume(self, weight: int = 1) -> bool:
        self._refill()
        if self.tokens >= weight:
            self.tokens -= weight
            return True
        return False

    def _refill(self):
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_refill = now


class RateLimiter:
    def __init__(self):
        self.buckets = {
            "order": TokenBucket(rate=10, burst=20),
            "cancel": TokenBucket(rate=10, burst=20),
            "query": TokenBucket(rate=40, burst=80),
            "batch_order": TokenBucket(rate=5, burst=10),
        }

    def check(self, endpoint: str, weight: int = 1) -> bool:
        bucket = self.buckets.get(endpoint)
        if bucket is None:
            return True
        return bucket.consume(weight)
