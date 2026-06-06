from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(frozen=True)
class OrderBook:
    symbol: str
    bid_price: float
    bid_qty: float
    ask_price: float
    ask_qty: float
    update_id: int
    timestamp: float


@dataclass
class Balance:
    total: dict[str, float]
    locked: dict[str, float] = field(default_factory=dict)

    @property
    def free(self) -> dict[str, float]:
        return {k: v - self.locked.get(k, 0) for k, v in self.total.items()}


_instance: GlobalState | None = None


@dataclass
class GlobalState:
    books: dict[str, OrderBook] = field(default_factory=dict)
    balances: dict[str, Balance] = field(default_factory=dict)
    positions: dict[str, dict] = field(default_factory=dict)
    last_update: float = 0.0

    @staticmethod
    def read() -> GlobalState:
        global _instance
        if _instance is None:
            _instance = GlobalState()
        return _instance

    @staticmethod
    def _reset():
        global _instance
        _instance = None
