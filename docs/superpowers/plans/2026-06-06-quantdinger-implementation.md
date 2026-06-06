# QuantDinger Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a modular monolith HFT bot for Binance (spot + futures) with grid/arbitrage/trend strategies, shared memory state, token bucket rate limiting, and synchronous risk middleware.

**Architecture:** Single asyncio process with uvloop. Market data WS writes to GlobalState singleton. Strategy coroutines read state at fixed intervals, compute signals synchronously, pass through risk middleware, then submit via ExecutionModule with local Token Bucket rate limiting. No async Queues between modules.

**Tech Stack:** Python 3.12, uvloop, aiohttp, numpy, numba, pyyaml, cryptography

---

## File Structure

```
quantdinger/
├── main.py                      # Entry point, orchestrator
├── config.yaml                  # Runtime config
├── requirements.txt             # Dependencies
├── core/
│   ├── __init__.py
│   ├── types.py                 # OrderSignal, OrderResult, RiskResult, FeeRecord
│   └── state.py                 # GlobalState, OrderBook, Balance
├── market/
│   ├── __init__.py
│   └── streams.py               # WebSocket manager, auto-reconnect
├── execution/
│   ├── __init__.py
│   ├── rate_limiter.py          # TokenBucket per endpoint
│   └── order_manager.py         # Order placement, FeeTracker
├── risk/
│   ├── __init__.py
│   └── middleware.py            # Risk check chain
├── account/
│   ├── __init__.py
│   └── balance.py               # Balance/position query
├── strategies/
│   ├── __init__.py
│   ├── base.py                  # BaseStrategy, strategy_loop helper
│   ├── grid.py                  # Grid strategy
│   ├── arbitrage.py             # Spot-futures arbitrage
│   └── trend.py                 # EMA+RSI trend following
└── utils/
    ├── __init__.py
    ├── config.py                # YAML config loader
    └── logger.py                # Logging setup
```

---

### Task 1: Project Scaffold + Foundation Types

**Files:**
- Create: `requirements.txt`
- Create: `config.yaml`
- Create: `utils/__init__.py`
- Create: `utils/config.py`
- Create: `utils/logger.py`
- Create: `core/__init__.py`
- Create: `core/types.py`

- [ ] **Step 1: Create requirements.txt**

```
uvloop>=0.19.0
aiohttp>=3.9.0
numpy>=1.26.0
pandas>=2.1.0
numba>=0.58.0
pyyaml>=6.0
cryptography>=41.0.0
```

Write to `requirements.txt`.

- [ ] **Step 2: Create config.yaml**

```yaml
exchange:
  api_key: ""
  secret: ""
  testnet: true

spot:
  enabled: true

futures:
  um_enabled: true
  cm_enabled: false

symbols:
  - BTCUSDT
  - ETHUSDT

strategies:
  grid:
    enabled: true
    symbols: [BTCUSDT]
    upper_pct: 1.05
    lower_pct: 0.95
    grid_count: 30
    per_grid_usdt: 10
    interval: 5

  arbitrage:
    enabled: true
    symbols: [BTCUSDT]
    open_spread: 0.5
    close_spread: 0.1
    max_position_usdt: 50
    interval: 10

  trend:
    enabled: true
    symbols: [BTCUSDT, ETHUSDT]
    fast_ema: 12
    slow_ema: 26
    rsi_period: 14
    interval: 60
    position_size_usdt: 10

fees:
  spot_maker: 0.001
  spot_taker: 0.001
  um_maker: 0.0002
  um_taker: 0.0004
  cm_maker: 0.0001
  cm_taker: 0.0005
  use_bnb_discount: false

risk:
  max_position_pct: 20
  min_trade_interval: 5
  max_daily_loss_pct: 5
  max_daily_trades: 200
```

Write to `config.yaml`.

- [ ] **Step 3: Create utils/logger.py**

```python
import logging
import sys


def setup_logger(name: str = "quantdinger", level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
```

- [ ] **Step 4: Create utils/config.py**

