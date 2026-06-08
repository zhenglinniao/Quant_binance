"""Trading service — delegates to BinanceExecutor when connected, simulates otherwise."""
from __future__ import annotations

import json
import time
import urllib.request
import uuid
import logging
from dataclasses import dataclass, field
from typing import Any

import yaml

from webapi.binance_executor import BinanceExecutor

logger = logging.getLogger("quantdinger.trade_service")

CONFIG_PATH = "C:/Users/KID_ToRi/Desktop/code/QuantDinger/config.yaml"

_TICKER_CACHE: dict[str, float] = {}
_TICKER_CACHE_TIME: float = 0


def _fetch_ticker_price(symbol: str) -> float | None:
    """Fetch real-time price from Binance, cached for 10s."""
    global _TICKER_CACHE, _TICKER_CACHE_TIME
    now = time.time()
    if now - _TICKER_CACHE_TIME < 10 and symbol in _TICKER_CACHE:
        return _TICKER_CACHE[symbol]
    try:
        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
        r = urllib.request.urlopen(url, timeout=5)
        data = json.loads(r.read())
        price = float(data["price"])
        _TICKER_CACHE[symbol] = price
        _TICKER_CACHE_TIME = now
        return price
    except Exception:
        return None


def _load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _build_binance_executor() -> BinanceExecutor | None:
    """Try to create a BinanceExecutor from config. Falls back to alternate mode."""
    try:
        cfg = _load_config()
        ex = cfg.get("exchange", {})
        key = ex.get("api_key", "")
        secret = ex.get("secret", "")
        testnet = ex.get("testnet", False)
        if not key or not secret:
            return None

        # Try configured mode first, then fallback
        for use_testnet in [testnet, not testnet]:
            executor = BinanceExecutor(key, secret, testnet=use_testnet)
            err = executor.connect()
            if err is None:
                if use_testnet != testnet:
                    logger.info("Using %s instead of configured testnet=%s", "production" if not use_testnet else "testnet", testnet)
                return executor
            logger.warning("Binance %s failed: %s", "testnet" if use_testnet else "production", err)
        return None
    except Exception as e:
        logger.warning("Failed to init Binance: %s", e)
        return None


# ── simulated state (fallback) ────────────────────────


@dataclass
class _SimPosition:
    symbol: str
    side: str
    quantity: float
    entry_price: float


@dataclass
class _SimOrder:
    order_id: str
    symbol: str
    side: str
    quantity: float
    price: float
    status: str
    created_at: float
    meta: dict = field(default_factory=dict)


class _Simulator:
    """In-memory simulated trading used when Binance is unavailable."""

    def __init__(self) -> None:
        self.balance = 1000.0
        self.positions: dict[str, _SimPosition] = {}
        self.orders: list[_SimOrder] = []

    def execute(self, symbol: str, side: str, quantity: float, price: float) -> _SimOrder:
        oid = f"sim_{uuid.uuid4().hex[:8]}"
        now = time.time()
        cost = quantity * price
        fee = cost * 0.001

        if side == "BUY":
            total = cost + fee
            if total > self.balance:
                return _SimOrder(oid, symbol, side, quantity, price, "REJECTED", now, meta={"reason": "insufficient_balance"})
            self.balance -= total
            if symbol in self.positions:
                p = self.positions[symbol]
                total_qty = p.quantity + quantity
                avg_px = (p.entry_price * p.quantity + cost) / total_qty
                self.positions[symbol] = _SimPosition(symbol, "LONG", total_qty, avg_px)
            else:
                self.positions[symbol] = _SimPosition(symbol, "LONG", quantity, price)
        else:
            pos = self.positions.get(symbol)
            if not pos or pos.quantity < quantity:
                return _SimOrder(oid, symbol, side, quantity, price, "REJECTED", now, meta={"reason": "insufficient_position"})
            self.balance += cost - fee
            remaining = pos.quantity - quantity
            if remaining <= 0.001:
                del self.positions[symbol]
            else:
                self.positions[symbol] = _SimPosition(symbol, pos.side, remaining, pos.entry_price)

        o = _SimOrder(oid, symbol, side, quantity, price, "FILLED", now)
        self.orders.append(o)
        return o

    def reset(self) -> None:
        self.balance = 1000.0
        self.positions.clear()
        self.orders.clear()


