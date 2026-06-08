import csv
import os
import urllib.request
import json
from flask import Blueprint, jsonify, request

market_bp = Blueprint("market", __name__)
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data")

_symbol_cache = []


def _scan_symbols():
    if _symbol_cache:
        return _symbol_cache
    if not os.path.isdir(DATA_DIR):
        return _symbol_cache
    seen = set()
    for f in os.listdir(DATA_DIR):
        if not f.endswith(".csv"):
            continue
        name = f.replace(".csv", "")
        parts = name.split("_")
        if len(parts) < 3:
            continue
        sym = "_".join(parts[1:-1]).upper()  # e.g. spot_btcusdt_1h -> BTCUSDT
        if sym and sym not in seen:
            seen.add(sym)
            _symbol_cache.append(sym)
    _symbol_cache.sort()
    return _symbol_cache


def _find_csv(symbol):
    symbol_lower = symbol.lower()
    if not os.path.isdir(DATA_DIR):
        return None
    for f in os.listdir(DATA_DIR):
        if not f.endswith(".csv"):
            continue
        name = f.replace(".csv", "").lower()
        parts = name.split("_")
        if len(parts) < 3:
            continue
        file_sym = "_".join(parts[1:-1])
        if file_sym == symbol_lower:
            return os.path.join(DATA_DIR, f)
    return None


def _read_csv(path, limit=200):
    klines = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            klines.append({
                "time": int(float(row["timestamp"])),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row["volume"]),
            })
    return klines[-limit:]


def _fetch_binance_klines(symbol, interval="1h", limit=200):
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
    r = urllib.request.urlopen(url, timeout=10)
    raw = json.loads(r.read())
    return [
        {
            "time": k[0] // 1000,
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4]),
            "volume": float(k[5]),
        }
        for k in raw
    ]


@market_bp.route("/ticker")
def get_ticker():
    """Return real-time ticker price from Binance."""
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    try:
        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
        r = urllib.request.urlopen(url, timeout=5)
        data = json.loads(r.read())
        return jsonify({"symbol": data["symbol"], "price": float(data["price"])})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 502


@market_bp.route("/symbols")
def get_symbols():
    return jsonify(_scan_symbols())


@market_bp.route("/klines")
def get_klines():
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    interval = request.args.get("interval", "1h")
    limit = int(request.args.get("limit", 200))

    local = _find_csv(symbol)
    if local:
        return jsonify(_read_csv(local, limit))

    try:
        return jsonify(_fetch_binance_klines(symbol, interval=interval, limit=limit))
    except Exception as e:
        return jsonify({"ok": False, "error": f"data unavailable for {symbol}: {e}"}), 404