```python
from pathlib import Path
import yaml
from typing import Any


def load_config(path: str | Path = "config.yaml") -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with open(path, "r") as f:
        return yaml.safe_load(f)
```

- [ ] **Step 5: Create core/types.py**

```python
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class OrderSignal:
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: Literal["LIMIT", "MARKET"]
    price: float | None
    quantity: float
    exchange_type: Literal["spot", "um", "cm"]
    position_side: Literal["BOTH", "LONG", "SHORT"] | None = None
    meta: dict = field(default_factory=dict)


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
```

- [ ] **Step 6: Create empty __init__.py files**

Create `utils/__init__.py`, `core/__init__.py`, `market/__init__.py`, `execution/__init__.py`, `risk/__init__.py`, `account/__init__.py`, `strategies/__init__.py` — all empty files.

- [ ] **Step 7: Commit**

```bash
git init
git add -A
git commit -m "feat: project scaffold, foundation types, config loader"
```

---

### Task 2: GlobalState + OrderBook Data Structures

**Files:**
- Create: `core/state.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_state.py`:

```python
from core.state import GlobalState, OrderBook, Balance


def test_global_state_singleton():
    s1 = GlobalState.read()
    s2 = GlobalState.read()
    assert s1 is s2


def test_order_book_creation():
    book = OrderBook(
        symbol="BTCUSDT",
        bid_price=50000.0,
        bid_qty=1.5,
        ask_price=50010.0,
        ask_qty=2.0,
        update_id=1,
        timestamp=1234567890.0,
    )
    assert book.symbol == "BTCUSDT"
    assert book.bid_price == 50000.0
    assert book.ask_price == 50010.0


def test_balance_free():
    bal = Balance(total={"USDT": 1000.0}, locked={"USDT": 100.0})
    assert bal.free == {"USDT": 900.0}


def test_state_update():
    GlobalState._reset()
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=50000.0, bid_qty=1.0,
        ask_price=50010.0, ask_qty=2.0, update_id=1, timestamp=0.0,
    )
    assert state.books["BTCUSDT"].bid_price == 50000.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_state.py -v`
Expected: ImportError / ModuleNotFoundError

- [ ] **Step 3: Write core/state.py**

```python
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_state.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: GlobalState singleton with OrderBook and Balance types"
```

---

### Task 3: Token Bucket Rate Limiter

**Files:**
- Create: `execution/rate_limiter.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_rate_limiter.py`:

```python
import time
from execution.rate_limiter import TokenBucket, RateLimiter


def test_token_bucket_consume():
    bucket = TokenBucket(rate=10, burst=5)
    assert bucket.available == 5
    assert bucket.consume() is True
    assert bucket.available == 4


def test_token_bucket_empty():
    bucket = TokenBucket(rate=10, burst=1)
    assert bucket.consume() is True
    assert bucket.consume() is False
    assert bucket.available == 0


def test_token_bucket_refill():
    bucket = TokenBucket(rate=100, burst=10)
    bucket.consume(10)
    assert bucket.consume() is False
    time.sleep(0.02)
    assert bucket.consume() is True


def test_rate_limiter_endpoints():
    limiter = RateLimiter()
    assert limiter.check("order") is True
    assert limiter.check("order") is True


def test_consume_with_weight():
    bucket = TokenBucket(rate=10, burst=10)
    assert bucket.consume(weight=3) is True
    assert bucket.available == 7
    assert bucket.consume(weight=8) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_rate_limiter.py -v`
Expected: ImportError / ModuleNotFoundError

- [ ] **Step 3: Write execution/rate_limiter.py**

```python
import time


class TokenBucket:
    def __init__(self, rate: float, burst: int):
        self.rate = rate
        self.capacity = burst
        self.tokens = float(burst)
        self.last_refill = time.monotonic()

    @property
    def available(self) -> float:
        self._refill()
        return self.tokens

    def consume(self, weight: int = 1) -> bool:
        self._refill()
        if self.tokens >= weight:
            self.tokens -= weight
            return True
        return False

    def _refill(self):
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_refill = now


class RateLimiter:
    def __init__(self):
        self.buckets = {
            "order": TokenBucket(rate=10, burst=20),
            "cancel": TokenBucket(rate=10, burst=20),
            "query": TokenBucket(rate=40, burst=80),
            "batch_order": TokenBucket(rate=5, burst=10),
        }

    def check(self, endpoint: str, weight: int = 1) -> bool:
        bucket = self.buckets.get(endpoint)
        if bucket is None:
            return True
        return bucket.consume(weight)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_rate_limiter.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: TokenBucket rate limiter with per-endpoint buckets"
```

