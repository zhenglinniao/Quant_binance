"""Background strategy runners using threading + TradeService."""
from __future__ import annotations

import json
import time
import logging
import threading
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from webapi.trade_service import _Simulator, get_trade_service

logger = logging.getLogger("quantdinger.strategy_runner")

BINANCE_API = "https://api.binance.com/api/v3"


# ── helpers ──────────────────────────────────────────────


def _fetch_klines(symbol: str, interval: str = "1h", limit: int = 100) -> list[dict]:
    url = f"{BINANCE_API}/klines?symbol={symbol}&interval={interval}&limit={limit}"
    r = urllib.request.urlopen(url, timeout=10)
    raw = json.loads(r.read())
    return [
        {"time": k[0] // 1000, "open": float(k[1]), "high": float(k[2]),
         "low": float(k[3]), "close": float(k[4]), "volume": float(k[5])}
        for k in raw
    ]


def _fetch_ticker(symbol: str) -> float | None:
    try:
        url = f"{BINANCE_API}/ticker/price?symbol={symbol}"
        r = urllib.request.urlopen(url, timeout=5)
        return float(json.loads(r.read())["price"])
    except Exception:
        return None


def _ema(prices: list[float], period: int) -> float:
    if len(prices) < period:
        return 0.0
    k = 2.0 / (period + 1)
    ema = sum(prices[:period]) / period
    for p in prices[period:]:
        ema = p * k + ema * (1 - k)
    return ema


def _rsi(prices: list[float], period: int) -> float:
    if len(prices) < period + 1:
        return 50.0
    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    avg_gain = sum(c for c in changes[:period] if c > 0) / period
    avg_loss = sum(-c for c in changes[:period] if c < 0) / period
    for c in changes[period:]:
        gain = max(0, c)
        loss = max(0, -c)
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
    if avg_loss == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


# ── runner base ──────────────────────────────────────────


@dataclass
class RunnerStatus:
    running: bool = False
    last_run: float = 0.0
    last_signal: str = ""
    last_price: float = 0.0
    trades: int = 0
    errors: int = 0
    message: str = ""


