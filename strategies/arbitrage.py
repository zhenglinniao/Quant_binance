from __future__ import annotations

from core.state import GlobalState
from core.types import OrderSignal
from strategies.base import BaseStrategy


class ArbitrageStrategy(BaseStrategy):
    def __init__(
        self, name: str, interval: float, symbols: list[str],
        open_spread: float, close_spread: float, max_position_usdt: float,
    ) -> None:
        super().__init__(name, interval, symbols)
        self.open_spread = open_spread
        self.close_spread = close_spread
        self.max_position_usdt = max_position_usdt
        self._position_open = False
        self._position_side: str | None = None

    def _calc_qty(self, price: float) -> float:
        return round(self.max_position_usdt / price, 6)

    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        spot_book = state.books.get(self.symbols[0])
        future_book = state.books.get(f"{self.symbols[0]}_UM")
        if spot_book is None or future_book is None:
            return []

        spot_price = spot_book.ask_price
        future_price = future_book.ask_price
        spread = (future_price - spot_price) / spot_price * 100

        signals: list[OrderSignal] = []
        qty = self._calc_qty(spot_price)

        if spread > self.open_spread and not self._position_open:
            self._position_open = True
            self._position_side = "LONG_SPOT_SHORT_FUTURE"
            signals.append(OrderSignal(
                symbol=self.symbols[0], side="BUY", order_type="MARKET",
                price=None, quantity=qty, exchange_type="spot",
                meta={"strategy": "arbitrage", "leg": "spot_buy"},
            ))
            signals.append(OrderSignal(
                symbol=self.symbols[0], side="SELL", order_type="MARKET",
                price=None, quantity=qty, exchange_type="um",
                position_side="SHORT",
                meta={"strategy": "arbitrage", "leg": "future_short"},
            ))

        elif spread < -self.open_spread and not self._position_open:
            self._position_open = True
            self._position_side = "SHORT_SPOT_LONG_FUTURE"
            signals.append(OrderSignal(
                symbol=self.symbols[0], side="SELL", order_type="MARKET",
                price=None, quantity=qty, exchange_type="spot",
                meta={"strategy": "arbitrage", "leg": "spot_sell"},
            ))
            signals.append(OrderSignal(
                symbol=self.symbols[0], side="BUY", order_type="MARKET",
                price=None, quantity=qty, exchange_type="um",
                position_side="LONG",
                meta={"strategy": "arbitrage", "leg": "future_long"},
            ))

        elif abs(spread) < self.close_spread and self._position_open:
            self._position_open = False
            if self._position_side == "LONG_SPOT_SHORT_FUTURE":
                signals.append(OrderSignal(
                    symbol=self.symbols[0], side="SELL", order_type="MARKET",
                    price=None, quantity=qty, exchange_type="spot",
                    meta={"strategy": "arbitrage", "leg": "close_spot"},
                ))
                signals.append(OrderSignal(
                    symbol=self.symbols[0], side="BUY", order_type="MARKET",
                    price=None, quantity=qty, exchange_type="um",
                    position_side="SHORT",
                    meta={"strategy": "arbitrage", "leg": "close_future"},
                ))
            else:
                signals.append(OrderSignal(
                    symbol=self.symbols[0], side="BUY", order_type="MARKET",
                    price=None, quantity=qty, exchange_type="spot",
                    meta={"strategy": "arbitrage", "leg": "close_spot"},
                ))
                signals.append(OrderSignal(
                    symbol=self.symbols[0], side="SELL", order_type="MARKET",
                    price=None, quantity=qty, exchange_type="um",
                    position_side="LONG",
                    meta={"strategy": "arbitrage", "leg": "close_future"},
                ))

        return signals
