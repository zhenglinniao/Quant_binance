from strategies.base import BaseStrategy, strategy_loop
from core.types import OrderSignal
from core.state import GlobalState


class DummyStrategy(BaseStrategy):
    def calculate(self, state) -> list[OrderSignal]:
        return [OrderSignal(
            symbol=self.symbols[0], side="BUY", order_type="MARKET",
            price=None, quantity=0.001, exchange_type="spot",
        )]


def test_base_strategy_config():
    s = DummyStrategy(name="test", interval=5.0, symbols=["BTCUSDT"])
    assert s.name == "test"
    assert s.interval == 5.0
    assert s.symbols == ["BTCUSDT"]
