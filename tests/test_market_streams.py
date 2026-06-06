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


def test_parse_book_ticker_symbol_not_present():
    raw = json.dumps({"stream": "x@bookTicker", "data": {"u": 1, "b": "1", "B": "1", "a": "2", "A": "2", "E": 1}})
    assert parse_book_ticker(raw) is None
