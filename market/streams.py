from __future__ import annotations
import json
import asyncio
import logging
from typing import Callable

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
    def __init__(self, symbols: list[str], ws_url: str = "wss://stream.binance.com:9443/stream"):
        self.symbols = symbols
        self.ws_url = ws_url
        self._running = False

    async def start(self):
        self._running = True
        params = [f"{s.lower()}@bookTicker" for s in self.symbols]
        while self._running:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.ws_connect(self.ws_url) as ws:
                        await ws.send_json({
                            "method": "SUBSCRIBE",
                            "params": params,
                            "id": 1,
                        })
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                self._on_message(msg.data)
                            elif msg.type == aiohttp.WSMsgType.CLOSED:
                                break
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("WebSocket disconnected, reconnecting in 5s")
                await asyncio.sleep(5)

    def stop(self):
        self._running = False

    def _on_message(self, raw: str):
        book = parse_book_ticker(raw)
        if book is not None:
            GlobalState.read().books[book.symbol] = book
            GlobalState.read().last_update = book.timestamp
