from __future__ import annotations
from core.state import GlobalState
from core.types import OrderSignal
from strategies.base import BaseStrategy


class TrendStrategy(BaseStrategy):
    def __init__(
        self, name: str, interval: float, symbols: list[str],
        fast_ema: int = 12, slow_ema: int = 26, rsi_period: int = 14,
        position_size_usdt: float = 10,
    ) -> None:
        super().__init__(name, interval, symbols)
        self.fast_ema = fast_ema
        self.slow_ema = slow_ema
        self.rsi_period = rsi_period
        self.position_size_usdt = position_size_usdt
        self._prices: dict[str, list[float]] = {}
        self._position: dict[str, str | None] = {s: None for s in symbols}

    def _calc_qty(self, price: float) -> float:
        return round(self.position_size_usdt / price, 6)

    @staticmethod
    def _ema(prices: list[float], period: int) -> float:
        k = 2.0 / (period + 1)
        ema = sum(prices[:period]) / period
        for p in prices[period:]:
            ema = p * k + ema * (1 - k)
        return ema

    @staticmethod
    def _rsi(prices: list[float], period: int) -> float:
        changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
        if len(changes) < period:
            return 50.0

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

    def _golden_cross(self, prev_fast: float, prev_slow: float, fast: float, slow: float) -> bool:
        return prev_fast <= prev_slow and fast > slow

    def _death_cross(self, prev_fast: float, prev_slow: float, fast: float, slow: float) -> bool:
        return prev_fast >= prev_slow and fast < slow

    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        signals: list[OrderSignal] = []

        for symbol in self.symbols:
            book = state.books.get(symbol)
            if book is None:
                continue

            price = book.ask_price

            if symbol not in self._prices:
                self._prices[symbol] = []
            self._prices[symbol].append(price)

            prices = self._prices[symbol]
            if len(prices) < self.slow_ema + 1:
                continue

            fast = self._ema(prices, self.fast_ema)
            slow = self._ema(prices, self.slow_ema)

            prev_fast = self._ema(prices[:-1], self.fast_ema)
            prev_slow = self._ema(prices[:-1], self.slow_ema)

            pos = self._position.get(symbol)
            gc = self._golden_cross(prev_fast, prev_slow, fast, slow)
            dc = self._death_cross(prev_fast, prev_slow, fast, slow)
            rsi = self._rsi(prices, self.rsi_period)

            if pos is None:
                if gc and rsi > 50:
                    # Golden cross + RSI > 50 (uptrend confirmation) → enter LONG
                    self._position[symbol] = "LONG"
                    signals.append(OrderSignal(
                        symbol=symbol, side="BUY", order_type="MARKET",
                        price=None, quantity=self._calc_qty(price),
                        exchange_type="spot",
                        meta={"strategy": "trend", "direction": "LONG"},
                    ))
                elif dc and rsi < 50:
                    # Death cross + RSI < 50 (downtrend confirmation) → enter SHORT
                    self._position[symbol] = "SHORT"
                    signals.append(OrderSignal(
                        symbol=symbol, side="SELL", order_type="MARKET",
                        price=None, quantity=self._calc_qty(price),
                        exchange_type="spot",
                        meta={"strategy": "trend", "direction": "SHORT"},
                    ))
            elif pos == "LONG":
                if dc:
                    # Death cross while LONG → exit
                    self._position[symbol] = None
                    signals.append(OrderSignal(
                        symbol=symbol, side="SELL", order_type="MARKET",
                        price=None, quantity=self._calc_qty(price),
                        exchange_type="spot",
                        meta={"strategy": "trend"},
                    ))
            elif pos == "SHORT":
                if gc:
                    # Golden cross while SHORT → exit (buy back)
                    self._position[symbol] = None
                    signals.append(OrderSignal(
                        symbol=symbol, side="BUY", order_type="MARKET",
                        price=None, quantity=self._calc_qty(price),
                        exchange_type="spot",
                        meta={"strategy": "trend"},
                    ))

        return signals
