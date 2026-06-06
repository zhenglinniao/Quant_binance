# QuantDinger 设计文档

> 个人量化交易机器人 · 币安 · 百秒级 · Python 3.12
> 日期: 2026-06-06

---

## 1. 项目定位

**QuantDinger** 是一个个人使用的小额高频量化交易机器人，运行于币安交易所。

核心原则：
- **小额高频，积少成多** — 每次小额盈利，不追求单笔大收益
- **可靠性优先** — 架构简洁，减少故障点
- **个人项目** — 不追求机构级规模，专注稳定运行

支持交易类型：
- 现货 (Spot)
- U本位永续合约 (UM Futures)
- 币本位永续合约 (CM Futures)

初始策略：
- 网格策略 (Grid Trading)
- 期现套利 (Spot-Futures Arbitrage)
- 趋势跟踪 (Trend Following)

---

## 2. 技术栈

| 层次 | 技术选型 | 理由 |
|------|---------|------|
| 语言 | Python 3.12 | 生态成熟，兼容性好，长期维护 |
| 事件循环 | uvloop | 替代 asyncio 原生循环，更低开销 |
| HTTP/WS | aiohttp | 异步 HTTP 客户端 + WebSocket |
| 重度计算 | ProcessPoolExecutor / Numba | 不阻塞事件循环，释放 GIL |
| 依赖管理 | pip + requirements.txt | 简单可靠 |
| 部署 | Linux 云服务器 (新加坡/香港/东京) | 低延迟连接币安 |

---

## 3. 整体架构

### 3.1 模式：模块化单体 (Modular Monolith)

单进程运行，模块间通过共享内存（GlobalState）通信，而非消息队列。

### 3.2 架构图

```
┌─ uvloop Event Loop ─────────────────────────────────────────────┐
│                                                                  │
│  Market Data Coroutine (单体)                                       │
│  WS → parse → writes to GlobalState                              │
│                                                                  │
│  Strategy Coroutine (多个)                                         │
│  定时醒来 → read State → calculate → risk check → submit order      │
│                                                                  │
│  Risk Middleware (同步)                                           │
│  check(signal) → Pass/Reject                                     │
│                                                                  │
│  Execution Module (同步调用)                                       │
│  Token Bucket 预检 → HTTP request to Binance                      │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### 3.3 数据流

```
Binance WS
    │
    ▼
MarketData Coroutine ───写入──→ GlobalState (books, balances, positions)
                                      │
                                      │ 读取
                                      ▼
                              Strategy.calculate()
                                      │
                                      ▼ signal
                              RiskMiddleware.check()
                                      │ approved
                                      ▼
                              Execution.submit_order()
                                      │
                                      ▼ Token Bucket ──→ Binance REST API
```

### 3.4 关键设计决策

| 决策 | 选择 | 原因 |
|------|------|------|
| 模块间通信 | 共享 State 对象 (无 Queue) | 消除上下文切换开销 |
| 风控模式 | 同步 Middleware (非独立协程) | 简化流程，避免并发竞态 |
| 限流方式 | 本地 Token Bucket | 不等 429，提前熔断 |
| 策略计算 | 同步方法 + 可选 ProcessPoolExecutor | 百秒级策略同步调用足够 |

---

## 4. 模块设计

### 4.1 GlobalState (共享状态)

```python
@dataclass
class GlobalState:
    books: dict[str, OrderBook]       # "BTCUSDT" → OrderBook
    balances: dict[str, Balance]      # "spot" / "um" / "cm"
    positions: dict[str, Position]    # 合约持仓
    last_update: float                # 最后更新时间戳

    @staticmethod
    def read() -> GlobalState:
        return _INSTANCE              # 单例引用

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
    total: dict[str, float]           # "USDT" → 总额
    locked: dict[str, float]          # "USDT" → 冻结额
    @property
    def free(self) -> dict[str, float]:
        return {k: v - self.locked.get(k, 0)
                for k, v in self.total.items()}
