from __future__ import annotations
import asyncio
import logging

from core.state import GlobalState, OrderBook
from core.types import OrderSignal
from risk.middleware import RiskMiddleware
from strategies.base import BaseStrategy
from backtest.data import DataFeed, Kline
from backtest.executor import SimulatedExecutor
from backtest.report import BacktestReport

logger = logging.getLogger("quantdinger.backtest")


class BacktestEngine:
    """Runs strategies against historical data and records results."""

    def __init__(
        self,
        spot_feed: DataFeed,
        strategies: list[BaseStrategy],
        executor: SimulatedExecutor,
        symbol: str = "BTCUSDT",
        future_symbol: str | None = None,
        future_feed: DataFeed | None = None,
    ) -> None:
        self.spot_feed = spot_feed
        self.strategies = strategies
        self.executor = executor
        self.symbol = symbol
        self.future_symbol = future_symbol
        self.future_feed = future_feed
        self.risk = RiskMiddleware()
        self.risk.min_trade_interval = 0.0
        self.risk.max_daily_trades = 999999

    def _update_spot_book(self, state: GlobalState, kline: Kline) -> None:
        state.books[self.symbol] = OrderBook(
            symbol=self.symbol,
            bid_price=round(kline.close * 0.999, 2),
            bid_qty=1.0,
            ask_price=kline.close,
            ask_qty=1.0,
            update_id=int(kline.timestamp),
            timestamp=kline.timestamp,
        )

    def _update_future_book(self, state: GlobalState, kline: Kline) -> None:
        if self.future_symbol is None:
            return
        state.books[self.future_symbol] = OrderBook(
            symbol=self.future_symbol,
            bid_price=round(kline.close * 0.999, 2),
            bid_qty=1.0,
            ask_price=kline.close,
            ask_qty=1.0,
            update_id=int(kline.timestamp),
            timestamp=kline.timestamp,
        )

    async def run_async(self) -> BacktestReport:
        GlobalState._reset()
        state = GlobalState.read()

        spot_iter = iter(self.spot_feed)
        future_iter = iter(self.future_feed) if self.future_feed else None

        balance_history: list[float] = []

        while True:
            try:
                spot_kline = next(spot_iter)
            except StopIteration:
                break

            self._update_spot_book(state, spot_kline)
            self.executor.set_current_kline(self.symbol, spot_kline)

            future_kline: Kline | None = None
            if future_iter is not None:
                try:
                    future_kline = next(future_iter)
                except StopIteration:
                    pass
                if future_kline is not None:
                    self._update_future_book(state, future_kline)
                    if self.future_symbol:
                        self.executor.set_current_kline(self.future_symbol, future_kline)

            state.last_update = spot_kline.timestamp

            for strategy in self.strategies:
                signals = strategy.calculate(state)
                for sig in signals:
                    result = self.risk.check(sig, state)
                    if result.approved:
                        exec_result = await self.executor.submit_order(sig)
                        if exec_result.ok:
                            logger.info(
                                "[%s] %s %s @ %.2f",
                                strategy.name, sig.symbol, sig.side,
                                sig.price or spot_kline.close,
                            )

            equity = self.executor.balance + sum(
                qty * state.books.get(self.symbol, OrderBook("", 0, 0, 0, 0, 0, 0)).ask_price
                for sym, qty in self.executor.positions.items()
            )
            balance_history.append(equity)

        return BacktestReport(
            initial_balance=self.executor.initial_balance,
            final_balance=self.executor.balance,
            positions=dict(self.executor.positions),
            trades=list(self.executor.trades),
            balance_history=balance_history,
            price_history=[k.close for k in self.spot_feed.klines],
        )

    def run(self) -> BacktestReport:
        return asyncio.run(self.run_async())
