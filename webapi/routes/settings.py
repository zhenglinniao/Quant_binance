import os
import yaml
from flask import Blueprint, jsonify, request

settings_bp = Blueprint("settings", __name__)
BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
CONFIG_PATH = os.path.join(BASE, "config.yaml")


@settings_bp.route("/settings", methods=["GET"])
def get_settings():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return jsonify(yaml.safe_load(f))


@settings_bp.route("/settings", methods=["PUT"])
def update_settings():
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.dump(request.get_json(), f)
    return jsonify({"ok": True})