```

**写入规则：** 仅 MarketData 协程写入。收到 WS tick 直接更新对应字段。
**读取规则：** 其余所有模块只读。asyncio 单线程保证无锁安全。

### 4.2 MarketData (行情模块)

职责：维护 WebSocket 连接，更新 GlobalState。

- 启动时订阅配置中的交易对 stream
- 使用 `stream.binance.com:9443` 合并订阅
- 订阅 bookTicker（最优买卖价）和 depth（订单簿快照）
- 每条消息解析后直接写入 `_INSTANCE.books[symbol]`
- 内置自动重连逻辑 + 心跳保活
- 不执行任何计算，不做任何判断

```
订阅示例:
wss://stream.binance.com:9443/stream
  {"method": "SUBSCRIBE",
   "params": ["btcusdt@bookTicker", "ethusdt@bookTicker"],
   "id": 1}
```

### 4.3 Strategy Engine (策略引擎)

**策略接口：**

```python
@dataclass
class OrderSignal:
    symbol: str
    side: Literal["BUY", "SELL"]
    type: Literal["LIMIT", "MARKET"]
    price: float | None
    quantity: float
    exchange_type: Literal["spot", "um", "cm"]
    position_side: Literal["BOTH", "LONG", "SHORT"] | None
    meta: dict = field(default_factory=dict)   # 策略附加信息

class BaseStrategy(ABC):
    name: str
    interval: float            # 唤醒间隔 (秒)
    symbols: list[str]

    @abstractmethod
    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        """纯同步方法。重计算走 ProcessPoolExecutor。"""
        ...
```

**策略循环 (主协程)：**

```python
async def strategy_loop(strategy: BaseStrategy, exec: ExecutionModule):
    risk = RiskMiddleware()
    while True:
        await asyncio.sleep(strategy.interval)
        state = GlobalState.read()
        signals = strategy.calculate(state)           # 纯同步
        for sig in signals:
            result = risk.check(sig, state)            # 同步风控检查
            if not result.approved:
                continue
            await exec.submit_order(sig)               # 异步 HTTP 请求
```

### 4.4 Risk Middleware (风控中间件)

同步函数链，逐项检查：

```python
class RiskMiddleware:
    def check(self, signal: OrderSignal, state: GlobalState) -> RiskResult:
        checks = [
            self._check_max_position_size,
            self._check_max_drawdown,
            self._check_trade_interval,
            self._check_price_deviation,
            self._check_daily_loss,
            self._check_daily_trade_count,    # 小额高频保护
        ]
        for check in checks:
            if not (result := check(signal, state)).approved:
                return result
        return RiskResult(approved=True)
```

风控规则 (适配小额定位)：
- 单币持仓 ≤ 总资金 20%
- 同一标的两次交易 ≥ N 秒 (如 trend 策略 60s)
- 价格偏离参考价 ≥ X% 拒绝 (异常价格保护)
- 当日亏损 ≥ 总资金 X% 禁止开仓
- 每日最大交易次数限制 (防策略失控)

### 4.5 Execution Module (执行模块)

```python
class ExecutionModule:
    def __init__(self, api_key: str, secret: str):
        self.limiter = RateLimiter()
        self.base_urls = {
            "spot": "https://api.binance.com",
            "um":   "https://fapi.binance.com",
            "cm":   "https://dapi.binance.com",
        }

    def submit_order(self, signal: OrderSignal) -> Result[OrderResult]:
        # 1. 本地限流
        if not self.limiter.check("order"):
            return Result(ok=False, reason="rate_limited")
        # 2. 签名
        payload = self._sign(signal)
        # 3. 发送
        resp = await self.session.post(...)
        # 4. 解析响应，更新 balance
        ...
```

### 4.6 Fee Tracker (手续费追踪)

Binance 手续费规则（标准费率）：

| 交易类型 | Maker | Taker | 说明 |
|---------|-------|-------|------|
| 现货 | 0.1% | 0.1% | 用 BNB 支付可打 75 折 |
| U本位合约 | 0.02% | 0.04% | 分 maker/taker |
| 币本位合约 | 0.01% | 0.05% | 分 maker/taker |

**手续费对策略的影响（小额交易尤其重要）：**
- 现货做一次买卖循环 = 0.2% 成本（0.1% 买 + 0.1% 卖）
- 如果网格每格盈利只有 0.3%，手续费吃掉 2/3 利润
- 期现套利开仓 + 平仓共 4 笔交易，手续费累积不可忽略

```python
@dataclass
class FeeRecord:
    exchange_type: str
    symbol: str
    fee_asset: str          # "USDT" / "BNB" / "BTC"
    fee_amount: float
    timestamp: float