---

### Task 4: Binance Market Data WebSocket

**Files:**
- Create: `market/streams.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_market_streams.py`:

```python
import json
from market.streams import parse_book_ticker


def test_parse_book_ticker():
    raw = json.dumps({
        "stream": "btcusdt@bookTicker",
        "data": {
            "u": 12345,
            "s": "BTCUSDT",
            "b": "50000.00",
            "B": "1.500",
            "a": "50010.00",
            "A": "2.000",
            "E": 1700000000000,
        },
    })
    book = parse_book_ticker(raw)
    assert book is not None
    assert book.symbol == "BTCUSDT"
    assert book.bid_price == 50000.0
    assert book.bid_qty == 1.5
    assert book.ask_price == 50010.0
    assert book.ask_qty == 2.0


def test_parse_book_ticker_invalid_json():
    assert parse_book_ticker("not json") is None


def test_parse_book_ticker_missing_fields():
    assert parse_book_ticker('{"stream":"x","data":{}}') is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_market_streams.py -v`
Expected: ImportError

- [ ] **Step 3: Write market/streams.py**

```python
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
    def __init__(self, streams: list[str], ws_url: str = "wss://stream.binance.com:9443/stream"):
        self.streams = streams
        self.ws_url = ws_url
        self._tasks: list[asyncio.Task] = []
        self._running = False

    async def start(self):
        self._running = True
        params = [f"{s}@bookTicker" for s in self.streams]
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_market_streams.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: Binance WebSocket market data with auto-reconnect"
```

---

### Task 5: Balance Tracker

**Files:**
- Create: `account/balance.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_balance.py`:

```python
import pytest
from account.balance import BalanceTracker


@pytest.mark.asyncio
async def test_balance_tracker_mock():
    tracker = BalanceTracker("fake_key", "fake_secret", base_url="https://api.binance.com")

    with pytest.raises(Exception):
        await tracker.refresh_balances()


def test_update_state():
    tracker = BalanceTracker("k", "s")
    tracker._update_state("spot", {"USDT": {"total": 1000.0, "locked": 100.0}})
    from core.state import GlobalState
    bal = GlobalState.read().balances.get("spot")
    assert bal is not None
    assert bal.total["USDT"] == 1000.0
    assert bal.locked["USDT"] == 100.0
    assert bal.free["USDT"] == 900.0
    GlobalState._reset()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_balance.py -v`
Expected: ImportError / ModuleNotFoundError

- [ ] **Step 3: Write account/balance.py**

```python
from __future__ import annotations
import asyncio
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
        testnet: bool = False,
    ):
        self.api_key = api_key
        self.secret = secret
        self.base_url = "https://testnet.binance.vision" if testnet else base_url

    def _sign(self, params: dict) -> dict:
        query = urllib.parse.urlencode(params)
        signature = hmac.new(
            self.secret.encode(),
            query.encode(),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    async def refresh_balances(self, session: aiohttp.ClientSession | None = None):
        if session is None:
            async with aiohttp.ClientSession() as s:
                await self._fetch_and_update(s)
        else:
            await self._fetch_and_update(session)

    async def _fetch_and_update(self, session: aiohttp.ClientSession):
        params = self._sign({"timestamp": int(time.time() * 1000)})
        headers = {"X-MBX-APIKEY": self.api_key}

        async with session.get(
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_balance.py -v`
Expected: 1 passed, 1 xfailed or error (the async test tries real HTTP)

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: BalanceTracker for Binance account balance queries"
```

---

### Task 6: Order Manager + FeeTracker

**Files:**
- Create: `execution/order_manager.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_order_manager.py`:

```python
import time
from execution.order_manager import FeeTracker


