from strategies.grid import GridStrategy
from core.state import GlobalState, OrderBook
from core.types import OrderSignal


def make_state(price: float) -> GlobalState:
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=price * 0.999,
        bid_qty=1.0, ask_price=price, ask_qty=1.0,
        update_id=1, timestamp=0.0,
    )
    return state


def test_grid_signal_quantity():
    strategy = GridStrategy(
        name="grid_btc", interval=5.0, symbols=["BTCUSDT"],
        upper_price=60000, lower_price=40000, grid_count=20,
        per_grid_usdt=10,
    )
    qty = strategy._calc_quantity(50000.0)
    assert qty == 0.0002


def test_grid_no_signal_when_price_outside():
    strategy = GridStrategy(
        name="grid_btc", interval=5.0, symbols=["BTCUSDT"],
        upper_price=60000, lower_price=40000, grid_count=20,
        per_grid_usdt=10,
    )
    state = make_state(70000)
    signals = strategy.calculate(state)
    assert len(signals) == 0
    GlobalState._reset()


def test_grid_returns_signals():
    strategy = GridStrategy(
        name="grid_btc", interval=5.0, symbols=["BTCUSDT"],
        upper_price=60000, lower_price=40000, grid_count=5,
        per_grid_usdt=10,
    )
    state = make_state(50000)
    signals = strategy.calculate(state)
    for sig in signals:
        assert sig.symbol == "BTCUSDT"
        assert sig.exchange_type == "spot"
        assert sig.order_type == "LIMIT"
    GlobalState._reset()
