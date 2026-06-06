import pytest
from account.balance import BalanceTracker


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