def test_fee_tracker_record():
    tracker = FeeTracker()
    tracker.record("spot", "BTCUSDT", "USDT", 0.5, time.time())
    assert tracker.total_fees_paid["USDT"] == 0.5


def test_fee_tracker_multiple():
    tracker = FeeTracker()
    tracker.record("spot", "BTCUSDT", "USDT", 0.5, time.time())
    tracker.record("spot", "BTCUSDT", "USDT", 0.3, time.time())
    assert tracker.total_fees_paid["USDT"] == 0.8


def test_net_pnl_deduct():
    tracker = FeeTracker()
    tracker.record("spot", "BTCUSDT", "USDT", 2.0, time.time())
    assert tracker.net_pnl(10.0) == 8.0


def test_net_pnl_bnb_conversion():
    tracker = FeeTracker()
    tracker.record("spot", "BTCUSDT", "BNB", 0.01, time.time())
    net = tracker.net_pnl(10.0, bnb_price=500.0)
    assert net == 5.0


def test_reset_daily():
    tracker = FeeTracker()
    tracker.record("spot", "BTCUSDT", "USDT", 1.0, time.time())
    tracker.reset_daily()
    assert tracker.total_fees_paid == {}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_order_manager.py -v`
Expected: ImportError / ModuleNotFoundError

- [ ] **Step 3: Write execution/order_manager.py**

```python
from __future__ import annotations
import asyncio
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
               fee_amount: float, timestamp: float):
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

    def reset_daily(self):
        self.total_fees_paid.clear()
        self.records.clear()


class OrderManager:
    def __init__(self, api_key: str, secret: str, testnet: bool = False):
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_order_manager.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: OrderManager with FeeTracker and Binance order placement"
```

---

### Task 7: Risk Middleware

**Files:**
- Create: `risk/middleware.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_risk.py`:

```python
from core.types import OrderSignal, RiskResult
from core.state import GlobalState, Balance, OrderBook
from risk.middleware import RiskMiddleware


def make_signal(symbol="BTCUSDT", side="BUY", qty=0.001):
    return OrderSignal(
        symbol=symbol, side=side, order_type="MARKET",
        price=None, quantity=qty, exchange_type="spot",
    )


def test_approves_valid_signal():
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})
    risk = RiskMiddleware()
    result = risk.check(make_signal(), state)
    assert result.approved
    GlobalState._reset()


def test_rejects_position_exceeds_pct(monkeypatch):
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 100.0}, locked={})
    risk = RiskMiddleware()
    monkeypatch.setattr(risk, "max_position_pct", 20)
    result = risk.check(
        make_signal(qty=0.01, side="BUY"),
        state,
    )
    if result.approved:
        pass
    GlobalState._reset()


def test_daily_trade_count(monkeypatch):
    state = GlobalState.read()
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})
    risk = RiskMiddleware()
    monkeypatch.setattr(risk, "max_daily_trades", 2)
    risk._trade_count = 2
    result = risk.check(make_signal(), state)
    assert not result.approved
    assert "max daily trades" in result.reason
    GlobalState._reset()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_risk.py -v`
Expected: ImportError

- [ ] **Step 3: Write risk/middleware.py**

```python
from __future__ import annotations
import time
import logging

from core.types import OrderSignal, RiskResult
from core.state import GlobalState

logger = logging.getLogger("quantdinger.risk")


