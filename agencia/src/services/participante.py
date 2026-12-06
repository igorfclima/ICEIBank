import threading
import time

import requests

import config
from services.autenticacao_interna import cabecalhos_internos
from services.falhas import falhar
from services.saldo import saldo_disponivel

TIMEOUT_S = 2
INTERVALO_RESOLUCAO_S = 3
ATRASO_INICIAL_S = 0.5


def _autorizado(solicitante, conta):
    if not solicitante:
        return True
    return solicitante.get("papel") == "operador" or conta.get("dono") == solicitante.get("usuario")


class Participante:
    def __init__(self, estado):
        self.estado = estado
        self._avisou_bloqueio = set()
        self._resolvendo = threading.Lock()

    def preparar(self, corpo):
        estado = self.estado
        tx_id = corpo["txId"]
        operacao = corpo["operacao"]
        coordenador = corpo.get("coordenador")
        chave = f"{tx_id}:{operacao['tipo']}"

        with estado["trava"]:
            if corpo.get("vetorEnvio"):
                estado["relogio"].ao_receber(corpo["vetorEnvio"])

            existente = estado["participacoes"].get(chave)
            if existente:
                voto = "NAO" if existente["estado"] == "ABORTADO" else "SIM"
                return {"voto": voto, "vetorEnvio": estado["relogio"].ao_enviar()}

            conta = estado["contas"].get(operacao["idConta"])
            motivo = None
            if not conta:
                motivo = "Conta não encontrada nesta agência."
            elif operacao["tipo"] == "DEBITO" and not _autorizado(corpo.get("solicitante"), conta):
                motivo = "Sem permissão para esta conta."
            elif operacao["tipo"] == "DEBITO" and saldo_disponivel(conta) < operacao["valor"]:
                motivo = "Saldo insuficiente."

            if motivo:
                estado["participacoes"][chave] = {"txId": tx_id, "coordenador": coordenador, "operacao": operacao, "estado": "ABORTADO", "motivo": motivo}
                estado["registro"].registrar("2PC_VOTO_NAO", estado["relogio"].evento_local(), {"txId": tx_id, "motivo": motivo})
                resposta = {"voto": "NAO", "motivo": motivo, "vetorEnvio": estado["relogio"].ao_enviar()}
            else:
                if operacao["tipo"] == "DEBITO":
                    conta["reservado"] = conta.get("reservado", 0) + operacao["valor"]
                estado["participacoes"][chave] = {"txId": tx_id, "coordenador": coordenador, "operacao": operacao, "estado": "PREPARADO"}
                estado["registro"].registrar("2PC_VOTO_SIM", estado["relogio"].evento_local(), {"txId": tx_id, "operacao": operacao})
                resposta = {"voto": "SIM", "vetorEnvio": estado["relogio"].ao_enviar()}

        if resposta["voto"] == "SIM":
            falhar("participante-apos-votar")
        return resposta

    def decidir(self, corpo):
        estado = self.estado
        tx_id = corpo["txId"]
        decisao = corpo["decisao"]

        with estado["trava"]:
            if corpo.get("vetorEnvio"):
                estado["relogio"].ao_receber(corpo["vetorEnvio"])

            minhas = [p for p in estado["participacoes"].values() if p["txId"] == tx_id]
            if not minhas:
                if decisao == "ABORT":
                    return {"ok": True, "vetorEnvio": estado["relogio"].ao_enviar()}
                return {"erro": "Transação desconhecida por este participante."}

            falhar("participante-antes-de-aplicar")

            for p in minhas:
                if p["estado"] != "PREPARADO":
                    continue
                conta = estado["contas"][p["operacao"]["idConta"]]
                tipo = p["operacao"]["tipo"]
                valor = p["operacao"]["valor"]
                if decisao == "COMMIT":
                    if tipo == "DEBITO":
                        conta["saldo"] -= valor
                        conta["reservado"] -= valor
                    else:
                        conta["saldo"] += valor
                    p["estado"] = "COMMITADO"
                else:
                    if tipo == "DEBITO":
                        conta["reservado"] -= valor
                    p["estado"] = "ABORTADO"
                estado["registro"].registrar(f"2PC_{decisao}_APLICADO", estado["relogio"].evento_local(), {"txId": tx_id, "idConta": p["operacao"]["idConta"], "tipo": tipo, "valor": valor})
            return {"ok": True, "vetorEnvio": estado["relogio"].ao_enviar()}

    def resolver_em_duvida(self):
        if not self._resolvendo.acquire(blocking=False):
            return
        try:
            estado = self.estado
            with estado["trava"]:
                em_duvida = [dict(p) for p in estado["participacoes"].values() if p["estado"] == "PREPARADO"]
            for p in em_duvida:
                coord = next((a for a in config.AGENCIAS if a["id"] == p["coordenador"]), None)
                if coord is None:
                    continue
                try:
                    if coord["id"] == estado["id_agencia"]:
                        decisao = estado["coordenador"].status_de(p["txId"])["decisao"]
                    else:
                        resposta = requests.get(f"{coord['url']}/2pc/status/{p['txId']}", headers=cabecalhos_internos(), timeout=TIMEOUT_S)
                        resposta.raise_for_status()
                        decisao = resposta.json().get("decisao")
                except (requests.RequestException, ValueError):
                    if p["txId"] not in self._avisou_bloqueio:
                        self._avisou_bloqueio.add(p["txId"])
                        with estado["trava"]:
                            estado["registro"].registrar("2PC_BLOQUEADA_AGUARDANDO_COORDENADOR", estado["relogio"].evento_local(), {"txId": p["txId"], "coordenador": p["coordenador"]})
                    continue
                if decisao in ("COMMIT", "ABORT"):
                    with estado["trava"]:
                        estado["registro"].registrar("2PC_RESOLVIDA_POR_CONSULTA", estado["relogio"].evento_local(), {"txId": p["txId"], "decisao": decisao})
                    self.decidir({"txId": p["txId"], "decisao": decisao})
                    self._avisou_bloqueio.discard(p["txId"])
        finally:
            self._resolvendo.release()

    def iniciar_resolucao(self):
        def executar():
            time.sleep(ATRASO_INICIAL_S)
            while True:
                try:
                    self.resolver_em_duvida()
                except Exception as erro:
                    print(f"[2pc] erro ao resolver dúvidas: {erro}")
                time.sleep(INTERVALO_RESOLUCAO_S)

        threading.Thread(target=executar, daemon=True).start()
