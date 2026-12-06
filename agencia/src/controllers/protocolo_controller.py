from flask import current_app, jsonify


def listar_transacoes():
    estado = current_app.config["ESTADO"]
    with estado["trava"]:
        return jsonify({
            "agencia": estado["id_agencia"],
            "coordenacoes": estado["coordenacoes"],
            "participacoes": estado["participacoes"],
        })
