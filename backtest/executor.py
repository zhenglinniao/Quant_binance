from __future__ import annotations
import asyncio
import time
import logging

from core.state import GlobalState
from core.types import OrderSignal, OrderResult, Result

logger = logging.getLogger("quantdinger.backtest")


class SimulatedExecutor:
    """Simulates order execution for backtesting — no real API calls."""

    def __init__(self, initial_balance: float = 1000.0, allow_short: bool = False) -> None:
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.positions: dict[str, float] = {}
        self.trades: list[dict] = []
        self.allow_short = allow_short
        self.fee_rates = {
            "spot": {"maker": 0.001, "taker": 0.001},
            "um": {"maker": 0.0002, "taker": 0.0004},
            "cm": {"maker": 0.0001, "taker": 0.0005},
        }

        self._current_kline: dict[str, Kline] = {}

    def set_current_kline(self, symbol: str, kline: Kline) -> None:
        self._current_kline[symbol] = kline

    def _get_price(self, signal: OrderSignal) -> float | None:
        if signal.order_type == "LIMIT" and signal.price is not None:
            return signal.price
        state = GlobalState.read()
        book = state.books.get(signal.symbol)
        return book.ask_price if book else None

    def _is_limit_filled(self, signal: OrderSignal) -> bool:
        kline = self._current_kline.get(signal.symbol)
        if kline is None or signal.price is None:
            return True
        if signal.side == "BUY":
            return signal.price >= kline.low
        return signal.price <= kline.high

    async def submit_order(self, signal: OrderSignal) -> Result[OrderResult]:
        await asyncio.sleep(0)

        price = self._get_price(signal)
        if price is None:
            return Result(ok=False, reason="no_price_data")

        if signal.order_type == "LIMIT" and not self._is_limit_filled(signal):
            return Result(ok=False, reason="limit_not_hit")

        fee_rate = self.fee_rates.get(signal.exchange_type, {}).get("taker", 0.001)
        fee = signal.quantity * price * fee_rate
        cost = signal.quantity * price

        if signal.side == "BUY":
            total_cost = cost + fee
            if total_cost > self.balance:
                return Result(ok=False, reason="insufficient_balance")
            self.balance -= total_cost
            self.positions[signal.symbol] = self.positions.get(signal.symbol, 0.0) + signal.quantity
        else:
            current = self.positions.get(signal.symbol, 0.0)
            if signal.quantity > current and not self.allow_short:
                return Result(ok=False, reason="insufficient_position")
            self.positions[signal.symbol] = current - signal.quantity
            self.balance += cost - fee

        kline = self._current_kline.get(signal.symbol)
        trade = {
            "timestamp": kline.timestamp if kline else time.time(),
            "symbol": signal.symbol,
            "side": signal.side,
            "price": price,
            "quantity": signal.quantity,
            "cost": cost,
            "fee": fee,
            "exchange_type": signal.exchange_type,
            "order_type": signal.order_type,
            "meta": dict(signal.meta),
        }
        self.trades.append(trade)

        return Result(ok=True, value=OrderResult(
            order_id=f"sim_{len(self.trades)}",
            symbol=signal.symbol,
            executed_qty=signal.quantity,
            cummulative_quote=cost,
            status="FILLED",
            commission=fee,
            commission_asset="USDT",
        ))

    def reset(self) -> None:
        self.balance = self.initial_balance
        self.positions.clear()
        self.trades.clear()
        self._current_kline.clear()


from backtest.data import Kline  # noqa: E402 — avoid circular import
