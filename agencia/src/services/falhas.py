import os
import sys
from datetime import datetime, timezone

import config


def falhar(ponto):
    if os.environ.get("FALHA_2PC") != ponto:
        return
    id_agencia = os.environ.get("AGENCIA_ID", "0")
    os.makedirs(config.DATA_DIR, exist_ok=True)
    marcador = os.path.join(config.DATA_DIR, f"falha-{id_agencia}-{ponto}.consumida")
    if os.path.exists(marcador):
        return
    with open(marcador, "w", encoding="utf-8") as f:
        f.write(datetime.now(timezone.utc).isoformat())
    print(f"[FALHA INJETADA] {ponto}: derrubando a agência {id_agencia} agora", file=sys.stderr, flush=True)
    os._exit(1)
