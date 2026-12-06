from flask import current_app, jsonify


def saude():
    return jsonify({"status": "ok", "agencia": current_app.config["ESTADO"]["id_agencia"]})
