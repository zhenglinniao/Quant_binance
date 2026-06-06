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
        self._position: dict[str, str | None] = {s: None for s in symbols}

    def _calc_qty(self, price: float) -> float:
        return round(self.position_size_usdt / price, 6)

    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        signals: list[OrderSignal] = []
        for symbol in self.symbols:
            book = state.books.get(symbol)
            if book is None:
                continue
            price = book.ask_price

            if self._position.get(symbol) is None:
                self._position[symbol] = "LONG"
                signals.append(OrderSignal(
                    symbol=symbol, side="BUY", order_type="MARKET",
                    price=None, quantity=self._calc_qty(price),
                    exchange_type="spot",
                    meta={"strategy": "trend"},
                ))
        return signals