class BaseRunner:
    """Base class for strategy runners. Runs in a background thread."""

    def __init__(self, name: str, interval: int, symbols: list[str],
                 mode: str = "simulated", short_name: str = ""):
        self.name = name
        self.short_name = short_name or name
        self.interval = interval
        self.symbols = symbols
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.status = RunnerStatus()
        self.sim = _Simulator()  # per-runner simulated account
        self._mode = mode  # 'real' or 'simulated', hardcoded at construction

    def start(self) -> str | None:
        if self._thread and self._thread.is_alive():
            return "already running"
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.status.running = True
        self.status.message = f"running ({self._mode})"
        logger.info("Strategy %s started (mode=%s interval=%ds)", self.name, self._mode, self.interval)
        return None

    def stop(self) -> None:
        self._stop.set()
        self.status.running = False
        self.status.message = "stopped"
        logger.info("Strategy %s stopped", self.name)

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _execute_trade(self, symbol: str, side: str, qty: float, price: float | None = None) -> dict:
        """Execute a trade. Real → Binance only. Sim → per-runner simulator at given price."""
        if self._mode == "real":
            trade_svc = get_trade_service()
            if trade_svc.binance:
                try:
                    return trade_svc.binance.execute_market_order(symbol, side, qty)
                except Exception as e:
                    return {"ok": False, "error": str(e), "status": "REJECTED"}
            return {"ok": False, "error": "Binance 未连接", "status": "REJECTED"}
        # Simulated mode: per-runner simulator (never touches Binance)
        if price is None:
            price = _fetch_ticker(symbol) or 60000.0
        o = self.sim.execute(symbol, side, qty, price)
        return {
            "ok": o.status == "FILLED",
            "order_id": o.order_id,
            "symbol": o.symbol,
            "side": o.side,
            "quantity": o.quantity,
            "price": o.price,
            "cost": o.quantity * o.price,
            "fee": o.quantity * o.price * 0.001,
            "status": o.status,
            "created_at": o.created_at,
            "fallback": True,
        }

    def get_portfolio(self) -> dict:
        """Return per-runner portfolio. Real mode → Binance. Sim mode → local simulator."""
        trade_svc = get_trade_service()
        if self._mode == "real" and trade_svc.binance:
            try:
                return trade_svc.binance.get_portfolio()
            except Exception as e:
                return {"error": str(e), "balance": 0, "total_equity": 0, "positions": []}
        # Simulated mode: per-runner simulator
        total_equity = self.sim.balance
        pos_list = []
        for sym, pos in self.sim.positions.items():
            price = _fetch_ticker(sym) or 60000.0
            value = pos.quantity * price
            total_equity += value
            pos_list.append({
                "symbol": sym, "side": pos.side, "quantity": pos.quantity,
                "entry_price": round(pos.entry_price, 2),
                "current_price": round(price, 2),
                "unrealized_pnl": round((price - pos.entry_price) * pos.quantity, 2),
                "pnl_pct": round((price - pos.entry_price) / pos.entry_price * 100, 2),
                "market_value": round(value, 2),
            })
        return {
            "total_equity": round(total_equity, 2),
            "balance": round(self.sim.balance, 2),
            "initial_balance": 1000,
            "total_return": round(total_equity - 1000, 2),
            "total_return_pct": round((total_equity - 1000) / 1000 * 100, 2),
            "positions": pos_list,
        }

    def get_trades(self, limit: int = 50) -> list[dict]:
        """Return per-runner trade history. Real mode → Binance. Sim mode → local simulator."""
        trade_svc = get_trade_service()
        if self._mode == "real" and trade_svc.binance:
            try:
                trades = []
                for sym in self.symbols:
                    trades.extend(trade_svc.binance.get_trade_history(symbol=sym, limit=limit))
                trades.sort(key=lambda x: x.get("created_at", 0), reverse=True)
                return trades[:limit]
            except Exception:
                return []
        # Simulated mode
        return [
            {
                "order_id": o.order_id, "symbol": o.symbol, "side": o.side,
                "quantity": o.quantity, "price": o.price, "status": o.status,
                "created_at": o.created_at,
            }
            for o in self.sim.orders[-limit:]
        ]

    def _loop(self):
        raise NotImplementedError

    def get_info(self) -> dict:
        trade_svc = get_trade_service()
        if self._mode == "real":
            # Real mode: show Binance account data
            portfolio = {}
            if trade_svc.binance:
                try:
                    portfolio = trade_svc.binance.get_portfolio()
                except Exception:
                    pass
            total_equity = portfolio.get("total_equity", 0)
            info = {
                "name": self.name,
                "short_name": self.short_name,
                "mode": self._mode,
                "interval": self.interval,
                "symbols": self.symbols,
                "running": self.is_running,
                "balance": round(total_equity, 2),
                "pnl": 0, "pnl_pct": 0,
                "status": {
                    "last_run": self.status.last_run,
                    "last_signal": self.status.last_signal,
                    "last_price": self.status.last_price,
                    "trades": self.status.trades,
                    "errors": self.status.errors,
                    "message": self.status.message,
                },
            }
        else:
            # Simulated mode: compute P&L from per-runner simulator
            total_equity = self.sim.balance
            for sym, pos in self.sim.positions.items():
                price = _fetch_ticker(sym) or 60000.0
                total_equity += pos.quantity * price
            pnl = total_equity - 1000
            info = {
                "name": self.name,
                "short_name": self.short_name,
                "mode": self._mode,
                "interval": self.interval,
                "symbols": self.symbols,
                "running": self.is_running,
                "balance": round(self.sim.balance, 2),
                "pnl": round(pnl, 2),
                "pnl_pct": round(pnl / 1000 * 100, 2),
                "status": {
                    "last_run": self.status.last_run,
                    "last_signal": self.status.last_signal,
                    "last_price": self.status.last_price,
                    "trades": self.status.trades,
                    "errors": self.status.errors,
                    "message": self.status.message,
                },
            }
        self._extend_info(info)
        return info

    def _extend_info(self, info: dict):
        """Subclasses can add extra fields."""


# ── trend runner ─────────────────────────────────────────