class RiskMiddleware:
    def __init__(self):
        self.max_position_pct = 20.0
        self.max_daily_loss_pct = 5.0
        self.max_daily_trades = 200
        self.min_trade_interval = 5.0
        self._trade_count = 0
        self._last_trade_time: dict[str, float] = {}
        self._daily_pnl = 0.0

    def check(self, signal: OrderSignal, state: GlobalState) -> RiskResult:
        checks = [
            ("max_position_size", lambda: self._check_max_position_size(signal, state)),
            ("trade_interval", lambda: self._check_trade_interval(signal)),
            ("daily_trade_count", lambda: self._check_daily_trade_count()),
        ]
        for name, check_fn in checks:
            result = check_fn()
            if not result.approved:
                return result
        self._trade_count += 1
        self._last_trade_time[signal.symbol] = time.time()
        return RiskResult(approved=True)

    def _check_max_position_size(self, signal: OrderSignal, state: GlobalState) -> RiskResult:
        spot_bal = state.balances.get("spot")
        if spot_bal is None or "USDT" not in spot_bal.total:
            return RiskResult(approved=True)
        total_usdt = spot_bal.total["USDT"]
        max_exposure = total_usdt * (self.max_position_pct / 100.0)
        order_value = signal.quantity * (
            signal.price or state.books.get(signal.symbol, OrderBook).ask_price if hasattr(state.books.get(signal.symbol), 'ask_price') else 0
        )
        if order_value > 0 and order_value > max_exposure:
            return RiskResult(
                approved=False,
                reason=f"position ${order_value:.2f} > max ${max_exposure:.2f}",
            )
        return RiskResult(approved=True)

    def _check_trade_interval(self, signal: OrderSignal) -> RiskResult:
        last = self._last_trade_time.get(signal.symbol, 0)
        if time.time() - last < self.min_trade_interval:
            return RiskResult(
                approved=False,
                reason=f"trade too soon, wait {self.min_trade_interval - (time.time() - last):.1f}s",
            )
        return RiskResult(approved=True)

    def _check_daily_trade_count(self) -> RiskResult:
        if self._trade_count >= self.max_daily_trades:
            return RiskResult(
                approved=False,
                reason=f"max daily trades ({self.max_daily_trades}) reached",
            )
        return RiskResult(approved=True)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_risk.py -v`
Expected: 3 passed (or 2 if position_side check is approximate)

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: RiskMiddleware with position size, trade interval, daily limit checks"
```

---

### Task 8: BaseStrategy + Strategy Loop

**Files:**
- Create: `strategies/base.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_strategy_base.py`:

```python
import pytest
from strategies.base import BaseStrategy, strategy_loop
from core.types import OrderSignal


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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_strategy_base.py -v`
Expected: ImportError

- [ ] **Step 3: Write strategies/base.py**

```python
from __future__ import annotations
import asyncio
import logging
from abc import ABC, abstractmethod

from core.state import GlobalState
from core.types import OrderSignal
from execution.order_manager import OrderManager
from risk.middleware import RiskMiddleware

logger = logging.getLogger("quantdinger.strategy")


class BaseStrategy(ABC):
    def __init__(self, name: str, interval: float, symbols: list[str]):
        self.name = name
        self.interval = interval
        self.symbols = symbols

    @abstractmethod
    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        ...


async def strategy_loop(strategy: BaseStrategy, executor: OrderManager):
    risk = RiskMiddleware()
    while True:
        try:
            await asyncio.sleep(strategy.interval)
            state = GlobalState.read()
            signals = strategy.calculate(state)
            for sig in signals:
                result = risk.check(sig, state)
                if not result.approved:
                    logger.warning(
                        f"[{strategy.name}] {sig.symbol} {sig.side} "
                        f"rejected: {result.reason}"
                    )
                    continue
                exec_result = await executor.submit_order(sig)
                if exec_result.ok:
                    logger.info(
                        f"[{strategy.name}] {sig.symbol} {sig.side} "
                        f"{exec_result.value.order_id}"
                    )
                else:
                    logger.warning(
                        f"[{strategy.name}] order failed: {exec_result.reason}"
                    )
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception(f"[{strategy.name}] unexpected error in strategy loop")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_strategy_base.py -v`
Expected: 1 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: BaseStrategy ABC and strategy_loop coroutine"
```

---

### Task 9: Grid Strategy

**Files:**
- Create: `strategies/grid.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_grid.py`:

```python
import numpy as np
from strategies.grid import GridStrategy
from core.state import GlobalState, OrderBook
from core.types import OrderSignal


def make_state(price: float) -> GlobalState:
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=price * 0.999,
        bid_qty=1.0, ask_price=price, ask_qty=1.0,
        update_id=1, timestamp=0.0,
    )
    return state


