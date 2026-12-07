import json
import os
from decimal import Decimal

import boto3

TABELA = os.environ.get("TABELA", "comprovantes")
ENDPOINT = os.environ.get("AWS_ENDPOINT_URL")

tabela = boto3.resource("dynamodb", endpoint_url=ENDPOINT).Table(TABELA)


def _numero(valor):
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() else float(valor)
    raise TypeError


def _resposta(codigo, corpo):
    return {"statusCode": codigo, "headers": {"Content-Type": "application/json; charset=utf-8"}, "body": json.dumps(corpo, default=_numero, ensure_ascii=False)}


def handler(event, context=None):
    tx_id = (event.get("pathParameters") or {}).get("txId")
    if not tx_id:
        return _resposta(400, {"erro": "Informe o txId."})
    item = tabela.get_item(Key={"txId": tx_id}).get("Item")
    if not item:
        return _resposta(404, {"erro": "Comprovante não encontrado."})
    return _resposta(200, item)
