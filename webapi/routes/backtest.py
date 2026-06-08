import os
import sys
import urllib.request
import json
from flask import Blueprint, jsonify, request

backtest_bp = Blueprint("backtest", __name__)
_last_result = None
BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
DATA_DIR = os.path.join(BASE, "data")


def _find_csv(symbol):
    symbol_lower = symbol.lower()
    if not os.path.isdir(DATA_DIR):
        return None
    for f in os.listdir(DATA_DIR):
        if not f.endswith(".csv") or not f.startswith("spot_"):
            continue
        name = f.replace(".csv", "").lower()
        parts = name.split("_")
        if len(parts) < 3:
            continue
        file_sym = "_".join(parts[1:-1])
        if file_sym == symbol_lower:
            return os.path.join(DATA_DIR, f)
    return None


def _fetch_binance_csv(symbol, interval="1h", limit=2000):
    """Fetch klines from Binance and return a list of Kline objects."""
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
    r = urllib.request.urlopen(url, timeout=10)
    raw = json.loads(r.read())
    sys.path.insert(0, BASE)
    from backtest.data import Kline
    return [
        Kline(
            timestamp=k[0] // 1000,
            open=float(k[1]),
            high=float(k[2]),
            low=float(k[3]),
            close=float(k[4]),
            volume=float(k[5]),
        )
        for k in raw
    ]


@backtest_bp.route("/backtest", methods=["POST"])
def run_backtest():
    global _last_result
    params = request.get_json()
    strategy_name = params.get("strategy", "trend")
    symbol = params.get("symbol", "BTCUSDT")

    sys.path.insert(0, BASE)
    from backtest.data import CsvDataLoader, DataFeed
    from backtest.executor import SimulatedExecutor
    from backtest.engine import BacktestEngine

    # Try local CSV first, fallback to Binance API
    local_csv = _find_csv(symbol)
    if local_csv:
        spots = CsvDataLoader.load(local_csv)
    else:
        spots = _fetch_binance_csv(symbol)

    if strategy_name == "trend":
        from strategies.trend import TrendStrategy
        fast = params.get("fast_ema", 12)
        slow = params.get("slow_ema", 26)
        strategy = TrendStrategy(
            name="trend", interval=60, symbols=[symbol],
            fast_ema=fast, slow_ema=slow, position_size_usdt=10,
        )
    elif strategy_name == "grid":
        from strategies.grid import GridStrategy
        strategy = GridStrategy(
            name="grid", interval=60, symbols=[symbol],
            upper_price=params.get("upper", 64000),
            lower_price=params.get("lower", 58000),
            grid_count=params.get("grid_count", 20),
            per_grid_usdt=10,
        )
    else:
        return jsonify({"ok": False, "error": "unknown strategy"}), 400

    exe = SimulatedExecutor(1000, allow_short=True)
    feed = DataFeed(spots)
    engine = BacktestEngine(feed, [strategy], exe, symbol=symbol)
    report = engine.run()
    _last_result = {
        "initial_balance": report.initial_balance,
        "final_balance": report.final_balance,
        "total_return": report.total_return,
        "total_return_pct": report.total_return_pct,
        "total_trades": report.total_trades,
        "win_rate": report.win_rate,
        "max_drawdown": report.max_drawdown,
        "sharpe_ratio": report.sharpe_ratio,
        "total_fees": report.total_fees,
        "balance_history": report.balance_history,
        "trades": report.trades,
        "klines": [
            {"time": k.timestamp, "open": k.open, "high": k.high, "low": k.low, "close": k.close, "volume": k.volume}
            for k in spots
        ],
    }
    return jsonify({"ok": True, "result": _last_result})


@backtest_bp.route("/backtest/result")
def get_backtest_result():
    if _last_result is None:
        return jsonify({"ok": False, "error": "no result yet"}), 404
    return jsonify({"ok": True, "result": _last_result})
