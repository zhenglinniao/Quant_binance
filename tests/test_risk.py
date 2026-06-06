from core.types import OrderSignal, RiskResult
from core.state import GlobalState, Balance, OrderBook
from risk.middleware import RiskMiddleware


def make_signal(symbol="BTCUSDT", side="BUY", qty=0.001):
    return OrderSignal(
        symbol=symbol, side=side, order_type="MARKET",
        price=None, quantity=qty, exchange_type="spot",
    )


def test_approves_valid_signal():
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})
    risk = RiskMiddleware()
    result = risk.check(make_signal(), state)
    assert result.approved
    GlobalState._reset()


def test_rejects_position_exceeds_pct():
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 100.0}, locked={})
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=50000.0, bid_qty=0.1,
        ask_price=50000.0, ask_qty=0.1, update_id=1, timestamp=0.0,
    )
    risk = RiskMiddleware()
    risk.max_position_pct = 20
    result = risk.check(make_signal(qty=1.0, side="BUY"), state)
    assert not result.approved
    GlobalState._reset()


def test_daily_trade_count():
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})
    risk = RiskMiddleware()
    risk.max_daily_trades = 2
    risk._trade_count = 2
    result = risk.check(make_signal(), state)
    assert not result.approved
    assert "max daily trades" in result.reason
    GlobalState._reset()


def test_min_trade_interval():
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})
    risk = RiskMiddleware()
    risk._last_trade_time["BTCUSDT"] = 9999999999.0
    result = risk.check(make_signal(), state)
    assert not result.approved
    GlobalState._reset()
