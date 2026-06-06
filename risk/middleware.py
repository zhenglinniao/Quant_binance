from __future__ import annotations
import time
import logging

from core.types import OrderSignal, RiskResult
from core.state import GlobalState

logger = logging.getLogger("quantdinger.risk")


class RiskMiddleware:
    def __init__(self) -> None:
        self.max_position_pct = 20.0
        self.max_daily_loss_pct = 5.0
        self.max_daily_trades = 200
        self.min_trade_interval = 5.0
        self._trade_count = 0
        self._last_trade_time: dict[str, float] = {}
        self._daily_pnl = 0.0

    def check(self, signal: OrderSignal, state: GlobalState) -> RiskResult:
        checks = [
            ("max_position_size", lambda: self._check_max_position_size(signal, state)),
            ("trade_interval", lambda: self._check_trade_interval(signal)),
            ("daily_trade_count", lambda: self._check_daily_trade_count()),
        ]
        for name, check_fn in checks:
            result = check_fn()
            if not result.approved:
                return result
        self._trade_count += 1
        self._last_trade_time[signal.symbol] = time.time()
        return RiskResult(approved=True)

    def _check_max_position_size(self, signal: OrderSignal, state: GlobalState) -> RiskResult:
        spot_bal = state.balances.get("spot")
        if spot_bal is None or "USDT" not in spot_bal.total:
            return RiskResult(approved=True)
        total_usdt = spot_bal.total["USDT"]
        max_exposure = total_usdt * (self.max_position_pct / 100.0)
        price = signal.price
        if price is None:
            book = state.books.get(signal.symbol)
            if book is None:
                return RiskResult(approved=True)
            price = book.ask_price
        order_value = signal.quantity * price
        if order_value > max_exposure:
            return RiskResult(
                approved=False,
                reason=f"position ${order_value:.2f} > max ${max_exposure:.2f}",
            )
        return RiskResult(approved=True)

    def _check_trade_interval(self, signal: OrderSignal) -> RiskResult:
        last = self._last_trade_time.get(signal.symbol, 0)
        elapsed = time.time() - last
        if elapsed < self.min_trade_interval:
            return RiskResult(
                approved=False,
                reason=f"trade too soon, only {elapsed:.1f}s since last trade",
            )
        return RiskResult(approved=True)

    def _check_daily_trade_count(self) -> RiskResult:
        if self._trade_count >= self.max_daily_trades:
            return RiskResult(
                approved=False,
                reason=f"max daily trades ({self.max_daily_trades}) reached",
            )
        return RiskResult(approved=True)
