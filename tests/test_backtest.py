from __future__ import annotations
import pytest
from core.state import GlobalState, OrderBook, Balance
from core.types import OrderSignal
from backtest.data import Kline, DataFeed, CsvDataLoader, SyntheticDataGenerator
from backtest.executor import SimulatedExecutor
from backtest.engine import BacktestEngine
from backtest.report import BacktestReport


# ── Data Layer ──────────────────────────────────────────────────────────────

def test_synthetic_data_length():
    klines = SyntheticDataGenerator.generate(start_price=100, days=1, interval_minutes=1)
    assert len(klines) == 1440  # 1 day * 24h * 60min


def test_synthetic_data_starts_at_price():
    klines = SyntheticDataGenerator.generate(start_price=50000, days=1, interval_minutes=60)
    assert klines[0].open == 50000


def test_data_feed_iteration():
    klines = [Kline(1000, 10, 11, 9, 10, 100), Kline(2000, 11, 12, 10, 11, 200)]
    feed = DataFeed(klines)
    items = list(feed)
    assert len(items) == 2
    assert items[0].close == 10
    assert items[1].close == 11


def test_data_feed_current():
    klines = [Kline(1000, 10, 11, 9, 10, 100)]
    feed = DataFeed(klines)
    assert feed.current is None
    next(feed)
    assert feed.current is not None
    assert feed.current.close == 10


def test_csv_roundtrip(tmp_path):
    original = SyntheticDataGenerator.generate(start_price=100, days=0.01, interval_minutes=1)
    path = tmp_path / "test_data.csv"
    CsvDataLoader.save(str(path), original)
    loaded = CsvDataLoader.load(str(path))
    assert len(loaded) == len(original)
    assert loaded[0].close == original[0].close


def test_generate_pair_different_symbols():
    spot, future = SyntheticDataGenerator.generate_pair(
        start_spot=50000, days=1, interval_minutes=60
    )
    assert len(spot) == len(future)
    assert spot[0].close != future[0].close  # basis should create difference


def test_synthetic_data_non_zero_volume():
    klines = SyntheticDataGenerator.generate(days=1, interval_minutes=60)
    for k in klines:
        assert k.volume > 0


# ── SimulatedExecutor ──────────────────────────────────────────────────────

def test_executor_buy():
    GlobalState._reset()
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook("BTCUSDT", 49950, 1, 50000, 1, 1, 0)
    state.balances["spot"] = Balance(total={"USDT": 1000}, locked={})

    exe = SimulatedExecutor(initial_balance=1000)
    sig = OrderSignal("BTCUSDT", "BUY", "MARKET", None, 0.01, "spot")

    import asyncio
    result = asyncio.run(exe.submit_order(sig))
    assert result.ok
    assert exe.balance < 1000
    assert exe.positions.get("BTCUSDT") == 0.01
    GlobalState._reset()


def test_executor_sell():
    GlobalState._reset()
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook("BTCUSDT", 50000, 1, 50100, 1, 1, 0)

    exe = SimulatedExecutor(initial_balance=500)
    exe.positions["BTCUSDT"] = 0.01
    sig = OrderSignal("BTCUSDT", "SELL", "MARKET", None, 0.01, "spot")

    import asyncio
    result = asyncio.run(exe.submit_order(sig))
    assert result.ok
    assert exe.positions.get("BTCUSDT", 0) == 0
    assert exe.balance > 500  # sold at profit (50100 > 50000 * 0.999 bid)
    GlobalState._reset()


def test_executor_insufficient_balance():
    GlobalState._reset()
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook("BTCUSDT", 49950, 1, 50000, 1, 1, 0)

    exe = SimulatedExecutor(initial_balance=1)
    sig = OrderSignal("BTCUSDT", "BUY", "MARKET", None, 1.0, "spot")

    import asyncio
    result = asyncio.run(exe.submit_order(sig))
    assert not result.ok
    assert result.reason == "insufficient_balance"
    GlobalState._reset()


def test_executor_insufficient_position():
    GlobalState._reset()
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook("BTCUSDT", 49950, 1, 50000, 1, 1, 0)

    exe = SimulatedExecutor()
    sig = OrderSignal("BTCUSDT", "SELL", "MARKET", None, 1.0, "spot")

    import asyncio
    result = asyncio.run(exe.submit_order(sig))
    assert not result.ok
    assert result.reason == "insufficient_position"
    GlobalState._reset()


