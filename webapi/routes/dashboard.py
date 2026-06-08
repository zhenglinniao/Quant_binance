from flask import Blueprint, jsonify, request
from webapi.trade_service import get_trade_service
from webapi.strategy_runner import get_strategy_manager

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/status")
def get_status():
    svc = get_trade_service()
    return jsonify({
        "running": True,
        "mode": svc.mode,
        "details": svc.get_status(),
    })


@dashboard_bp.route("/portfolio")
def get_portfolio():
    return jsonify(get_trade_service().get_portfolio())


@dashboard_bp.route("/mode", methods=["POST"])
def set_mode():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "real")
    svc = get_trade_service()
    svc.set_mode(mode)
    return jsonify({"ok": True, "mode": svc.mode})


@dashboard_bp.route("/strategies")
def get_strategies():
    mgr = get_strategy_manager()
    return jsonify(mgr.get_all_info())


@dashboard_bp.route("/strategies/<name>/start", methods=["POST"])
def start_strategy(name: str):
    mgr = get_strategy_manager()
    runner = mgr.get_runner(name)
    if not runner:
        return jsonify({"ok": False, "error": f"strategy '{name}' not found"}), 404
    err = runner.start()
    if err:
        return jsonify({"ok": False, "error": err}), 409
    return jsonify({"ok": True, "name": name, "status": runner.get_info()})


@dashboard_bp.route("/strategies/<name>/stop", methods=["POST"])
def stop_strategy(name: str):
    mgr = get_strategy_manager()
    runner = mgr.get_runner(name)
    if not runner:
        return jsonify({"ok": False, "error": f"strategy '{name}' not found"}), 404
    runner.stop()
    return jsonify({"ok": True, "name": name, "status": runner.get_info()})


@dashboard_bp.route("/strategies/<name>/portfolio")
def get_strategy_portfolio(name: str):
    runner = get_strategy_manager().get_runner(name)
    if not runner:
        return jsonify({"error": "strategy not found"}), 404
    return jsonify(runner.get_portfolio())


@dashboard_bp.route("/strategies/<name>/trades")
def get_strategy_trades(name: str):
    runner = get_strategy_manager().get_runner(name)
    if not runner:
        return jsonify({"error": "strategy not found"}), 404
    return jsonify(runner.get_trades())
