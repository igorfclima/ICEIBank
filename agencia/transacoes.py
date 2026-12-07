import os
import sys
from datetime import datetime

import requests

os.environ.setdefault("AGENCIAS_HOSTS", "127.0.0.1,127.0.0.1,127.0.0.1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import config

token = config.TOKEN_INTERNO
if not token:
    arquivo_env = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
    if os.path.exists(arquivo_env):
        for linha in open(arquivo_env, encoding="utf-8"):
            if linha.startswith("TOKEN_INTERNO="):
                token = linha.split("=", 1)[1].strip().strip("\"'")

limite = int(sys.argv[1]) if len(sys.argv) > 1 else 0
print(datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
for agencia in config.AGENCIAS:
    print(f"\n=== Agência {agencia['id']} ({agencia['url']}) ===")
    try:
        resposta = requests.get(f"{agencia['url']}/2pc/transacoes", headers={"x-token-interno": token}, timeout=2)
    except requests.RequestException:
        print("  fora do ar")
        continue
    if not resposta.ok:
        print(f"  resposta {resposta.status_code} (token interno correto?)")
        continue
    dados = resposta.json()
    for c in dados["coordenacoes"][-limite:]:
        print(f"  [coordenador] {c['txId'][:8]}  estado={c['estado']}  decisao={c['decisao']}")
    for p in dados["participacoes"][-limite:]:
        op = p["operacao"]
        print(f"  [participante] {p['txId'][:8]}  {op['tipo']} conta {op['idConta']} valor {op['valor']}  estado={p['estado']}")
    if not dados["coordenacoes"] and not dados["participacoes"]:
        print("  (nenhuma transação)")
