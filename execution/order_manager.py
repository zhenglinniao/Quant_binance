from __future__ import annotations
import hashlib
import hmac
import logging
import time
import urllib.parse
from dataclasses import dataclass, field

import aiohttp

from core.types import OrderSignal, OrderResult, Result, FeeRecord
from execution.rate_limiter import RateLimiter

logger = logging.getLogger("quantdinger.execution")


@dataclass
class FeeTracker:
    total_fees_paid: dict[str, float] = field(default_factory=dict)
    records: list[FeeRecord] = field(default_factory=list)

    def record(self, exchange_type: str, symbol: str, fee_asset: str,
               fee_amount: float, timestamp: float) -> None:
        self.total_fees_paid[fee_asset] = \
            self.total_fees_paid.get(fee_asset, 0) + fee_amount
        self.records.append(FeeRecord(
            exchange_type=exchange_type, symbol=symbol,
            fee_asset=fee_asset, fee_amount=fee_amount, timestamp=timestamp,
        ))

    def net_pnl(self, gross_pnl: float, bnb_price: float | None = None) -> float:
        total_fee = 0.0
        for asset, amount in self.total_fees_paid.items():
            if asset == "USDT":
                total_fee += amount
            elif asset == "BNB" and bnb_price is not None:
                total_fee += amount * bnb_price
        return gross_pnl - total_fee

    def reset_daily(self) -> None:
        self.total_fees_paid.clear()
        self.records.clear()


class OrderManager:
    def __init__(self, api_key: str, secret: str, testnet: bool = False) -> None:
        self.api_key = api_key
        self.secret = secret
        self.testnet = testnet
        self.limiter = RateLimiter()
        self.fee_tracker = FeeTracker()
        self.base_urls = {
            "spot": "https://testnet.binance.vision" if testnet else "https://api.binance.com",
            "um": "https://testnet.binancefuture.com" if testnet else "https://fapi.binance.com",
            "cm": "https://testnet.binancefuture.com" if testnet else "https://dapi.binance.com",
        }

    def _sign(self, params: dict, secret: str) -> dict:
        query = urllib.parse.urlencode(params)
        signature = hmac.new(
            secret.encode(), query.encode(), hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    async def submit_order(self, signal: OrderSignal) -> Result[OrderResult]:
        if not self.limiter.check("order"):
            return Result(ok=False, reason="rate_limited")

        base = self.base_urls.get(signal.exchange_type)
        if base is None:
            return Result(ok=False, reason=f"unsupported exchange: {signal.exchange_type}")

        endpoint = f"{base}/api/v3/order"
        params: dict = {
            "symbol": signal.symbol,
            "side": signal.side,
            "type": signal.order_type,
            "quantity": signal.quantity,
            "timestamp": int(time.time() * 1000),
        }
        if signal.order_type == "LIMIT" and signal.price is not None:
            params["price"] = signal.price
            params["timeInForce"] = "GTC"
        if signal.position_side:
            params["positionSide"] = signal.position_side

        params = self._sign(params, self.secret)
        headers = {"X-MBX-APIKEY": self.api_key}

        async with aiohttp.ClientSession() as session:
            async with session.post(endpoint, params=params, headers=headers) as resp:
                if resp.status == 429:
                    logger.warning("429 received after local rate limit check")
                    return Result(ok=False, reason="http_429")
                if resp.status != 200:
                    text = await resp.text()
                    logger.error(f"Order failed [{resp.status}]: {text}")
                    return Result(ok=False, reason=f"http_{resp.status}")

                data = await resp.json()
                result = OrderResult(
                    order_id=str(data.get("orderId", "")),
                    symbol=data.get("symbol", ""),
                    executed_qty=float(data.get("executedQty", 0)),
                    cummulative_quote=float(data.get("cummulativeQuoteQty", 0)),
                    status=data.get("status", ""),
                    commission=float(data.get("commission", 0)),
                    commission_asset=data.get("commissionAsset", ""),
                )

                if result.commission > 0:
                    self.fee_tracker.record(
                        signal.exchange_type, signal.symbol,
                        result.commission_asset, result.commission, time.time(),
                    )

                return Result(ok=True, value=result)
