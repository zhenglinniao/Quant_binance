from strategies.arbitrage import ArbitrageStrategy
from core.state import GlobalState, OrderBook
from core.types import OrderSignal


def make_state(spot_price: float, future_price: float) -> GlobalState:
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=spot_price * 0.999,
        bid_qty=1.0, ask_price=spot_price, ask_qty=1.0,
        update_id=1, timestamp=0.0,
    )
    state.books["BTCUSDT_UM"] = OrderBook(
        symbol="BTCUSDT", bid_price=future_price * 0.999,
        bid_qty=1.0, ask_price=future_price, ask_qty=1.0,
        update_id=1, timestamp=0.0,
    )
    return state


def test_no_signal_when_spread_normal():
    strategy = ArbitrageStrategy(
        name="arb", interval=10.0, symbols=["BTCUSDT"],
        open_spread=0.5, close_spread=0.1, max_position_usdt=50,
    )
    state = make_state(50000, 50020)
    signals = strategy.calculate(state)
    assert len(signals) == 0
    GlobalState._reset()


def test_open_long_arbitrage_when_spread_wide():
    """Negative spread (future < spot) should trigger long arb"""
    strategy = ArbitrageStrategy(
        name="arb", interval=10.0, symbols=["BTCUSDT"],
        open_spread=0.5, close_spread=0.1, max_position_usdt=50,
    )
    state = make_state(50000, 49700)
    signals = strategy.calculate(state)
    # Should be 2 signals: spot sell + future long
    assert len(signals) == 2
    assert signals[0].side == "SELL"
    assert signals[0].exchange_type == "spot"
    assert signals[1].side == "BUY"
    assert signals[1].exchange_type == "um"
    GlobalState._reset()


def test_open_short_arbitrage_when_spread_wide():
    """Positive spread (future > spot) should trigger short arb"""
    strategy = ArbitrageStrategy(
        name="arb", interval=10.0, symbols=["BTCUSDT"],
        open_spread=0.5, close_spread=0.1, max_position_usdt=50,
    )
    state = make_state(50000, 50300)
    signals = strategy.calculate(state)
    assert len(signals) == 2
    assert signals[0].side == "BUY"
    assert signals[0].exchange_type == "spot"
    assert signals[1].side == "SELL"
    assert signals[1].exchange_type == "um"
    GlobalState._reset()


def test_close_when_spread_narrow():
    strategy = ArbitrageStrategy(
        name="arb", interval=10.0, symbols=["BTCUSDT"],
        open_spread=0.5, close_spread=0.1, max_position_usdt=50,
    )
    # Open position first
    strategy._position_open = True
    strategy._position_side = "LONG_SPOT_SHORT_FUTURE"
    state = make_state(50000, 50030)
    signals = strategy.calculate(state)
    # Spread 0.06% < 0.1% close threshold, should close
    assert len(signals) == 2
    for sig in signals:
        assert sig.meta.get("leg", "").startswith("close_")
    GlobalState._reset()