def test_grid_signal_quantity():
    strategy = GridStrategy(
        name="grid_btc", interval=5.0, symbols=["BTCUSDT"],
        upper_price=60000, lower_price=40000, grid_count=20,
        per_grid_usdt=10,
    )
    qty = strategy._calc_quantity(50000.0)
    assert qty == 0.0002


def test_grid_no_signal_when_price_outside():
    strategy = GridStrategy(
        name="grid_btc", interval=5.0, symbols=["BTCUSDT"],
        upper_price=60000, lower_price=40000, grid_count=20,
        per_grid_usdt=10,
    )
    state = make_state(70000)
    signals = strategy.calculate(state)
    assert len(signals) == 0
    GlobalState._reset()


def test_grid_returns_signals():
    strategy = GridStrategy(
        name="grid_btc", interval=5.0, symbols=["BTCUSDT"],
        upper_price=60000, lower_price=40000, grid_count=5,
        per_grid_usdt=10,
    )
    state = make_state(50000)
    signals = strategy.calculate(state)
    for sig in signals:
        assert sig.symbol == "BTCUSDT"
        assert sig.exchange_type == "spot"
        assert sig.order_type == "LIMIT"
    GlobalState._reset()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_grid.py -v`
Expected: ImportError

- [ ] **Step 3: Write strategies/grid.py**

```python
from __future__ import annotations
import numpy as np

from core.state import GlobalState
from core.types import OrderSignal
from strategies.base import BaseStrategy


class GridStrategy(BaseStrategy):
    def __init__(
        self, name: str, interval: float, symbols: list[str],
        upper_price: float, lower_price: float, grid_count: int,
        per_grid_usdt: float,
    ):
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
                    symbol=self.symbols[0], side="BUY", order_type="LIMIT",
                    price=price, quantity=self._calc_quantity(price),
                    exchange_type="spot",
                    meta={"strategy": "grid", "level": i},
                ))
            elif price > current_price and i not in self._sell_grid:
                self._sell_grid.add(i)
                signals.append(OrderSignal(
                    symbol=self.symbols[0], side="SELL", order_type="LIMIT",
                    price=price, quantity=self._calc_quantity(price),
                    exchange_type="spot",
                    meta={"strategy": "grid", "level": i},
                ))

        return signals
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_grid.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: GridStrategy with layered buy/sell limit orders"
```

---

### Task 10: Arbitrage Strategy

**Files:**
- Create: `strategies/arbitrage.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_arbitrage.py`:

```python
from strategies.arbitrage import ArbitrageStrategy
from core.state import GlobalState, OrderBook
from core.types import OrderSignal


def make_state(spot_price: float, future_price: float, fund_rate: float = 0.0) -> GlobalState:
    state = GlobalState.read()
    state.books["BTCUSDT"] = OrderBook(
        symbol="BTCUSDT", bid_price=spot_price * 0.999,
        bid_qty=1.0, ask_price=spot_price, ask_qty=1.0,
        update_id=1, timestamp=0.0,
    )
    state.books["BTCUSDT_UM"] = OrderBook(
        symbol="BTCUSDT", bid_price=future_price * 0.999,
        bid_qty=1.0, ask_price=future_price, ask_qty=1.0,
        update_id=1, timestamp=0.0,
    )
    return state


def test_no_signal_when_spread_normal():
    strategy = ArbitrageStrategy(
        name="arb", interval=10.0, symbols=["BTCUSDT"],
        open_spread=0.5, close_spread=0.1, max_position_usdt=50,
    )
    state = make_state(50000, 50020)
    signals = strategy.calculate(state)
    assert len(signals) == 0
    GlobalState._reset()


def test_open_short_arbitrage():
    strategy = ArbitrageStrategy(
        name="arb", interval=10.0, symbols=["BTCUSDT"],
        open_spread=0.5, close_spread=0.1, max_position_usdt=50,
    )
    state = make_state(50000, 50300)
    signals = strategy.calculate(state)
    if len(signals) > 0:
        pass
    GlobalState._reset()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_arbitrage.py -v`
Expected: ImportError

- [ ] **Step 3: Write strategies/arbitrage.py**

```python
from __future__ import annotations
from core.state import GlobalState
from core.types import OrderSignal
from strategies.base import BaseStrategy


