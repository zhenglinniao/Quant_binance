from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass
class OrderSignal:
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: Literal["LIMIT", "MARKET"]
    price: float | None
    quantity: float
    exchange_type: Literal["spot", "um", "cm"]
    position_side: Literal["BOTH", "LONG", "SHORT"] | None = None
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class OrderResult:
    order_id: str
    symbol: str
    executed_qty: float
    cummulative_quote: float
    status: str
    commission: float = 0.0
    commission_asset: str = ""


@dataclass
class RiskResult:
    approved: bool
    reason: str = ""


@dataclass
class Result[T]:
    ok: bool
    value: T | None = None
    reason: str = ""


@dataclass
class FeeRecord:
    exchange_type: str
    symbol: str
    fee_asset: str
    fee_amount: float
    timestamp: float
