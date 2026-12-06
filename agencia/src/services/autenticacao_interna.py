import hmac
from functools import wraps

from flask import jsonify, request

import config


def requer_token_interno(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        enviado = request.headers.get("x-token-interno", "")
        if not enviado or not hmac.compare_digest(enviado, config.TOKEN_INTERNO):
            return jsonify({"erro": "Token interno ausente ou inválido."}), 401
        return view(*args, **kwargs)

    return wrapper


def cabecalhos_internos():
    return {"x-token-interno": config.TOKEN_INTERNO}