class TrendRunner(BaseRunner):
    """EMA crossover + RSI trend strategy runner."""

    def __init__(self, name: str, interval: int, symbols: list[str],
                 fast_ema: int = 12, slow_ema: int = 26,
                 rsi_period: int = 14, position_size_usdt: float = 10,
                 mode: str = "simulated", short_name: str = ""):
        super().__init__(name, interval, symbols, mode=mode, short_name=short_name)
        self.fast_ema = fast_ema
        self.slow_ema = slow_ema
        self.rsi_period = rsi_period
        self.position_size_usdt = position_size_usdt
        self._position: dict[str, str | None] = {s: None for s in symbols}
        self._filled_qty: dict[str, float] = {}  # actual filled qty per symbol

    def _extend_info(self, info: dict):
        info["position"] = self._position

    def _loop(self):
        while not self._stop.is_set():
            try:
                for symbol in self.symbols:
                    klines = _fetch_klines(symbol, interval="1h", limit=self.slow_ema + 20)
                    if len(klines) < self.slow_ema:
                        continue

                    prices = [k["close"] for k in klines]
                    fast = _ema(prices, self.fast_ema)
                    slow = _ema(prices, self.slow_ema)
                    prev_fast = _ema(prices[:-1], self.fast_ema)
                    prev_slow = _ema(prices[:-1], self.slow_ema)
                    rsi_val = _rsi(prices, self.rsi_period)
                    current_price = prices[-1]

                    self.status.last_price = current_price
                    self.status.last_run = time.time()

                    pos = self._position.get(symbol)
                    gc = prev_fast <= prev_slow and fast > slow
                    dc = prev_fast >= prev_slow and fast < slow

                    if pos is None:
                        # LONG entry on golden cross with RSI confirmation
                        if gc and rsi_val > 50:
                            qty = round(self.position_size_usdt / current_price, 6)
                            result = self._execute_trade(symbol, "BUY", qty)
                            if result.get("ok"):
                                self._position[symbol] = "LONG"
                                self._filled_qty[symbol] = result.get("quantity", qty)
                                self.status.last_signal = f"BUY LONG (EMA金叉 RSI={rsi_val:.0f})"
                                self.status.trades += 1
                            else:
                                self.status.last_signal = f"BUY FAIL: {result.get('error', '')}"
                        # SHORT entry only in simulated mode (spot can't short)
                        elif dc and rsi_val < 50 and self._mode == "simulated":
                            qty = round(self.position_size_usdt / current_price, 6)
                            result = self._execute_trade(symbol, "SELL", qty)
                            if result.get("ok"):
                                self._position[symbol] = "SHORT"
                                self._filled_qty[symbol] = result.get("quantity", qty)
                                self.status.last_signal = f"SELL SHORT (EMA死叉 RSI={rsi_val:.0f})"
                                self.status.trades += 1
                            else:
                                self.status.last_signal = f"SELL FAIL: {result.get('error', '')}"
                    elif pos == "LONG" and dc:
                        # Exit LONG using actual filled quantity
                        qty = self._filled_qty.get(symbol, round(self.position_size_usdt / current_price, 6))
                        result = self._execute_trade(symbol, "SELL", qty)
                        if result.get("ok"):
                            self._position[symbol] = None
                            self._filled_qty.pop(symbol, None)
                            self.status.last_signal = "SELL EXIT (EMA死叉)"
                            self.status.trades += 1
                    elif pos == "SHORT" and gc:
                        # Exit SHORT only in simulated mode
                        qty = self._filled_qty.get(symbol, round(self.position_size_usdt / current_price, 6))
                        result = self._execute_trade(symbol, "BUY", qty)
                        if result.get("ok"):
                            self._position[symbol] = None
                            self._filled_qty.pop(symbol, None)
                            self.status.last_signal = "BUY EXIT (EMA金叉)"
                            self.status.trades += 1

            except Exception as e:
                self.status.errors += 1
                self.status.last_signal = f"ERROR: {e}"
                logger.warning("TrendRunner %s error: %s", self.name, e)

            self._stop.wait(self.interval)


# ── grid runner ──────────────────────────────────────────


