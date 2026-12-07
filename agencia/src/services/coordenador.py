import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import requests

import config
from services.autenticacao_interna import cabecalhos_internos
from services.falhas import falhar

TIMEOUT_S = 2
INTERVALO_REENTREGA_S = 3


class Coordenador:
    def __init__(self, estado):
        self.estado = estado
        self._reentregando = threading.Lock()
        self._anunciadas = set()

    def _url(self, id_agencia):
        return config.AGENCIAS[id_agencia]["url"]

    def _pedir_voto(self, tx_id, p, solicitante):
        estado = self.estado
        with estado["trava"]:
            vetor = estado["relogio"].ao_enviar()
            estado["registro"].registrar("2PC_PREPARAR_ENVIADO", vetor, {"txId": tx_id, "para": p["agencia"], "operacao": p["operacao"]})
        corpo = {"txId": tx_id, "operacao": p["operacao"], "coordenador": estado["id_agencia"], "vetorEnvio": vetor, "solicitante": solicitante}
        try:
            resposta = requests.post(f"{self._url(p['agencia'])}/2pc/preparar", json=corpo, headers=cabecalhos_internos(), timeout=TIMEOUT_S)
            resposta.raise_for_status()
            dados = resposta.json()
            with estado["trava"]:
                estado["relogio"].ao_receber(dados["vetorEnvio"])
                p["voto"] = dados["voto"]
                p["motivo"] = dados.get("motivo")
        except (requests.RequestException, ValueError, KeyError):
            with estado["trava"]:
                p["voto"] = "NAO"
                p["motivo"] = "Agência não respondeu a tempo."
                estado["registro"].registrar("2PC_VOTO_TIMEOUT", estado["relogio"].evento_local(), {"txId": tx_id, "agencia": p["agencia"]})

    def _entregar_decisao(self, tx_id, coord, p):
        estado = self.estado
        if p["confirmou"]:
            return
        with estado["trava"]:
            vetor = estado["relogio"].ao_enviar()
            chave = (tx_id, p["agencia"], p["operacao"]["tipo"])
            if chave not in self._anunciadas:
                self._anunciadas.add(chave)
                estado["registro"].registrar("2PC_DECISAO_ENVIADA", vetor, {"txId": tx_id, "para": p["agencia"], "decisao": coord["decisao"]})
        try:
            resposta = requests.post(f"{self._url(p['agencia'])}/2pc/decidir", json={"txId": tx_id, "decisao": coord["decisao"], "vetorEnvio": vetor}, headers=cabecalhos_internos(), timeout=TIMEOUT_S)
            resposta.raise_for_status()
            dados = resposta.json()
        except (requests.RequestException, ValueError):
            return
        with estado["trava"]:
            if dados.get("vetorEnvio"):
                estado["relogio"].ao_receber(dados["vetorEnvio"])
            p["confirmou"] = True

    def _concluir_se_confirmado(self, coord):
        estado = self.estado
        with estado["trava"]:
            if coord["estado"] == "DECIDIDA" and all(p["confirmou"] for p in coord["participantes"]):
                coord["estado"] = "CONCLUIDA"
                estado["registro"].registrar("2PC_CONCLUIDA", estado["relogio"].evento_local(), {"txId": coord["txId"], "decisao": coord["decisao"]})

    def _resumo(self, coord):
        return {
            "txId": coord["txId"],
            "resultado": coord["decisao"],
            "motivos": [p["motivo"] for p in coord["participantes"] if p["voto"] != "SIM"],
            "pendentesDeConfirmacao": [p["agencia"] for p in coord["participantes"] if not p["confirmou"]],
        }

    def coordenar(self, id_origem, id_destino, valor, solicitante=None):
        estado = self.estado
        tx_id = str(uuid.uuid4())
        coord = {
            "txId": tx_id,
            "estado": "PREPARANDO",
            "decisao": None,
            "participantes": [
                {"agencia": config.agencia_responsavel(id_origem), "operacao": {"tipo": "DEBITO", "idConta": id_origem, "valor": valor}, "voto": None, "motivo": None, "confirmou": False},
                {"agencia": config.agencia_responsavel(id_destino), "operacao": {"tipo": "CREDITO", "idConta": id_destino, "valor": valor}, "voto": None, "motivo": None, "confirmou": False},
            ],
        }
        with estado["trava"]:
            estado["coordenacoes"][tx_id] = coord
            estado["registro"].registrar("2PC_INICIO", estado["relogio"].evento_local(), {"txId": tx_id, "idOrigem": id_origem, "idDestino": id_destino, "valor": valor})

        with ThreadPoolExecutor(max_workers=len(coord["participantes"])) as pool:
            list(pool.map(lambda p: self._pedir_voto(tx_id, p, solicitante), coord["participantes"]))
        falhar("coordenador-antes-de-decidir")

        with estado["trava"]:
            coord["decisao"] = "COMMIT" if all(p["voto"] == "SIM" for p in coord["participantes"]) else "ABORT"
            coord["estado"] = "DECIDIDA"
            estado["registro"].registrar(f"2PC_DECISAO_{coord['decisao']}", estado["relogio"].evento_local(), {"txId": tx_id})
        falhar("coordenador-apos-decidir")
        estado["nuvem"].publicar_decisao(coord)

        with ThreadPoolExecutor(max_workers=len(coord["participantes"])) as pool:
            list(pool.map(lambda p: self._entregar_decisao(tx_id, coord, p), coord["participantes"]))
        self._concluir_se_confirmado(coord)
        return self._resumo(coord)

    def reentregar_pendentes(self):
        if not self._reentregando.acquire(blocking=False):
            return
        try:
            estado = self.estado
            with estado["trava"]:
                decididas = [c for c in estado["coordenacoes"].values() if c["estado"] == "DECIDIDA"]
            for coord in decididas:
                for p in [p for p in coord["participantes"] if not p["confirmou"]]:
                    self._entregar_decisao(coord["txId"], coord, p)
                self._concluir_se_confirmado(coord)
        finally:
            self._reentregando.release()

    def recuperar(self):
        estado = self.estado
        with estado["trava"]:
            for coord in estado["coordenacoes"].values():
                if coord["estado"] == "PREPARANDO":
                    coord["decisao"] = "ABORT"
                    coord["estado"] = "DECIDIDA"
                    estado["registro"].registrar("2PC_ABORTO_PRESUMIDO", estado["relogio"].evento_local(), {"txId": coord["txId"]})

    def status_de(self, tx_id):
        with self.estado["trava"]:
            coord = self.estado["coordenacoes"].get(tx_id)
            if coord is None:
                return {"decisao": "ABORT", "observacao": "transação desconhecida (aborto presumido)"}
            return {"decisao": coord["decisao"] or "EM_ANDAMENTO"}

    def iniciar_reentrega(self):
        def executar():
            while True:
                time.sleep(INTERVALO_REENTREGA_S)
                try:
                    self.reentregar_pendentes()
                except Exception as erro:
                    print(f"[2pc] erro na reentrega: {erro}")

        threading.Thread(target=executar, daemon=True).start()
