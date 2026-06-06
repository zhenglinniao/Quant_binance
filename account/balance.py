from __future__ import annotations
import hashlib
import hmac
import logging
import time
import urllib.parse

import aiohttp

from core.state import GlobalState, Balance

logger = logging.getLogger("quantdinger.account")


class BalanceTracker:
    def __init__(
        self,
        api_key: str,
        secret: str,
        base_url: str = "https://api.binance.com",
    ):
        self.api_key = api_key
        self.secret = secret
        self.base_url = base_url
        self._session: aiohttp.ClientSession | None = None

    def _sign(self, params: dict) -> dict:
        query = urllib.parse.urlencode(params)
        signature = hmac.new(
            self.secret.encode(),
            query.encode(),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    async def refresh_balances(self):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        await self._fetch_and_update()

    async def _fetch_and_update(self):
        params = self._sign({"timestamp": int(time.time() * 1000)})
        headers = {"X-MBX-APIKEY": self.api_key}

        async with self._session.get(
            f"{self.base_url}/api/v3/account", params=params, headers=headers
        ) as resp:
            if resp.status != 200:
                logger.error(f"Balance fetch failed: {resp.status}")
                return
            data = await resp.json()

        balances: dict[str, dict[str, float]] = {}
        for bal in data.get("balances", []):
            free = float(bal["free"])
            locked = float(bal["locked"])
            if free > 0 or locked > 0:
                balances[bal["asset"]] = {"total": free + locked, "locked": locked}

        self._update_state("spot", balances)

    def _update_state(self, exchange: str, balances: dict[str, dict[str, float]]):
        total = {k: v["total"] for k, v in balances.items()}
        locked = {k: v["locked"] for k, v in balances.items()}
        GlobalState.read().balances[exchange] = Balance(total=total, locked=locked)

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