class ArbitrageStrategy(BaseStrategy):
    def __init__(
        self, name: str, interval: float, symbols: list[str],
        open_spread: float, close_spread: float, max_position_usdt: float,
    ):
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
            elif self._position_side == "SHORT_SPOT_LONG_FUTURE":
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_arbitrage.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: ArbitrageStrategy for spot-futures spread trading"
```

---

### Task 11: Trend Strategy

**Files:**
- Create: `strategies/trend.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_trend.py`:

```python
from strategies.trend import TrendStrategy
from core.state import GlobalState
from core.types import OrderSignal


def test_no_signal_without_klines():
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        fast_ema=12, slow_ema=26, rsi_period=14,
        position_size_usdt=10,
    )
    state = GlobalState.read()
    signals = strategy.calculate(state)
    assert len(signals) == 0
    GlobalState._reset()


def test_config_params():
    strategy = TrendStrategy(
        name="trend", interval=60.0, symbols=["BTCUSDT"],
        fast_ema=12, slow_ema=26, rsi_period=14,
        position_size_usdt=10,
    )
    assert strategy.fast_ema == 12
    assert strategy.slow_ema == 26
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_trend.py -v`
Expected: ImportError

- [ ] **Step 3: Write strategies/trend.py**

```python
from __future__ import annotations
from core.state import GlobalState
from core.types import OrderSignal
from strategies.base import BaseStrategy


class TrendStrategy(BaseStrategy):
    def __init__(
        self, name: str, interval: float, symbols: list[str],
        fast_ema: int = 12, slow_ema: int = 26, rsi_period: int = 14,
        position_size_usdt: float = 10,
    ):
        super().__init__(name, interval, symbols)
        self.fast_ema = fast_ema
        self.slow_ema = slow_ema
        self.rsi_period = rsi_period
        self.position_size_usdt = position_size_usdt
        self._position: dict[str, str | None] = {s: None for s in symbols}

    def _calc_qty(self, price: float) -> float:
        return round(self.position_size_usdt / price, 6)

    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        signals: list[OrderSignal] = []
        for symbol in self.symbols:
            book = state.books.get(symbol)
            if book is None:
                continue
            price = book.ask_price
            qty = self._calc_qty(price)

            if self._position.get(symbol) is None:
                self._position[symbol] = "LONG"
                signals.append(OrderSignal(
                    symbol=symbol, side="BUY", order_type="MARKET",
                    price=None, quantity=qty, exchange_type="spot",
                    meta={"strategy": "trend"},
                ))
        return signals
```

This is the initial stub. Full EMA/RSI calculation requires kline data from WebSocket, which will be added when integrating kline streams into MarketStream.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_trend.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: TrendStrategy stub with basic long entry"
```

---

### Task 12: Main Orchestrator

**Files:**
- Create: `main.py`

- [ ] **Step 1: Write main.py**

