from flask import current_app, jsonify, request


def _estado():
    return current_app.config["ESTADO"]


def preparar():
    corpo = request.get_json(silent=True) or {}
    operacao = corpo.get("operacao") or {}
    valido = (
        isinstance(corpo.get("txId"), str)
        and operacao.get("tipo") in ("DEBITO", "CREDITO")
        and isinstance(operacao.get("idConta"), int)
        and isinstance(operacao.get("valor"), (int, float))
        and operacao["valor"] > 0
    )
    if not valido:
        return jsonify({"erro": "Corpo inválido."}), 400
    return jsonify(_estado()["participante"].preparar(corpo))


def decidir():
    corpo = request.get_json(silent=True) or {}
    if not isinstance(corpo.get("txId"), str) or corpo.get("decisao") not in ("COMMIT", "ABORT"):
        return jsonify({"erro": "Corpo inválido."}), 400
    resposta = _estado()["participante"].decidir(corpo)
    return jsonify(resposta), (409 if "erro" in resposta else 200)


def status(tx_id):
    estado = _estado()
    with estado["trava"]:
        coordenacao = estado["coordenacoes"].get(tx_id)
        if coordenacao is None:
            return jsonify({"txId": tx_id, "decisao": "ABORT"})
        return jsonify({"txId": tx_id, "decisao": coordenacao.get("decisao")})


def listar_transacoes():
    estado = _estado()
    with estado["trava"]:
        return jsonify({
            "agencia": estado["id_agencia"],
            "coordenacoes": list(estado["coordenacoes"].values()),
            "participacoes": list(estado["participacoes"].values()),
            "vetor": estado["relogio"].obter_vetor_atual(),
        })