class FeeTracker:
    """
    每笔成交后记录手续费, 累计到 total_fees_paid。
    策略计算 P&L 时扣除对应手续费。

    注意: 若 use_bnb_discount = true, Binance 以 BNB 收取手续费,
    此时 net_pnl 需通过当前 BNB/USDT 汇率折算后扣除。
    """
    def __init__(self):
        self.total_fees_paid: dict[str, float] = {}  # asset → total
        self.records: list[FeeRecord] = []

    def record(self, fill: FillInfo):
        """
        从 Binance 成交回包里提取手续费。
        GET /api/v3/myTrades → commission + commissionAsset
        """
        self.total_fees_paid[fill.commission_asset] = \
            self.total_fees_paid.get(fill.commission_asset, 0) + \
            float(fill.commission)
        self.records.append(FeeRecord(...))

    def net_pnl(self, gross_pnl: float, settle_asset: str = "USDT",
                bnb_price: float | None = None) -> float:
        """
        扣手续费后的净盈亏。
        如果手续费以 BNB 计价, 需传入 bnb_price 做换算。
        """
        total_fee = 0.0
        for asset, amount in self.total_fees_paid.items():
            if asset == settle_asset:
                total_fee += amount
            elif asset == "BNB" and bnb_price is not None:
                total_fee += amount * bnb_price   # BNB → USDT 折算
            else:
                # 其他币种手续费, 忽略或按需处理
                pass
        return gross_pnl - total_fee

    def reset_daily(self):
        """每日重置累计值"""
        self.total_fees_paid.clear()
        self.records.clear()
```

**策略阈值建议 (考虑手续费后)：**
- Grid: 每格盈利至少覆盖 2 倍手续费 (≥ 0.4% spread)
- Arbitrage: 开仓价差至少覆盖 4 笔手续费 (≥ 0.3%)
- Trend: 止盈点位考虑买卖两次手续费

---

## 5. Token Bucket 限流器

每个 Binance API 端点独立配额，发包前预检：

| 端点 | 速率 (token/s) | 突发 | 对应 Binance 接口 |
|------|---------------|------|------------------|
| order | 10 | 20 | POST /api/v3/order |
| cancel | 10 | 20 | DELETE /api/v3/order |
| query | 40 | 80 | GET /api/v3/order |
| batch_order | 5 | 10 | POST /api/v3/batchOrders |

```python
class TokenBucket:
    def __init__(self, rate: float, burst: int):
        self.rate = rate
        self.capacity = burst
        self.tokens = burst
        self.last_refill = time.monotonic()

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
```

---

## 6. 策略设计

### 6.1 网格策略 (GridStrategy)

**核心逻辑：** 在价格区间内挂多层买卖单，吃震荡差。

- 自定上下界和网格层数
- 每隔 interval 检查价格穿过哪些网格线
- 只在被穿过的网格反向挂单 (减少无效订单)
- 小额定位 → 网格层数更多 (如 30-50 层)，每层间距更小
- 每层使用 LIMIT 订单

```
配置示例:
  upper_price: 105% 现价
  lower_price: 95%  现价
  grid_count: 30
  interval: 5s
  per_grid_amount: 10 USDT
```

### 6.2 期现套利 (ArbitrageStrategy)

**核心逻辑：** 监测永续合约与现货价差。

- 定期读取 spot 和 um 的 OrderBook
- 计算价差百分比: `(future_price - spot_price) / spot_price * 100`
- 价差 > 阈值 → 做空合约 + 做多现货 (吃资金费率 + 价差回归)
- 价差 < 负阈值 → 做多合约 + 做空现货
- 价差收敛到阈值内 → 平仓
- 小额定位 → 单笔套利用 20-50 USDT

**⚠ 资金分摊注意事项（小额交易尤其重要）：**
- 套利需要**同时在现货和合约两边都有 USDT**（买现货 + 合约保证金）
- 假设总资金 100 USDT，单笔套利用 50 USDT 买现货 + 50 USDT 做保证金
- 实际盈亏是按**总资金 100 USDT** 来算收益率，而非 50 USDT
- 资金费率也会影响持仓成本，建议监控并计入 P&L

```
配置示例:
  open_spread: 0.5%     # 开仓阈值
  close_spread: 0.1%    # 平仓阈值
  max_position: 50 USDT
  interval: 10s
