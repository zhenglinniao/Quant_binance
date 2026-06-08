from core.state import GlobalState, OrderBook
from strategies.trend import TrendStrategy


def make_book(price: float, update_id: int = 1) -> OrderBook:
    return OrderBook("BTCUSDT", price * 0.999, 1, price, 1, update_id, 0.0)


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
    assert strategy.rsi_period == 14


def test_no_signal_insufficient_data():
    """Fewer than slow_ema+1 prices should produce no signal."""
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        position_size_usdt=10,
    )
    GlobalState._reset()
    state = GlobalState.read()
    for i in range(20):
        state.books["BTCUSDT"] = make_book(100.0, i)
        signals = strategy.calculate(state)
        assert len(signals) == 0, f"unexpected signal at step {i}"
    GlobalState._reset()


def test_buy_on_uptrend():
    """Sustained uptrend should trigger EMA golden cross → BUY."""
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        position_size_usdt=10,
    )
    GlobalState._reset()
    state = GlobalState.read()

    # Feed 26 flat prices (no trend yet)
    for i in range(26):
        state.books["BTCUSDT"] = make_book(50000.0, i)
        signals = strategy.calculate(state)
        assert len(signals) == 0

    # Price jump creates uptrend — fast EMA should cross above slow
    state.books["BTCUSDT"] = make_book(51000.0, 26)
    signals = strategy.calculate(state)
    assert len(signals) == 1
    assert signals[0].side == "BUY"
    assert signals[0].exchange_type == "spot"
    GlobalState._reset()


def test_no_duplicate_buy():
    """After BUY, next call should not generate another BUY."""
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        position_size_usdt=10,
    )
    GlobalState._reset()
    state = GlobalState.read()

    for i in range(26):
        state.books["BTCUSDT"] = make_book(50000.0, i)
        strategy.calculate(state)

    state.books["BTCUSDT"] = make_book(51000.0, 26)
    signals = strategy.calculate(state)
    assert len(signals) == 1  # BUY

    # Same price again — no new signal
    signals2 = strategy.calculate(state)
    assert len(signals2) == 0
    GlobalState._reset()


def test_sell_on_downtrend():
    """After LONG, a sustained downtrend should trigger SELL to close."""
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        position_size_usdt=10,
    )
    GlobalState._reset()
    state = GlobalState.read()

    # Uptrend to enter LONG
    for i in range(26):
        state.books["BTCUSDT"] = make_book(50000.0, i)
        strategy.calculate(state)

    state.books["BTCUSDT"] = make_book(51000.0, 26)
    assert len(strategy.calculate(state)) == 1  # BUY

    # Gradual downtrend — sell signal should fire at some point
    sold = False
    for i in range(27, 80):
        price = 51000.0 - (i - 26) * 50
        state.books["BTCUSDT"] = make_book(max(price, 48000.0), i)
        signals = strategy.calculate(state)
        if signals and signals[0].side == "SELL":
            sold = True
            break

    assert sold, "SELL signal should fire during sustained downtrend"
    GlobalState._reset()
