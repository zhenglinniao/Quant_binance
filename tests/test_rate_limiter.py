import time
from execution.rate_limiter import TokenBucket, RateLimiter


def test_token_bucket_consume():
    bucket = TokenBucket(rate=10, burst=5)
    assert bucket.available == 5
    assert bucket.consume() is True
    assert bucket.available == 4


def test_token_bucket_empty():
    bucket = TokenBucket(rate=10, burst=1)
    assert bucket.consume() is True
    assert bucket.consume() is False
    assert bucket.available == 0


def test_token_bucket_refill():
    bucket = TokenBucket(rate=100, burst=10)
    bucket.consume(10)
    assert bucket.consume() is False
    time.sleep(0.02)
    assert bucket.consume() is True


def test_rate_limiter_endpoints():
    limiter = RateLimiter()
    assert limiter.check("order") is True
    assert limiter.check("order") is True


def test_consume_with_weight():
    bucket = TokenBucket(rate=10, burst=10)
    assert bucket.consume(weight=3) is True
    assert bucket.available == 7
    assert bucket.consume(weight=8) is False
