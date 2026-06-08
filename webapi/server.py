from flask import Flask
from flask_cors import CORS
from webapi.routes.dashboard import dashboard_bp
from webapi.routes.market import market_bp
from webapi.routes.backtest import backtest_bp
from webapi.routes.trades import trades_bp
from webapi.routes.settings import settings_bp
from webapi.strategy_runner import get_strategy_manager


def create_app():
    app = Flask(__name__)
    CORS(app)
    app.register_blueprint(dashboard_bp, url_prefix="/api")
    app.register_blueprint(market_bp, url_prefix="/api")
    app.register_blueprint(backtest_bp, url_prefix="/api")
    app.register_blueprint(trades_bp, url_prefix="/api")
    app.register_blueprint(settings_bp, url_prefix="/api")

    # Initialize strategy runners from config
    mgr = get_strategy_manager()
    mgr.reload_config()

    return app


if __name__ == "__main__":
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    create_app().run(host="0.0.0.0", port=5011, debug=True)
