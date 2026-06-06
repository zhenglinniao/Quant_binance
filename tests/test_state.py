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
    assert book.bid_qty == 1.5
    assert book.ask_price == 50010.0
    assert book.ask_qty == 2.0
    assert book.update_id == 1
    assert book.timestamp == 1234567890.0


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
    GlobalState._reset()
