from __future__ import annotations
import csv
import math
import random
from dataclasses import dataclass


@dataclass
class Kline:
    timestamp: float
    open: float
    high: float
    low: float
    close: float
    volume: float


class DataFeed:
    """Iterates through klines in chronological order."""

    def __init__(self, klines: list[Kline]) -> None:
        self.klines = sorted(klines, key=lambda k: k.timestamp)
        self._index = 0

    def __iter__(self):
        return self

    def __next__(self) -> Kline:
        if self._index >= len(self.klines):
            raise StopIteration
        k = self.klines[self._index]
        self._index += 1
        return k

    @property
    def current(self) -> Kline | None:
        if 0 < self._index <= len(self.klines):
            return self.klines[self._index - 1]
        return None

    def reset(self) -> None:
        self._index = 0


class CsvDataLoader:
    @staticmethod
    def load(filepath: str) -> list[Kline]:
        klines: list[Kline] = []
        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                klines.append(Kline(
                    timestamp=float(row["timestamp"]),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]),
                ))
        return klines

    @staticmethod
    def save(filepath: str, klines: list[Kline]) -> None:
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
            for k in klines:
                writer.writerow([
                    f"{k.timestamp:.3f}",
                    f"{k.open:.2f}",
                    f"{k.high:.2f}",
                    f"{k.low:.2f}",
                    f"{k.close:.2f}",
                    f"{k.volume:.4f}",
                ])


class SyntheticDataGenerator:
    """Generate synthetic OHLCV data for backtesting."""

    @staticmethod
    def generate(
        start_price: float = 50000.0,
        days: int = 30,
        interval_minutes: int = 1,
        volatility: float = 0.001,
        volume_mean: float = 50.0,
        volume_std: float = 20.0,
    ) -> list[Kline]:
        klines: list[Kline] = []
        price = start_price
        intervals = int(days * 24 * 60 // interval_minutes)
        now = random.randint(1000000000, 2000000000)

        for i in range(intervals):
            change = price * random.gauss(0, volatility)
            open_p = price
            close_p = price + change
            high_p = max(open_p, close_p) * (1 + abs(random.gauss(0, volatility * 0.5)))
            low_p = min(open_p, close_p) * (1 - abs(random.gauss(0, volatility * 0.5)))
            vol = max(0.1, random.gauss(volume_mean, volume_std))

            klines.append(Kline(
                timestamp=now + i * interval_minutes * 60,
                open=round(open_p, 2),
                high=round(high_p, 2),
                low=round(low_p, 2),
                close=round(close_p, 2),
                volume=round(vol, 4),
            ))
            price = close_p

        return klines

    @staticmethod
    def generate_pair(
        start_spot: float = 50000.0,
        start_future: float | None = None,
        days: int = 30,
        interval_minutes: int = 1,
        spot_vol: float = 0.001,
        futures_vol: float = 0.0012,
        basis_mean: float = 0.0005,
        basis_std: float = 0.005,
        volume_mean: float = 50.0,
        volume_std: float = 20.0,
    ) -> tuple[list[Kline], list[Kline]]:
        """Generate correlated spot + futures klines for arbitrage testing."""
        if start_future is None:
            start_future = start_spot * 1.001

        spot_klines = SyntheticDataGenerator.generate(
            start_price=start_spot,
            days=days,
            interval_minutes=interval_minutes,
            volatility=spot_vol,
            volume_mean=volume_mean,
            volume_std=volume_std,
        )

        future_klines: list[Kline] = []
        for k in spot_klines:
            basis_pct = random.gauss(basis_mean, basis_std)
            basis = k.close * basis_pct
            future_klines.append(Kline(
                timestamp=k.timestamp,
                open=round(k.open + basis, 2),
                high=round(k.high + basis * (1 + abs(random.gauss(0, 0.3))), 2),
                low=round(k.low + basis * (1 - abs(random.gauss(0, 0.3))), 2),
                close=round(k.close + basis, 2),
                volume=k.volume,
            ))

        return spot_klines, future_klines