# ── main service ──────────────────────────────────────


class TradeService:
    """Delegates to Binance or simulator based on connection status."""

    def __init__(self) -> None:
        self.binance: BinanceExecutor | None = _build_binance_executor()
        self.sim = _Simulator()
        self._can_trade = self.binance.can_trade if self.binance else False
        self._force_sim = False
        self._symbols = _load_config().get("symbols", ["BTCUSDT"])
        logger.info("TradeService: binance=%s can_trade=%s mode=%s", self.binance is not None, self._can_trade, self.mode)

    @property
    def mode(self) -> str:
        if self._force_sim:
            return "simulated"
        return "real" if self._can_trade else "simulated"

    def set_mode(self, new_mode: str) -> None:
        """Switch between 'real' and 'simulated' mode."""
        if new_mode == "simulated":
            self._force_sim = True
            logger.info("Switched to FORCED SIMULATED mode")
        else:
            self._force_sim = False
            logger.info("Switched to REAL mode")

    def get_status(self) -> dict:
        status = {
            "mode": self.mode,
            "can_trade": self._can_trade,
            "force_sim": self._force_sim,
            "sim_balance": round(self.sim.balance, 2),
        }
        if self.binance:
            real_status = self.binance.get_status()
            real_status.pop("mode", None)  # don't override top-level mode
            status.update(real_status)
            status["real_balance"] = round(
                self.binance.get_balances().get("USDT", {}).get("free", 0), 2
            )
        return status

    # ── portfolio ──────────────────────────────────────

    def get_portfolio(self) -> dict[str, Any]:
        # Real Binance portfolio
        if not self._force_sim and self._can_trade and self.binance:
            try:
                return self.binance.get_portfolio()
            except Exception as e:
                logger.warning("Binance portfolio failed, fallback to sim: %s", e)

        # Simulated portfolio
        total_equity = self.sim.balance
        pos_list = []
        for sym, pos in self.sim.positions.items():
            price = _fetch_ticker_price(sym) or 60000.0
            value = pos.quantity * price
            total_equity += value
            pos_list.append({
                "symbol": sym, "side": pos.side, "quantity": pos.quantity,
                "entry_price": round(pos.entry_price, 2), "current_price": round(price, 2),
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

    def get_orders(self, limit: int = 50) -> list[dict]:
        orders: list[dict] = []

        # Sim orders (local fallback trades)
        for o in self.sim.orders[-limit:]:
            orders.append({
                "order_id": o.order_id, "symbol": o.symbol, "side": o.side,
                "quantity": o.quantity, "price": o.price, "status": o.status,
                "created_at": o.created_at, "source": "sim",
            })

        # Real Binance trades (only when not force-sim)
        if not self._force_sim and self.binance:
            try:
                # Use config symbols as fallback when there are no sim orders yet
                symbols = set(o["symbol"] for o in orders)
                if not symbols:
                    symbols = set(self._symbols)
                for sym in symbols:
                    for t in self.binance.get_trade_history(symbol=sym, limit=10):
                        orders.append({**t, "source": "binance"})
            except Exception as e:
                logger.warning("Binance trades failed: %s", e)

        orders.sort(key=lambda x: x.get("created_at", 0), reverse=True)
        return orders[:limit]

    def get_open_orders(self) -> list[dict]:
        if not self._force_sim and self.binance:
            try:
                return self.binance.get_open_orders()
            except Exception:
                pass
        return []

    # ── trade execution ────────────────────────────────

    def execute_order(self, symbol: str, side: str, quantity: float, price: float | None = None) -> dict:
        # Real mode: if Binance can't trade, return error — no sim fallback
        if not self._force_sim:
            if not self._can_trade:
                return {"ok": False, "error": "Binance API 无交易权限(-2015)", "status": "REJECTED"}
            if self.binance:
                try:
                    result = self.binance.execute_market_order(symbol, side, quantity)
                    return result
                except Exception as e:
                    logger.warning("Binance order exception: %s", e)
                    return {"ok": False, "error": str(e), "status": "REJECTED"}

        # Simulated execution — use real market price
        px = price or _fetch_ticker_price(symbol) or 60000.0
        o = self.sim.execute(symbol, side, quantity, px)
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


_service: TradeService | None = None


def get_trade_service() -> TradeService:
    global _service
    if _service is None:
        _service = TradeService()
    return _service
