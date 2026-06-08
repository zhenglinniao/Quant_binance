"""Real Binance API executor for live trading."""
from __future__ import annotations

import time
import logging
from typing import Any

from binance.client import Client
from binance.exceptions import BinanceAPIException

logger = logging.getLogger("quantdinger.binance")

MARKET_ORDER_FILTER_SYMBOLS = {  # symbols with <10 USDT minNotional
    "NEIROUSDT": 0.001,
    "BIOUSDT": 0.001,
}


class BinanceExecutor:
    """Wraps python-binance for real order execution and account queries."""

    def __init__(self, api_key: str, secret: str, testnet: bool = False) -> None:
        self.testnet = testnet
        self.client = Client(api_key, secret, testnet=testnet)
        self.client.timestamp_offset = -1000  # compensate clock drift
        self._connected = False
        self._can_trade = False
        self._account_info: dict | None = None
        self._exchange_info: dict[str, Any] = {}

    # ── connection ─────────────────────────────────────

    def connect(self) -> str | None:
        """Test connection and cache account info. Returns error string or None."""
        try:
            self._account_info = self.client.get_account()
            self._can_trade = self._account_info.get("canTrade", False)
            # Cache exchange info for order validation
            ex_info = self.client.get_exchange_info()
            for s in ex_info.get("symbols", []):
                self._exchange_info[s["symbol"]] = s
            self._connected = True
            logger.info("Binance %s connected (canTrade=%s)", "testnet" if self.testnet else "production", self._can_trade)
            return None
        except Exception as e:
            self._connected = False
            msg = str(e)
            logger.warning("Binance connection failed: %s", msg)
            return msg

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def can_trade(self) -> bool:
        return self._can_trade

    # ── account ────────────────────────────────────────

    def get_balances(self) -> dict[str, dict]:
        """Return {ASSET: {free: float, locked: float}}."""
        if not self._account_info:
            return {}
        result = {}
        for b in self._account_info["balances"]:
            free = float(b["free"])
            locked = float(b["locked"])
            if free > 0 or locked > 0:
                result[b["asset"]] = {"free": free, "locked": locked}
        return result

    def get_portfolio(self) -> dict[str, Any]:
        """Return full portfolio: equity, positions, balances."""
        if not self._connected:
            return {"error": "not connected"}

        balances = self.get_balances()
        usdt_balance = balances.get("USDT", {}).get("free", 0)

        # Get ticker prices for valuation
        positions = []
        total_equity = usdt_balance

        try:
            prices = {}
            for ticker in self.client.get_symbol_ticker():
                prices[ticker["symbol"]] = float(ticker["price"])

            for asset, bal in balances.items():
                if asset == "USDT":
                    continue
                sym = f"{asset}USDT"
                price = prices.get(sym, 0)
                qty = bal["free"] + bal["locked"]
                value = qty * price
                total_equity += value
                if qty > 0 and price > 0:
                    positions.append({
                        "symbol": sym,
                        "side": "LONG",
                        "quantity": round(qty, 6),
                        "entry_price": 0,  # Binance doesn't provide avg entry via REST
                        "current_price": round(price, 6),
                        "unrealized_pnl": 0,
                        "pnl_pct": 0,
                        "market_value": round(value, 2),
                    })
        except Exception as e:
            logger.warning("Failed to fetch tickers: %s", e)

        return {
            "total_equity": round(total_equity, 2),
            "balance": round(usdt_balance, 2),
            "initial_balance": 0,
            "total_return": 0,
            "total_return_pct": 0,
            "positions": positions,
        }

    def get_status(self) -> dict[str, Any]:
        return {
            "connected": self._connected,
            "can_trade": self._can_trade,
            "testnet": self.testnet,
            "mode": "real" if (self._connected and self._can_trade) else "simulated",
        }

    # ── order execution ────────────────────────────────

    def execute_market_order(
        self, symbol: str, side: str, quantity: float,
    ) -> dict[str, Any]:
        """Place a real MARKET order on Binance. Returns order dict."""
        if not self._connected:
            return {
                "ok": False,
                "error": "exchange not connected",
                "order_id": "",
                "status": "REJECTED",
            }

        try:
            # Ensure minimum notional for low-value symbols
            qty = quantity
            min_qty = MARKET_ORDER_FILTER_SYMBOLS.get(symbol, 0)
            if min_qty and qty < min_qty:
                qty = min_qty

            order = self.client.create_order(
                symbol=symbol,
                side=side,
                type="MARKET",
                quantity=qty,
            )

            fills = order.get("fills", [])
            avg_price = 0
            executed_qty = 0
            total_cost = 0
            total_fee = 0
            for f in fills:
                p = float(f["price"])
                q = float(f["qty"])
                avg_price = (avg_price * executed_qty + p * q) / (executed_qty + q) if executed_qty + q > 0 else p
                executed_qty += q
                total_cost += p * q
                total_fee += float(f.get("commission", 0))

            return {
                "ok": True,
                "order_id": order["orderId"],
                "symbol": symbol,
                "side": side,
                "quantity": executed_qty,
                "price": round(avg_price, 2),
                "cost": round(total_cost, 2),
                "fee": round(total_fee, 6),
                "status": "FILLED",
                "created_at": order["transactTime"] // 1000,
            }

        except BinanceAPIException as e:
            logger.error("Binance order error: %s", e)
            msg = str(e)
            if "-2015" in msg:
                msg = "API key 没有交易权限(-2015)，请在 Binance API 管理中启用 Enable Trading"
                self._can_trade = False
            return {"ok": False, "error": msg, "order_id": "", "status": "REJECTED"}
        except Exception as e:
            logger.error("Unexpected order error: %s", e)
            return {"ok": False, "error": str(e), "order_id": "", "status": "REJECTED"}

    def get_open_orders(self, symbol: str | None = None) -> list[dict]:
        if not self._connected:
            return []
        try:
            orders = self.client.get_open_orders(symbol=symbol) if symbol else self.client.get_open_orders()
            return [
                {
                    "order_id": o["orderId"],
                    "symbol": o["symbol"],
                    "side": o["side"],
                    "order_type": o["type"],
                    "quantity": float(o["origQty"]),
                    "price": float(o["price"]),
                    "status": o["status"],
                    "created_at": o["time"] // 1000,
                }
                for o in orders
            ]
        except Exception as e:
            logger.warning("Failed to fetch open orders: %s", e)
            return []

    def get_trade_history(self, symbol: str | None = None, limit: int = 50) -> list[dict]:
        if not self._connected:
            return []
        try:
            trades = self.client.get_my_trades(symbol=symbol, limit=limit) if symbol else []
            return [
                {
                    "order_id": t["orderId"],
                    "symbol": t["symbol"],
                    "side": "BUY" if t["isBuyer"] else "SELL",
                    "quantity": float(t["qty"]),
                    "price": float(t["price"]),
                    "cost": float(t["quoteQty"]),
                    "fee": float(t["commission"]),
                    "status": "FILLED",
                    "created_at": t["time"] // 1000,
                }
                for t in trades[-limit:]
            ]
        except Exception as e:
            logger.warning("Failed to fetch trade history: %s", e)
            return []
