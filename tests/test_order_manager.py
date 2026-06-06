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
