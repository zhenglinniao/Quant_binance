from __future__ import annotations

import numpy as np

from core.state import GlobalState
from core.types import OrderSignal
from strategies.base import BaseStrategy


class GridStrategy(BaseStrategy):
    def __init__(
        self,
        name: str,
        interval: float,
        symbols: list[str],
        upper_price: float,
        lower_price: float,
        grid_count: int,
        per_grid_usdt: float,
    ) -> None:
        super().__init__(name, interval, symbols)
        self.upper_price = upper_price
        self.lower_price = lower_price
        self.grid_count = grid_count
        self.per_grid_usdt = per_grid_usdt
        self._buy_grid: set[int] = set()
        self._sell_grid: set[int] = set()

    def _calc_quantity(self, price: float) -> float:
        return round(self.per_grid_usdt / price, 6)

    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        book = state.books.get(self.symbols[0])
        if book is None:
            return []
        current_price = book.ask_price
        if current_price < self.lower_price or current_price > self.upper_price:
            return []

        levels = np.linspace(self.lower_price, self.upper_price, self.grid_count)
        idx = int(np.searchsorted(levels, current_price))
        signals: list[OrderSignal] = []

        for i in range(max(0, idx - 2), min(self.grid_count, idx + 3)):
            price = round(float(levels[i]), 2)
            if price < current_price and i not in self._buy_grid:
                self._buy_grid.add(i)
                signals.append(OrderSignal(
                    symbol=self.symbols[0],
                    side="BUY",
                    order_type="LIMIT",
                    price=price,
                    quantity=self._calc_quantity(price),
                    exchange_type="spot",
                    meta={"strategy": "grid", "level": i},
                ))
            elif price > current_price and i not in self._sell_grid:
                self._sell_grid.add(i)
                signals.append(OrderSignal(
                    symbol=self.symbols[0],
                    side="SELL",
                    order_type="LIMIT",
                    price=price,
                    quantity=self._calc_quantity(price),
                    exchange_type="spot",
                    meta={"strategy": "grid", "level": i},
                ))

        return signals