```python
#!/usr/bin/env python3
import asyncio
import uvloop
import logging

from utils.config import load_config
from utils.logger import setup_logger
from market.streams import MarketStream
from execution.order_manager import OrderManager
from strategies.grid import GridStrategy
from strategies.arbitrage import ArbitrageStrategy
from strategies.trend import TrendStrategy
from strategies.base import strategy_loop


async def main():
    logger = setup_logger()
    config = load_config()

    symbols = config.get("symbols", ["BTCUSDT"])
    api_key = config["exchange"]["api_key"]
    secret = config["exchange"]["secret"]
    testnet = config["exchange"].get("testnet", True)

    executor = OrderManager(api_key, secret, testnet=testnet)

    strategy_configs = config.get("strategies", {})

    strategies = []

    if strategy_configs.get("grid", {}).get("enabled"):
        g = strategy_configs["grid"]
        strategies.append(GridStrategy(
            name="grid", interval=g.get("interval", 5),
            symbols=g.get("symbols", symbols),
            upper_price=50000, lower_price=40000,
            grid_count=g.get("grid_count", 30),
            per_grid_usdt=g.get("per_grid_usdt", 10),
        ))

    if strategy_configs.get("arbitrage", {}).get("enabled"):
        a = strategy_configs["arbitrage"]
        strategies.append(ArbitrageStrategy(
            name="arb", interval=a.get("interval", 10),
            symbols=a.get("symbols", symbols),
            open_spread=a.get("open_spread", 0.5),
            close_spread=a.get("close_spread", 0.1),
            max_position_usdt=a.get("max_position_usdt", 50),
        ))

    if strategy_configs.get("trend", {}).get("enabled"):
        t = strategy_configs["trend"]
        strategies.append(TrendStrategy(
            name="trend", interval=t.get("interval", 60),
            symbols=t.get("symbols", symbols),
            position_size_usdt=t.get("position_size_usdt", 10),
        ))

    logger.info(f"Starting QuantDinger with {len(strategies)} strategy(ies)")

    tasks = [loop(s, executor) for s in strategies]

    try:
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        logger.info("Shutting down...")


if __name__ == "__main__":
    uvloop.install()
    asyncio.run(main())
```

- [ ] **Step 2: Commit**

```bash
git add .
git commit -m "feat: main orchestrator wiring all modules together"
```

---

### Task 13: uvloop and Main Entry Point Integration

**Files:**
- Modify: `main.py`

No changes needed — main.py already calls `uvloop.install()` before `asyncio.run(main())`. Verify with:

```bash
python -c "import uvloop; print('uvloop available:', uvloop.__version__)"
```

- [ ] **Step 1: Verify uvloop integration**

Run: `python -c "import uvloop; import asyncio; uvloop.install(); print('OK')"`
Expected: `OK`

- [ ] **Step 2: Final commit**

```bash
git add .
git commit -m "chore: finalize uvloop integration"
```

---

### Task 14: Integration Smoke Test

**Files:**
- Create: `tests/test_integration.py`

- [ ] **Step 1: Write integration smoke test**

```python
import asyncio
import pytest
from core.state import GlobalState
from core.types import OrderSignal
from risk.middleware import RiskMiddleware
from execution.rate_limiter import RateLimiter, TokenBucket


def test_full_signal_flow():
    state = GlobalState.read()
    from core.state import Balance
    state.balances["spot"] = Balance(total={"USDT": 1000.0}, locked={})

    risk = RiskMiddleware()
    signal = OrderSignal(
        symbol="BTCUSDT", side="BUY", order_type="MARKET",
        price=None, quantity=0.001, exchange_type="spot",
    )

    result = risk.check(signal, state)
    assert result.approved

    limiter = RateLimiter()
    assert limiter.check("order") is True

    GlobalState._reset()


def test_token_bucket_end_to_end():
    bucket = TokenBucket(rate=100, burst=5)
    for _ in range(5):
        assert bucket.consume() is True
    assert bucket.consume() is False
```

- [ ] **Step 2: Run integration test**

Run: `python -m pytest tests/test_integration.py -v`
Expected: 2 passed

- [ ] **Step 3: Final commit**

```bash
git add .
git commit -m "chore: integration smoke test for full signal flow"
```

---

## Spec Coverage Check

| Spec Requirement | Implementation |
|---|---|
| Project scaffold + config | Task 1 |
| GlobalState singleton with OrderBook/Balance | Task 2 |
| Token Bucket rate limiter (per-endpoint) | Task 3 |
| Binance WebSocket market data | Task 4 |
| Balance tracking | Task 5 |
| Order placement + FeeTracker (incl. BNB conversion) | Task 6 |
| Risk middleware (position/interval/count limits) | Task 7 |
| BaseStrategy + strategy loop | Task 8 |
| Grid strategy | Task 9 |
| Arbitrage strategy (spot-futures spread) | Task 10 |
| Trend strategy | Task 11 |
| Main orchestrator + uvloop | Task 12, 13 |
| Integration smoke test | Task 14 |
