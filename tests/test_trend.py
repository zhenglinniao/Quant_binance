from strategies.trend import TrendStrategy
from core.state import GlobalState
from core.types import OrderSignal


def test_no_signal_without_book():
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        fast_ema=12, slow_ema=26, rsi_period=14,
        position_size_usdt=10,
    )
    GlobalState._reset()
    state = GlobalState.read()
    signals = strategy.calculate(state)
    assert len(signals) == 0
    GlobalState._reset()


def test_config_params():
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        fast_ema=12, slow_ema=26, rsi_period=14,
        position_size_usdt=10,
    )
    assert strategy.fast_ema == 12
    assert strategy.slow_ema == 26


def test_entry_signal_with_book_data():
    from core.state import OrderBook, Balance
    GlobalState._reset()
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        position_size_usdt=10,
    )
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=50000, bid_qty=1,
        ask_price=50010, ask_qty=1, update_id=1, timestamp=0,
    )
    state.balances["spot"] = Balance(total={"USDT": 100}, locked={})
    # First call should generate entry signal
    signals = strategy.calculate(state)
    assert len(signals) == 1
    assert signals[0].side == "BUY"
    assert signals[0].exchange_type == "spot"
    # Second call should not generate duplicate
    signals2 = strategy.calculate(state)
    assert len(signals2) == 0
    GlobalState._reset()
