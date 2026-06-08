from __future__ import annotations
import json
import time
import asyncio
import logging
import aiohttp

from core.state import GlobalState, OrderBook

logger = logging.getLogger("quantdinger.market")


def parse_book_ticker(raw: str) -> OrderBook | None:
    try:
        msg = json.loads(raw)
        data = msg.get("data", {})
        symbol = data.get("s")
        if not symbol:
            return None
        return OrderBook(
            symbol=symbol,
            bid_price=float(data["b"]),
            bid_qty=float(data["B"]),
            ask_price=float(data["a"]),
            ask_qty=float(data["A"]),
            update_id=int(data["u"]),
            timestamp=float(data.get("E", 0)) / 1000,
        )
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        logger.exception("Failed to parse book ticker")
        return None


class MarketStream:
    def __init__(self, symbols: list[str], rest_base: str = "https://api.binance.com"):
        self.symbols = symbols
        self.rest_base = rest_base
        self._running = False

    async def _poll_loop(self, session: aiohttp.ClientSession) -> None:
        """Poll GET /api/v3/ticker/bookTicker for each symbol every 1s."""
        while self._running:
            try:
                for symbol in self.symbols:
                    url = f"{self.rest_base}/api/v3/ticker/bookTicker?symbol={symbol}"
                    async with session.get(url) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            self._update_book(data)
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("REST poll failed, retrying in 3s")
                await asyncio.sleep(3)

    def _update_book(self, data: dict) -> None:
        try:
            book = OrderBook(
                symbol=data["symbol"],
                bid_price=float(data["bidPrice"]),
                bid_qty=float(data["bidQty"]),
                ask_price=float(data["askPrice"]),
                ask_qty=float(data["askQty"]),
                update_id=int(time.time() * 1000),
                timestamp=time.time(),
            )
            GlobalState.read().books[book.symbol] = book
            GlobalState.read().last_update = book.timestamp
        except (KeyError, TypeError, ValueError):
            logger.exception("Failed to parse REST book ticker")

    async def start(self):
        self._running = True
        async with aiohttp.ClientSession() as session:
            await self._poll_loop(session)

    def stop(self):
        self._running = False
