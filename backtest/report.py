from __future__ import annotations
import math
from dataclasses import dataclass, field


@dataclass
class BacktestReport:
    initial_balance: float
    final_balance: float
    positions: dict[str, float]
    trades: list[dict]
    balance_history: list[float]
    price_history: list[float]

    @property
    def total_return(self) -> float:
        return self.final_balance - self.initial_balance

    @property
    def total_return_pct(self) -> float:
        if self.initial_balance == 0:
            return 0.0
        return (self.final_balance - self.initial_balance) / self.initial_balance * 100

    @property
    def total_trades(self) -> int:
        return len(self.trades)

    @property
    def total_fees(self) -> float:
        return sum(t["fee"] for t in self.trades)

    @property
    def win_rate(self) -> float:
        """Estimate win rate by comparing consecutive buy/sell pairs."""
        buys: list[dict] = [t for t in self.trades if t["side"] == "BUY"]
        sells: list[dict] = [t for t in self.trades if t["side"] == "SELL"]

        wins = 0
        total = min(len(buys), len(sells))
        if total == 0:
            return 0.0

        for buy, sell in zip(buys[:total], sells[:total]):
            buy_value = buy["cost"]
            sell_value = sell["cost"]
            if sell_value > buy_value:
                wins += 1

        return wins / total * 100

    @property
    def max_drawdown(self) -> float:
        """Maximum peak-to-trough decline as a percentage."""
        if not self.balance_history:
            return 0.0
        peak = self.balance_history[0]
        mdd = 0.0
        for value in self.balance_history:
            if value > peak:
                peak = value
            dd = (peak - value) / peak if peak > 0 else 0
            if dd > mdd:
                mdd = dd
        return mdd * 100

    @property
    def sharpe_ratio(self) -> float:
        """Annualized Sharpe ratio from daily returns."""
        if len(self.balance_history) < 2:
            return 0.0
        daily_returns: list[float] = []
        for i in range(1, len(self.balance_history)):
            prev = self.balance_history[i - 1]
            if prev > 0:
                daily_returns.append(
                    (self.balance_history[i] - prev) / prev
                )

        if not daily_returns:
            return 0.0
        mean_r = sum(daily_returns) / len(daily_returns)
        if len(daily_returns) < 2:
            return 0.0
        variance = sum((r - mean_r) ** 2 for r in daily_returns) / (len(daily_returns) - 1)
        std_r = math.sqrt(variance)
        if std_r == 0:
            return 0.0
        return (mean_r / std_r) * math.sqrt(365)

    def summary(self) -> str:
        lines = [
            "=" * 50,
            "  Backtest Report",
            "=" * 50,
            f"  Initial Balance:  ${self.initial_balance:>10.2f}",
            f"  Final Balance:    ${self.final_balance:>10.2f}",
            f"  Total Return:     ${self.total_return:>+10.2f}  ({self.total_return_pct:+.2f}%)",
            f"  Total Trades:      {self.total_trades:>10d}",
            f"  Win Rate:          {self.win_rate:>9.1f}%",
            f"  Max Drawdown:      {self.max_drawdown:>9.2f}%",
            f"  Sharpe Ratio:      {self.sharpe_ratio:>9.2f}",
            f"  Total Fees:       ${self.total_fees:>10.2f}",
            f"  Open Positions:    {len(self.positions):>10d}",
            "-" * 50,
        ]
        return "\n".join(lines)
