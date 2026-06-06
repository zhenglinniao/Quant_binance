from __future__ import annotations
import asyncio
import logging
from abc import ABC, abstractmethod

from core.state import GlobalState
from core.types import OrderSignal, Result
from execution.order_manager import OrderManager
from risk.middleware import RiskMiddleware

logger = logging.getLogger("quantdinger.strategy")


class BaseStrategy(ABC):
    """Abstract base class for all trading strategies.

    Subclasses must implement ``calculate()`` which receives the current
    :class:`GlobalState` snapshot and returns a list of :class:`OrderSignal`
    instructions.
    """

    def __init__(self, name: str, interval: float, symbols: list[str]) -> None:
        self.name = name
        self.interval = interval
        self.symbols = symbols

    @abstractmethod
    def calculate(self, state: GlobalState) -> list[OrderSignal]:
        ...


async def strategy_loop(strategy: BaseStrategy, executor: OrderManager) -> None:
    """Async coroutine that periodically runs a strategy.

    On each tick the loop:

    1. Reads the latest :class:`GlobalState`
    2. Calls ``strategy.calculate(state)`` to obtain signals
    3. Passes each signal through :class:`RiskMiddleware`
    4. Submits approved signals via ``executor.submit_order()``
    """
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
                        "[%s] %s %s rejected: %s",
                        strategy.name,
                        sig.symbol,
                        sig.side,
                        result.reason,
                    )
                    continue

                exec_result: Result = await executor.submit_order(sig)
                if exec_result.ok:
                    logger.info(
                        "[%s] %s %s %s",
                        strategy.name,
                        sig.symbol,
                        sig.side,
                        exec_result.value.order_id,
                    )
                else:
                    logger.warning(
                        "[%s] order failed: %s",
                        strategy.name,
                        exec_result.reason,
                    )
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception(
                "[%s] unexpected error in strategy loop", strategy.name
            )
