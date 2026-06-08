from flask import Blueprint, jsonify, request
from webapi.trade_service import get_trade_service

trades_bp = Blueprint("trades", __name__)


@trades_bp.route("/trade", methods=["POST"])
def place_trade():
    data = request.get_json()
    symbol = data.get("symbol", "").upper()
    side = data.get("side", "BUY")
    quantity = float(data.get("quantity", 0))
    price = data.get("price", None)
    if price is not None:
        price = float(price)

    if not symbol or quantity <= 0:
        return jsonify({"ok": False, "error": "invalid params"}), 400

    svc = get_trade_service()
    order = svc.execute_order(symbol, side, quantity, price)

    if order.get("status") == "REJECTED":
        reason = order.get("error") or order.get("meta", {}).get("reason", "unknown")
        return jsonify({"ok": False, "error": reason}), 400

    return jsonify({
        "ok": True,
        "order": {
            "order_id": order.get("order_id", ""),
            "symbol": order.get("symbol", symbol),
            "side": order.get("side", side),
            "quantity": order.get("quantity", quantity),
            "price": order.get("price", 0),
            "status": order.get("status", "FILLED"),
            "created_at": order.get("created_at", 0),
            "cost": order.get("cost", 0),
            "fallback": order.get("fallback", False),
        },
    })


@trades_bp.route("/trades")
def get_trades():
    svc = get_trade_service()
    return jsonify(svc.get_orders())


@trades_bp.route("/trades/stats")
def get_trade_stats():
    svc = get_trade_service()
    portfolio = svc.get_portfolio()
    return jsonify({
        "total_trades": 0,
        "win_rate": 0,
        "avg_profit": 0,
        "total_return_pct": portfolio["total_return_pct"],
    })
