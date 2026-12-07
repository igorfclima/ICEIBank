import json
import os
import threading
from datetime import datetime, timezone

TOPICO = os.environ.get("SNS_TOPIC_ARN", "")


class EventosNuvem:
    def __init__(self, estado):
        self.estado = estado
        self._cliente = None
        if TOPICO:
            import boto3
            from botocore.config import Config

            self._cliente = boto3.client(
                "sns",
                region_name=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1",
                endpoint_url=os.environ.get("AWS_ENDPOINT_URL") or None,
                config=Config(connect_timeout=2, read_timeout=2, retries={"max_attempts": 0}),
            )

    def publicar_decisao(self, coord):
        if not self._cliente:
            return
        debito = next(p["operacao"] for p in coord["participantes"] if p["operacao"]["tipo"] == "DEBITO")
        credito = next(p["operacao"] for p in coord["participantes"] if p["operacao"]["tipo"] == "CREDITO")
        evento = {
            "txId": coord["txId"],
            "resultado": coord["decisao"],
            "idOrigem": debito["idConta"],
            "idDestino": credito["idConta"],
            "valor": debito["valor"],
            "coordenador": self.estado["id_agencia"],
            "decididaEm": datetime.now(timezone.utc).isoformat(),
        }
        threading.Thread(target=self._enviar, args=(coord["txId"], evento), daemon=True).start()

    def _enviar(self, tx_id, evento):
        estado = self.estado
        try:
            self._cliente.publish(TopicArn=TOPICO, Message=json.dumps(evento))
            tipo, detalhes = "NUVEM_EVENTO_PUBLICADO", {"txId": tx_id}
        except Exception as erro:
            tipo, detalhes = "NUVEM_PUBLICACAO_FALHOU", {"txId": tx_id, "erro": type(erro).__name__}
        with estado["trava"]:
            estado["registro"].registrar(tipo, estado["relogio"].evento_local(), detalhes)
