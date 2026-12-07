# 🏦 ICEIBank

> [!NOTE]
> Sistema bancário distribuído com três agências independentes, transferências atômicas entre agências via **Two-Phase Commit**, eleição de líder (**Bully**), relógio vetorial, app web, app mobile offline-first e comprovantes em nuvem local.

Projeto da disciplina de Sistemas Distribuídos, desenvolvido em quatro sprints. Cada agência é um serviço Python/Flask com estado próprio; juntas elas formam um cluster que sobrevive à queda de qualquer nó sem perder nem duplicar dinheiro.

---

## 🚧 Status do Projeto

![Python](https://img.shields.io/badge/Python-3.12-007ec6?style=for-the-badge&logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-REST-007ec6?style=for-the-badge&logo=flask&logoColor=white) ![Next.js](https://img.shields.io/badge/Next.js-16-007ec6?style=for-the-badge&logo=nextdotjs&logoColor=white) ![Flutter](https://img.shields.io/badge/Flutter-3.50-007ec6?style=for-the-badge&logo=flutter&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-Compose-007ec6?style=for-the-badge&logo=docker&logoColor=white) ![LocalStack](https://img.shields.io/badge/LocalStack-AWS-007ec6?style=for-the-badge&logo=amazonaws&logoColor=white)

Sprints 1 a 4 implementadas. Respostas e decisões de projeto de cada sprint em [RESPOSTAS.md](RESPOSTAS.md). Evidências em [evidencias/](evidencias).

---

## 📚 Índice
- [Sobre o Projeto](#-sobre-o-projeto)
- [Funcionalidades Principais](#-funcionalidades-principais)
- [Tecnologias Utilizadas](#-tecnologias-utilizadas)
- [Arquitetura](#-arquitetura)
- [Instalação e Execução](#-instalação-e-execução)
- [Estrutura de Pastas](#-estrutura-de-pastas)
- [Demonstração](#-demonstração)
- [Testes](#-testes)
- [Autores](#-autores)

---

## 📝 Sobre o Projeto

O ICEIBank simula um banco com três agências. Cada conta pertence a uma agência (`id % 3`) e cada agência guarda o próprio estado em disco. O desafio é manter o dinheiro consistente quando agências caem, a rede falha ou o cliente fica offline.

O projeto evolui por sprint:

| Sprint | Tema |
| :---: | :--- |
| 1 | Agências, contas, relógio de Lamport, JWT e frontend web |
| 2 | Relógio vetorial, mensageria entre agências (RabbitMQ) e linha do tempo causal |
| 3 | Eleição Bully, heartbeat, failover automático e app Flutter offline-first |
| 4 | Persistência atômica, containers, 2PC, testes de falha e nuvem local |

---

## ✨ Funcionalidades Principais

- 🔐 **Autenticação JWT** com papéis `operador` e `cliente`; o cliente só opera as próprias contas.
- 💸 **Transferência atômica entre agências** com 2PC: reserva de fundos, voto durável, decisão durável, reentrega e aborto presumido.
- 🧬 **Relógio vetorial** persistido, usado para ordenar eventos e detectar conflito na sincronização offline (HTTP 409).
- 👑 **Eleição Bully e heartbeat**: o líder atua como coordenador do 2PC e muda sozinho se cair.
- 💾 **Persistência atômica** (arquivo temporário, `fsync`, `os.replace`) com recuperação após queda.
- 🛡️ **Rotas internas protegidas** por token compartilhado; `/saude` e `/bully/lider` públicas.
- 📱 **App Flutter offline-first** com fila local e sincronização com resolução de conflito.
- 🔍 **Observabilidade**: log de eventos por agência, `transacoes.py` com o estado de cada transação 2PC.
- ☁️ **Comprovantes em nuvem local**: SNS → SQS → Lambda → S3 + DynamoDB, consultáveis por API Gateway. A nuvem fica fora do caminho crítico.
- 🩺 **Endpoint de saúde** usado pelo healthcheck dos containers.

---

## 🛠 Tecnologias Utilizadas

### 🖥️ Back-end (`agencia/`)
* **Linguagem:** Python 3.12 (imagem Docker) / 3.14 (desenvolvimento local)
* **Framework:** Flask, Flask-CORS
* **Autenticação:** PyJWT
* **Mensageria:** RabbitMQ/CloudAMQP via `pika` (auditoria)
* **Nuvem:** `boto3` (publicação no SNS, importado só quando `SNS_TOPIC_ARN` existe)

### 💻 Front-end (`frontend/`)
* **Framework:** Next.js 16, React 19, TypeScript
* **Estilização:** Tailwind CSS 4

### 📱 Mobile (`app_mobile/`)
* **Framework:** Flutter 3.50 (Dart 3.14), banco local com Drift

### ⚙️ Infraestrutura
* **Containerização:** Docker e Docker Compose (volumes por agência, `restart: on-failure`, healthcheck)
* **Nuvem local:** LocalStack (SNS, SQS, Lambda Python 3.12, S3, DynamoDB, API Gateway)

---

## 🏗 Arquitetura

```mermaid
flowchart LR
    W[Frontend Next.js] --> A0
    M[App Flutter] --> A1
    subgraph Cluster
        A0[Agência 0<br/>:4063]
        A1[Agência 1<br/>:4064]
        A2[Agência 2<br/>:4065<br/>líder]
    end
    A0 <-- 2PC / Bully --> A2
    A1 <-- 2PC / Bully --> A2
    A0 <-- 2PC / Bully --> A1
    A2 -. decisão .-> SNS[SNS]
    SNS --> SQS[SQS] --> L1[Lambda gerar-comprovante]
    L1 --> S3[(S3)]
    L1 --> DDB[(DynamoDB)]
    API[API Gateway] --> L2[Lambda consultar-comprovante] --> DDB
```

**Fluxo de uma transferência.** Qualquer agência recebe o pedido. Se não for a líder, repassa à líder, que age como coordenadora: pede o voto de cada participante (a origem reserva o valor), grava a decisão em disco e entrega `COMMIT` ou `ABORT`. Participantes em dúvida consultam a coordenadora; coordenadora que volta de uma queda sem decisão gravada aborta (aborto presumido).

**Decisões importantes**
- A decisão do 2PC é gravada antes de ser entregue; o saldo só muda no `COMMIT`.
- O lock de estado nunca é mantido durante chamadas HTTP, para evitar deadlock em chamadas para a própria agência.
- Falhas são injetáveis por variável de ambiente (`FALHA_2PC`) para reproduzir os cenários de teste.
- A publicação na nuvem é feita em segundo plano, com timeout curto e sem retentativas; se falhar, só gera log.

**Limitação conhecida.** O 2PC bloqueia participantes que já votaram `SIM` enquanto a coordenadora está fora; é o comportamento clássico do protocolo e foi provocado de propósito nos testes.

---

## 🔧 Instalação e Execução

### Pré-requisitos

* **Python** 3.12 ou superior
* **Node.js** LTS (v20 ou superior) para o frontend
* **Flutter** 3.50 para o app mobile (opcional)
* **Docker Desktop** com virtualização ativa na BIOS (para Compose e LocalStack)
* **Conta no LocalStack** com token de autenticação (apenas para a nuvem local)

### 🔑 Variáveis de Ambiente

Copie `.env.example` para `.env` na raiz. O `.env` está no `.gitignore`.

| Variável | Descrição |
| :--- | :--- |
| `RABBITMQ_URL` | URL AMQP do broker usado na auditoria. |
| `TOKEN_INTERNO` | Segredo compartilhado das rotas internas entre agências. |
| `LOCALSTACK_AUTH_TOKEN` | Token da conta LocalStack (perfil `nuvem`). |
| `SNS_TOPIC_ARN` | Tópico SNS dos comprovantes. Sem ele, a publicação na nuvem fica desligada. |

Variáveis opcionais das agências: `PORTA_BASE` (padrão 4063), `AGENCIAS_HOSTS`, `DATA_DIR`, `FALHA_2PC`, `HOST`.

### 📦 Instalação de Dependências

```powershell
git clone <URL_DO_REPOSITORIO>
cd ICEIBank
pip install -r agencia/requirements.txt
cd frontend
npm install
```

### ⚡ Como Executar

#### Opção 1: processos locais (script de demonstração)

Sobe as três agências em janelas separadas, nas portas 4063, 4064 e 4065.

```powershell
.\scripts\demo-sprint3.ps1 subir
```

Outras ações do script:

```powershell
.\scripts\demo-sprint3.ps1 lideres
```

```powershell
.\scripts\demo-sprint3.ps1 transferir 0 1 100
```

```powershell
.\scripts\demo-sprint3.ps1 transacoes
```

```powershell
.\scripts\demo-sprint3.ps1 subir-com-falha 1 participante-apos-votar
```

```powershell
.\scripts\demo-sprint3.ps1 parar 2
```

Pontos de falha aceitos: `participante-apos-votar`, `participante-antes-de-aplicar`, `coordenador-antes-de-decidir`, `coordenador-apos-decidir`. Sem `RABBITMQ_URL` o script usa um broker falso: eleição, failover, sincronização e 2PC funcionam, só a auditoria é descartada.

#### Opção 2: Docker Compose

```powershell
docker compose up --build -d
```

```powershell
docker compose ps
```

Cada agência tem volume próprio (`dados-0`, `dados-1`, `dados-2`) e reinicia sozinha em caso de falha. Para parar:

```powershell
docker compose down
```

#### Nuvem local (LocalStack)

```powershell
docker compose --profile nuvem up -d localstack
```

O `localstack/init.sh` cria SNS, SQS, S3, DynamoDB, as duas Lambdas e a API, e imprime a URL de consulta no final:

```
http://localhost:4566/restapis/<API>/dev/_user_request_/comprovantes/<txId>
```

Os pacotes das Lambdas ficam em `serverless/build/` (ignorado pelo git):

```powershell
Compress-Archive -Path serverless/gerar-comprovante/index.py -DestinationPath serverless/build/gerar-comprovante.zip -Force
```

```powershell
Compress-Archive -Path serverless/consultar-comprovante/index.py -DestinationPath serverless/build/consultar-comprovante.zip -Force
```

#### Frontend web

```powershell
cd frontend
npm run dev
```

Disponível em **http://localhost:3000**. A porta base das agências pode ser trocada com `NEXT_PUBLIC_PORTA_BASE`.

#### App mobile

```powershell
cd app_mobile
flutter run
```

### Contas de teste

| Usuário | Senha | Papel |
| :--- | :--- | :--- |
| `admin` | `admin` | operador |
| `ana` | `ana123` | cliente |
| `beto` | `beto123` | cliente |
| `caio` | `caio123` | cliente |

Usuários apenas para desenvolvimento local.

### Observabilidade

Estado das transações 2PC em todas as agências (o número opcional limita às últimas N por agência):

```powershell
python agencia/transacoes.py 5
```

Consumidor da auditoria (grava `agencia/data/auditoria.jsonl`, exige `RABBITMQ_URL`):

```powershell
python agencia/auditoria.py
```

Linha do tempo unificada dos logs das agências (`--central` usa a auditoria):

```powershell
python agencia/mesclar_logs.py
```

---

## 📂 Estrutura de Pastas

```
.
├── .env.example                 # 🧩 Variáveis necessárias (sem valores sensíveis).
├── .gitattributes               # 📄 Força LF nos scripts .sh usados nos containers.
├── .gitignore                   # 🧹 Ignora .env, dados de execução e build das Lambdas.
├── docker-compose.yml           # 🐳 Três agências e LocalStack (perfil nuvem).
├── README.md                    # 📘 Este arquivo.
├── RESPOSTAS.md                 # 📝 Respostas e decisões de cada sprint.
│
├── /agencia                     # 🖥️ Serviço Python/Flask de cada agência
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── transacoes.py            # 🔍 Estado das transações 2PC por agência.
│   ├── auditoria.py             # 🕵️ Consulta da auditoria.
│   ├── mesclar_logs.py          # 🧵 Linha do tempo unificada dos logs.
│   ├── historico_lideranca.py   # 👑 Histórico de eleições.
│   └── /src
│       ├── app.py               # 🚀 Ponto de entrada e montagem do estado.
│       ├── config.py            # ⚙️ Configuração por ambiente.
│       ├── routes.py            # 🛣️ Rotas HTTP.
│       ├── /controllers         # 🎮 Camada HTTP (contas, transferências, bully, 2PC, saúde).
│       └── /services            # 🧠 Lógica: participante, coordenador, bully, persistência,
│                                #    relógio vetorial, autenticação, eventos de nuvem.
│
├── /frontend                    # 💻 Aplicação web Next.js
│   └── /src
│
├── /app_mobile                  # 📱 App Flutter offline-first
│   ├── /lib
│   └── /test
│
├── /serverless                  # ☁️ Funções Lambda (Python)
│   ├── /gerar-comprovante       # 🧾 SQS → S3 + DynamoDB (idempotente).
│   └── /consultar-comprovante   # 🔎 GET /comprovantes/{txId}.
│
├── /localstack                  # 🧪 init.sh: cria toda a infraestrutura de nuvem local.
├── /scripts                     # 📜 demo-sprint3.ps1: sobe, derruba e inspeciona o cluster.
├── /design-system               # 🎨 Documentação do design system.
└── /evidencias                  # 📸 Prints de cada sprint.
```

---

## 🎥 Demonstração

Prints e registros de cada sprint ficam em [evidencias/](evidencias). As respostas com os logs observados dos cenários de falha do 2PC estão na seção Sprint 4 do [RESPOSTAS.md](RESPOSTAS.md).

### 💻 Exemplo de saída: transferência entre agências

```powershell
.\scripts\demo-sprint3.ps1 transferir 0 1 100
```

Resposta com HTTP 200 (campos principais):

```json
{
  "mensagem": "Transferência concluída.",
  "status": "concluida",
  "idTransferencia": "…",
  "txId": "…",
  "resultado": "COMMIT"
}
```

Saldo insuficiente ou conta inexistente devolve HTTP 422 com `status: "abortada"` e o motivo em `erro`; sem líder disponível, HTTP 503.

---

## 🧪 Testes

### App mobile

```powershell
cd app_mobile
flutter analyze
```

```powershell
flutter test
```

### Frontend

```powershell
cd frontend
npx tsc --noEmit
```

```powershell
npm run lint
```

### Back-end

Os cenários de falha do 2PC (participante e coordenador caindo antes e depois de votar/decidir, bloqueio e aborto presumido) são reproduzidos com `subir-com-falha` do script de demonstração. O invariante verificado em cada cenário é que a soma dos saldos não muda e nenhuma reserva fica presa. Os registros observados estão em [RESPOSTAS.md](RESPOSTAS.md).

---

## 👥 Autores

| 👤 Nome |
| :--- |
| Igor |