class GridRunner(BaseRunner):
    """Grid trading strategy runner with limit-order simulation.

    Places BUY limit orders at grid levels below current price and SELL limit
    orders at levels above. When a BUY triggers (price drops to that level),
    places a SELL at the next level up. When a SELL triggers, places a BUY at
    the next level down. This creates the grid oscillation that profits from
    price volatility within the range.
    """

    def __init__(self, name: str, interval: int, symbols: list[str],
                 upper_price: float, lower_price: float,
                 grid_count: int, per_grid_usdt: float,
                 mode: str = "simulated", short_name: str = ""):
        super().__init__(name, interval, symbols, mode=mode, short_name=short_name)
        self.upper_price = upper_price
        self.lower_price = lower_price
        self.grid_count = grid_count
        self.per_grid_usdt = per_grid_usdt
        self._grid_orders: dict[int, str] = {}  # level_idx -> "BUY" | "SELL" pending order
        self._last_price: float = 0.0
        self._initialized = False

    def _extend_info(self, info: dict):
        info["grid_pending"] = len(self._grid_orders)
        info["grid_total"] = self.grid_count
        # Build pending order list with prices
        step = (self.upper_price - self.lower_price) / self.grid_count
        orders = []
        for idx in sorted(self._grid_orders.keys()):
            price = round(self.lower_price + idx * step, 2)
            orders.append({
                "level": idx,
                "price": price,
                "side": self._grid_orders[idx],
            })
        info["grid_orders"] = orders

    def _init_grid(self, price: float, levels: list[float]):
        """Place initial orders: BUY below current price only.

        SELL orders are placed only after a BUY fills (at the next level up),
        ensuring we only sell what we actually hold. This works correctly for
        both simulated and real (spot) modes.
        """
        for i, p in enumerate(levels):
            if p < price:
                self._grid_orders[i] = "BUY"
        self._initialized = True

    def _loop(self):
        while not self._stop.is_set():
            try:
                symbol = self.symbols[0]
                current_price = _fetch_ticker(symbol)
                if not current_price:
                    self._stop.wait(self.interval)
                    continue

                self.status.last_price = current_price
                self.status.last_run = time.time()

                step = (self.upper_price - self.lower_price) / self.grid_count
                levels = [self.lower_price + i * step for i in range(self.grid_count + 1)]

                # First run: initialize grid (requires price within range)
                if not self._initialized:
                    if self.lower_price < current_price < self.upper_price:
                        self._init_grid(current_price, levels)
                        self._last_price = current_price
                    self._stop.wait(self.interval)
                    continue

                # Price out of range: reset grid on re-entry
                if current_price <= self.lower_price or current_price >= self.upper_price:
                    self._last_price = current_price
                    self._stop.wait(self.interval)
                    continue

                old_price = self._last_price
                new_price = current_price

                # Check each pending order for price level cross
                for idx in list(self._grid_orders.keys()):
                    order_side = self._grid_orders[idx]
                    level_price = levels[idx]

                    triggered = False
                    if order_side == "BUY" and old_price > level_price >= new_price:
                        triggered = True
                    elif order_side == "SELL" and old_price < level_price <= new_price:
                        triggered = True

                    if not triggered:
                        continue

                    qty = round(self.per_grid_usdt / level_price, 6)
                    result = self._execute_trade(symbol, order_side, qty, level_price)

                    if result.get("ok"):
                        self.status.trades += 1
                        self.status.last_signal = (
                            f"GRID {order_side} @ {round(level_price, 2)}"
                        )
                        del self._grid_orders[idx]

                        # Place opposite order at adjacent level
                        if order_side == "BUY" and idx + 1 < len(levels):
                            if idx + 1 not in self._grid_orders:
                                self._grid_orders[idx + 1] = "SELL"
                        elif order_side == "SELL" and idx - 1 >= 0:
                            if idx - 1 not in self._grid_orders:
                                self._grid_orders[idx - 1] = "BUY"

                self._last_price = new_price

            except Exception as e:
                self.status.errors += 1
                self.status.last_signal = f"ERROR: {e}"
                logger.warning("GridRunner %s error: %s", self.name, e)

            self._stop.wait(self.interval)


# ── manager ──────────────────────────────────────────────


def _load_strategy_config() -> dict:
    import yaml
    with open("C:/Users/KID_ToRi/Desktop/code/QuantDinger/config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class StrategyManager:
    """Singleton managing all strategy runners."""

    def __init__(self):
        self.runners: dict[str, BaseRunner] = {}
        self._lock = threading.Lock()

    def reload_config(self):
        cfg = _load_strategy_config()
        strategies_cfg = cfg.get("strategies", {})

        new_runners: dict[str, BaseRunner] = {}

        def _create_pair(strat_name: str, label: str, cfg: dict,
                         runner_cls: type, **extra):
            """Create simulated + real runner pair from config."""
            for mode, suffix in [("simulated", "Sim"), ("real", "Real")]:
                name = f"{label}_{suffix}"
                runner = runner_cls(
                    name=name,
                    short_name=label,
                    mode=mode,
                    interval=cfg.get("interval", 60),
                    symbols=cfg.get("symbols", ["BTCUSDT"]),
                    **extra,
                )
                new_runners[name] = runner

        # Trend
        tc = strategies_cfg.get("trend", {})
        if tc.get("enabled", False):
            _create_pair("trend", "Trend", tc, TrendRunner,
                         fast_ema=tc.get("fast_ema", 12),
                         slow_ema=tc.get("slow_ema", 26),
                         rsi_period=tc.get("rsi_period", 14),
                         position_size_usdt=tc.get("position_size_usdt", 10))

        # Grid
        gc = strategies_cfg.get("grid", {})
        if gc.get("enabled", False):
            _create_pair("grid", "Grid", gc, GridRunner,
                         upper_price=gc.get("upper_price", 64000),
                         lower_price=gc.get("lower_price", 58000),
                         grid_count=gc.get("grid_count", 20),
                         per_grid_usdt=gc.get("per_grid_usdt", 10))

        with self._lock:
            self.runners = new_runners
        logger.info("StrategyManager: loaded %d runners", len(new_runners))

    def start_all(self):
        for name, runner in self.runners.items():
            runner.start()
            logger.info("Auto-started strategy: %s", name)

    def stop_all(self):
        for name, runner in self.runners.items():
            runner.stop()

    def get_runner(self, name: str) -> BaseRunner | None:
        with self._lock:
            return self.runners.get(name)

    def get_all_info(self) -> list[dict]:
        with self._lock:
            return [r.get_info() for r in self.runners.values()]


_manager: StrategyManager | None = None


def get_strategy_manager() -> StrategyManager:
    global _manager
    if _manager is None:
        _manager = StrategyManager()
    return _manager