```

### 6.3 趋势策略 (TrendStrategy)

**核心逻辑：** 多时间框架趋势跟踪。

- 缓存 1m K-line 数据 (从 WebSocket kline stream 更新)
- EMA 金叉/死叉判断方向
- RSI 过滤超买超卖
- 小额定位 → 小仓位试探入场，盈利加仓

```
配置示例:
  fast_ema: 12
  slow_ema: 26
  rsi_period: 14
  rsi_oversold: 30
  rsi_overbought: 70
  interval: 60s
  position_size: 10 USDT
```

---

## 7. 部署配置

### 7.1 Python 版本

推荐 **Python 3.12**。3.11 亦可兼容，3.13 暂不推荐（部分库兼容待验证）。

### 7.2 requirements.txt

```
uvloop>=0.19.0
aiohttp>=3.9.0
numpy>=1.26.0
pandas>=2.1.0
numba>=0.58.0
pyyaml>=6.0
cryptography>=41.0.0     # Binance API 签名
```

### 7.3 config.yaml 结构

```yaml
exchange:
  api_key: ""
  secret: ""
  testnet: true          # 先跑测试网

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
  spot_maker: 0.001          # 0.1%
  spot_taker: 0.001
  um_maker: 0.0002           # 0.02%
  um_taker: 0.0004           # 0.04%
  cm_maker: 0.0001
  cm_taker: 0.0005
  use_bnb_discount: false    # 是否使用 BNB 支付手续费

risk:
  max_position_pct: 20
  min_trade_interval: 5
  max_daily_loss_pct: 5
  max_daily_trades: 200
```

### 7.4 运行方式

```bash
# 安装依赖
pip install -r requirements.txt

# 启动
python main.py

# 生产建议: systemd / tmux + 自动重启
```

---

## 8. 项目目录结构

```
quantdinger/
├── main.py                  # 入口, orchestrator
├── config.yaml              # 配置文件
├── requirements.txt
├── market/
│   ├── __init__.py
│   ├── streams.py           # WebSocket 连接
│   └── book.py              # OrderBook 数据结构
├── strategies/
│   ├── __init__.py
│   ├── base.py              # BaseStrategy, OrderSignal
│   ├── grid.py
│   ├── arbitrage.py
│   └── trend.py
├── execution/
│   ├── __init__.py
│   ├── order_manager.py     # 下单/撤单
│   └── rate_limiter.py      # Token Bucket
├── risk/
│   ├── __init__.py
│   └── middleware.py        # 风控检查链
├── account/
│   ├── __init__.py
│   └── balance.py           # 余额、持仓查询
├── core/
│   ├── __init__.py
│   ├── state.py             # GlobalState 定义
│   └── types.py             # 公共数据类型
└── utils/
    ├── __init__.py
    ├── logger.py
    └── config.py            # YAML 加载
```

---

## 9. 安全与注意事项

- API Key 仅开启交易权限，不要开启提现权限
- 优先使用 **Binance Testnet** 做前期的策略验证
- `config.yaml` 加入 `.gitignore`，避免 API Key 泄露
- 建议设置每日最大亏损上限（策略内 + 交易所 API 层面双重保护）
- 服务器建议使用新加坡/香港/东京节点，延迟最低

---

## 10. 下一步

1. 实现 core 层：GlobalState、公共数据类型
2. 实现 market 层：WebSocket 连接与数据解析
3. 实现 execution 层：Token Bucket、订单接口
4. 实现 risk 层：风控检查链
5. 实现每个策略（grid → arbitrage → trend）
6. 集成测试：Testnet 模拟交易
7. 实盘运行：从小额开始逐步验证
