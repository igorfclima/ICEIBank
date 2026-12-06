import requests
from flask import current_app, g, jsonify, request

import config
from services.autenticacao_interna import cabecalhos_internos


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def _erro_de_entrada(id_origem, id_destino, valor):
    if not (_inteiro(id_origem) and _inteiro(id_destino)) or isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor <= 0:
        return {"erro": "Informe idOrigem, idDestino (inteiros) e valor (> 0)."}, 400
    if id_origem == id_destino:
        return {"erro": "Origem e destino devem ser diferentes."}, 400
    return None


def _resposta(resumo):
    if resumo["resultado"] == "COMMIT":
        return {"mensagem": "Transferência concluída.", "status": "concluida", "idTransferencia": resumo["txId"], **resumo}, 200
    motivo = next((m for m in resumo["motivos"] if m), "Transferência abortada.")
    return {"erro": motivo, "status": "abortada", "idTransferencia": resumo["txId"], **resumo}, 422


def transferir():
    estado = current_app.config["ESTADO"]
    dados = request.get_json(silent=True) or {}
    corpo, codigo = executar_transferencia(estado, dados.get("idOrigem"), dados.get("idDestino"), dados.get("valor"), {"usuario": g.usuario, "papel": g.papel})
    return jsonify(corpo), codigo


def executar_transferencia(estado, id_origem, id_destino, valor, solicitante):
    erro = _erro_de_entrada(id_origem, id_destino, valor)
    if erro:
        return erro

    lider = estado["bully"].lider
    if lider is None:
        return {"erro": "Sem líder eleito no momento. Tente novamente."}, 503

    if lider == estado["id_agencia"]:
        return _resposta(estado["coordenador"].coordenar(id_origem, id_destino, valor, solicitante))

    try:
        resposta = requests.post(
            f"{config.AGENCIAS[lider]['url']}/2pc/coordenar",
            json={"idOrigem": id_origem, "idDestino": id_destino, "valor": valor, "solicitante": solicitante},
            headers=cabecalhos_internos(),
            timeout=15,
        )
        return resposta.json(), resposta.status_code
    except (requests.RequestException, ValueError):
        return {"erro": "Coordenador indisponível. Nada foi aplicado ou será resolvido sozinho; confira o saldo antes de tentar de novo."}, 503


def coordenar_requisicao():
    estado = current_app.config["ESTADO"]
    if estado["bully"].lider != estado["id_agencia"]:
        return jsonify({"erro": "Esta agência não é a líder."}), 409
    dados = request.get_json(silent=True) or {}
    erro = _erro_de_entrada(dados.get("idOrigem"), dados.get("idDestino"), dados.get("valor"))
    if erro:
        return jsonify(erro[0]), erro[1]
    corpo, codigo = _resposta(estado["coordenador"].coordenar(dados["idOrigem"], dados["idDestino"], dados["valor"], dados.get("solicitante")))
    return jsonify(corpo), codigo
