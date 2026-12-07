import json
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

BUCKET = os.environ.get("BUCKET", "iceibank-comprovantes")
TABELA = os.environ.get("TABELA", "comprovantes")
ENDPOINT = os.environ.get("AWS_ENDPOINT_URL")

s3 = boto3.client("s3", endpoint_url=ENDPOINT, config=Config(s3={"addressing_style": "path"}))
tabela = boto3.resource("dynamodb", endpoint_url=ENDPOINT).Table(TABELA)


def ler_evento(corpo):
    externo = json.loads(corpo)
    return json.loads(externo["Message"]) if "Message" in externo else externo


def handler(event, context=None):
    falhas = []
    for registro in event["Records"]:
        try:
            ev = ler_evento(registro["body"])
            comprovante = {
                **ev,
                "emitidoEm": datetime.now(timezone.utc).isoformat(),
                "mensagem": "Transferencia concluida." if ev["resultado"] == "COMMIT" else "Transferencia nao realizada.",
            }
            s3.put_object(
                Bucket=BUCKET,
                Key=f"comprovantes/{ev['txId']}.json",
                Body=json.dumps(comprovante),
                ContentType="application/json",
            )
            try:
                tabela.put_item(
                    Item={
                        "txId": ev["txId"],
                        "resultado": ev["resultado"],
                        "valor": Decimal(str(ev["valor"])),
                        "idOrigem": ev["idOrigem"],
                        "idDestino": ev["idDestino"],
                        "emitidoEm": comprovante["emitidoEm"],
                    },
                    ConditionExpression="attribute_not_exists(txId)",
                )
            except ClientError as erro:
                if erro.response["Error"]["Code"] != "ConditionalCheckFailedException":
                    raise
        except Exception as erro:
            print("falha ao processar", registro.get("messageId"), repr(erro))
            falhas.append({"itemIdentifier": registro["messageId"]})
    return {"batchItemFailures": falhas}
