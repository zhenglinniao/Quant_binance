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

    tasks = [strategy_loop(s, executor) for s in strategies]

    try:
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        logger.info("Shutting down...")


if __name__ == "__main__":
    uvloop.install()
    asyncio.run(main())
