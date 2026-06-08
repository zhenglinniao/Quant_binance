# QuantDinger

个人量化交易机器人，对接币安交易所，支持实盘与模拟盘双模式并行运行。

## 架构

```
Flask REST API  ←→  Binance API
      ↕
Vue 3 SPA (Web 仪表盘)
```

- **后端**: Python Flask，封装币安现货交易接口
- **前端**: Vue 3 + Vite + TradingView Lightweight Charts
- **策略**: 多实例后台线程驱动，每个策略独立账户

## 特点

- **双模并行** — 每个策略同时运行 Sim（模拟盘）和 Real（实盘）实例，数据完全隔离
- **内置策略** — Trend（EMA 金叉/死叉趋势跟踪）、Grid（网格交易）
- **Web 面板** — 实时查看行情 K 线、持仓、盈亏、策略状态
- **一键启停** — 策略可在网页上随时启动/停止

## 快速开始

### 配置

修改 `config.yaml`，填入币安 API 凭证和策略参数：

```yaml
exchange:
  api_key: "your_api_key"
  secret: "your_secret"
  testnet: false
```

### 启动

```bash
# 后端
cd webapi && python server.py
# 服务运行在 http://localhost:5011

# 前端（新终端）
cd frontend && npm run dev
# 面板运行在 http://localhost:3000
```

### 使用

浏览器打开前端地址 → 在策略管理面板点击"启动" → 观察实时数据和收益。

## 项目结构

```
QuantDinger/
├── webapi/              # 后端
│   ├── server.py         # Flask 入口
│   ├── strategy_runner.py# 策略引擎（Trend / Grid）
│   ├── trade_service.py  # 交易服务（模拟盘账户）
│   ├── binance_executor.py # 币安 API 封装
│   └── routes/           # API 路由
├── frontend/            # 前端
│   └── src/
│       ├── components/   # Vue 组件
│       └── views/        # 页面
├── config.yaml          # 配置文件
└── requirements.txt     # Python 依赖
```
