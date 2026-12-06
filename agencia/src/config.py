import os

OFFSET = int(os.environ.get("OFFSET", "63"))

NUMERO_AGENCIAS = 3
PORTA_BASE = int(os.environ.get("PORTA_BASE", str(4000 + OFFSET)))

HOSTS = os.environ.get("AGENCIAS_HOSTS", "localhost,localhost,localhost").split(",")

DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(os.path.dirname(__file__), "..", "data")

TOKEN_INTERNO = os.environ.get("TOKEN_INTERNO", "")

AGENCIAS = [
    {"id": i, "url": os.environ.get(f"AGENCIA_URL_{i}") or f"http://{HOSTS[i]}:{PORTA_BASE + i}"}
    for i in range(NUMERO_AGENCIAS)
]

JWT_SECRET = os.environ.get("JWT_SECRET", "iceibank-segredo-de-assinatura-jwt-2026")
JWT_EXPIRACAO_SEGUNDOS = int(os.environ.get("JWT_EXP", "3600"))

SEGREDO_MENSAGENS = os.environ.get("SEGREDO_MENSAGENS", "iceibank-segredo-de-assinatura-das-mensagens-2026")

USUARIOS = {
    os.environ.get("USUARIO", "admin"): {"senha": os.environ.get("SENHA", "admin"), "papel": "operador"},
    "ana": {"senha": "ana123", "papel": "cliente"},
    "beto": {"senha": "beto123", "papel": "cliente"},
    "caio": {"senha": "caio123", "papel": "cliente"},
}


def agencia_responsavel(id_conta):
    return id_conta % NUMERO_AGENCIAS