def test_executor_deducts_fees():
    GlobalState._reset()
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook("BTCUSDT", 49950, 1, 50000, 1, 1, 0)

    exe = SimulatedExecutor(initial_balance=1000)
    sig = OrderSignal("BTCUSDT", "BUY", "MARKET", None, 0.01, "spot")

    import asyncio
    result = asyncio.run(exe.submit_order(sig))
    assert result.ok

    fee = result.value.commission
    assert fee > 0
    assert exe.balance == 1000 - (0.01 * 50000) - fee
    GlobalState._reset()


def test_executor_reset():
    exe = SimulatedExecutor(initial_balance=1000)
    exe.balance = 500
    exe.positions["BTCUSDT"] = 0.5
    exe.trades.append({"dummy": True})
    exe.reset()
    assert exe.balance == 1000
    assert len(exe.positions) == 0
    assert len(exe.trades) == 0


# ── BacktestEngine ─────────────────────────────────────────────────────────

def test_engine_with_trend_strategy():
    from strategies.trend import TrendStrategy

    GlobalState._reset()
    klines = SyntheticDataGenerator.generate(start_price=50000, days=60, interval_minutes=60)
    feed = DataFeed(klines)
    strategy = TrendStrategy(
        name="trend", interval=60, symbols=["BTCUSDT"],
        position_size_usdt=10,
    )
    executor = SimulatedExecutor(initial_balance=1000)
    engine = BacktestEngine(feed, [strategy], executor, symbol="BTCUSDT")

    report = engine.run()

    assert isinstance(report, BacktestReport)
    assert report.total_trades > 0
    assert report.total_fees > 0
    assert report.total_return != 0  # will have traded
    GlobalState._reset()


def test_engine_with_arbitrage_strategy():
    from strategies.arbitrage import ArbitrageStrategy

    GlobalState._reset()
    spot, future = SyntheticDataGenerator.generate_pair(
        start_spot=50000, days=3, interval_minutes=60,
        basis_mean=0.01, basis_std=0.02,
    )
    spot_feed = DataFeed(spot)
    future_feed = DataFeed(future)

    strategy = ArbitrageStrategy(
        name="arb", interval=10, symbols=["BTCUSDT"],
        open_spread=0.3, close_spread=0.1, max_position_usdt=50,
    )
    executor = SimulatedExecutor(initial_balance=1000)
    engine = BacktestEngine(
        spot_feed, [strategy], executor,
        symbol="BTCUSDT",
        future_symbol="BTCUSDT_UM",
        future_feed=future_feed,
    )

    report = engine.run()

    assert isinstance(report, BacktestReport)
    assert report.total_trades > 0
    GlobalState._reset()


# ── BacktestReport ─────────────────────────────────────────────────────────

def test_report_empty():
    report = BacktestReport(
        initial_balance=1000, final_balance=1000,
        positions={}, trades=[],
        balance_history=[1000], price_history=[50000],
    )
    assert report.total_trades == 0
    assert report.win_rate == 0.0
    assert report.max_drawdown == 0.0
    assert report.sharpe_ratio == 0.0


def test_report_with_trades():
    report = BacktestReport(
        initial_balance=1000,
        final_balance=1100,
        positions={},
        trades=[
            {"side": "BUY", "cost": 500, "fee": 0.5, "symbol": "BTCUSDT",
             "price": 50000, "quantity": 0.01, "exchange_type": "spot",
             "order_type": "MARKET", "meta": {}, "timestamp": 1000},
            {"side": "SELL", "cost": 550, "fee": 0.55, "symbol": "BTCUSDT",
             "price": 55000, "quantity": 0.01, "exchange_type": "spot",
             "order_type": "MARKET", "meta": {}, "timestamp": 2000},
        ],
        balance_history=[1000, 1050, 1100],
        price_history=[50000, 52000, 55000],
    )
    assert report.total_return == 100
    assert report.total_return_pct == 10.0
    assert report.total_trades == 2
    assert report.win_rate == 100.0
    assert report.max_drawdown == 0.0


def test_report_summary():
    report = BacktestReport(
        initial_balance=1000, final_balance=1050,
        positions={}, trades=[],
        balance_history=[1000, 1020, 1050],
        price_history=[50000, 51000, 52000],
    )
    summary = report.summary()
    assert "$1,000" in summary or "1000" in summary
    assert "$1,050" in summary or "1050" in summary
    assert "Backtest Report" in summary
