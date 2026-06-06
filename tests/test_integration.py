import asyncio
import pytest
from core.state import GlobalState
from core.types import OrderSignal
from risk.middleware import RiskMiddleware
from execution.rate_limiter import RateLimiter, TokenBucket


def test_full_signal_flow():
    state = GlobalState.read()
    from core.state import Balance
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})

    risk = RiskMiddleware()
    signal = OrderSignal(
        symbol="BTCUSDT", side="BUY", order_type="MARKET",
        price=None, quantity=0.001, exchange_type="spot",
    )

    result = risk.check(signal, state)
    assert result.approved

    limiter = RateLimiter()
    assert limiter.check("order") is True

    GlobalState._reset()


def test_token_bucket_end_to_end():
    bucket = TokenBucket(rate=100, burst=5)
    for _ in range(5):
        assert bucket.consume() is True
    assert bucket.consume() is False
