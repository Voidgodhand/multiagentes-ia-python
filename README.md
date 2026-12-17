y# Atendimento Multiagentes IA (Python · A2A · OpenAI)

Sistema de atendimento da empresa fictícia **TechNova Soluções em TI**, composto por **3 agentes de IA**
independentes — cada um é uma API Python (FastAPI + Swagger) em seu próprio contêiner Docker, todos
usando a mesma API da OpenAI (modelo `gpt-6-luna`):

| Agente | Papel | Porta | Swagger |
|--------|-------|-------|---------|
| **Orquestrador** | Ponto de entrada único. Recebe nome + pergunta, responde suporte/dúvidas gerais e delega aos especialistas via **A2A** | 8000 | http://localhost:8000/docs |
| **Especialista em Segurança da Informação** | Proteção de dados, senhas, LGPD, 2FA, phishing, incidentes | 8001 | http://localhost:8001/docs |
| **Especialista Comercial** | Produtos, planos, preços, contratação e demonstrações | 8002 | http://localhost:8002/docs |

Especificação, plano, contratos e tarefas: [`specs/001-atendimento-multiagentes-a2a/`](specs/001-atendimento-multiagentes-a2a/).

## Arquitetura

```mermaid
flowchart LR
    U([Usuário / Swagger]) -- "REST POST /api/v1/atendimentos" --> O
    subgraph compose["docker compose · rede agentes-net"]
        O["Orquestrador :8000"]
        S["Especialista Segurança :8001"]
        C["Especialista Comercial :8002"]
    end
    O -- "A2A v1.0 JSON-RPC · SendMessage" --> S
    O -- "A2A v1.0 JSON-RPC · SendMessage" --> C
    O -. "GET /.well-known/agent-card.json" .-> S
    O -. "GET /.well-known/agent-card.json" .-> C
    O & S & C -- HTTPS --> AI[(OpenAI gpt-6-luna)]
```

1. O orquestrador **descobre** os especialistas lendo seus **Agent Cards** (`/.well-known/agent-card.json`).
2. Para cada pergunta, um **roteador LLM** (saída estruturada) classifica em `suporte_geral`,
   `seguranca`, `comercial` ou `fora_de_escopo`, usando as *skills* descritas nos cards.
3. Suporte/geral → o orquestrador responde. Segurança/comercial → `SendMessage` via **A2A v1.0**
   (`a2a-sdk` 1.4.1). Perguntas de dois domínios → chamadas em paralelo + consolidação.
4. Falha/timeout de especialista **nunca derruba** o orquestrador: a resposta vem com `status`
   `erro` ou `parcial` e `avisos`.

### Bases de conhecimento

Cada agente carrega na inicialização seu arquivo `knowledge/base_conhecimento.md` junto ao prompt
versionado. O orquestrador reúne orientações de suporte técnico geral e informações fictícias da
TechNova; o especialista de segurança combina recomendações gerais com políticas fictícias; o
especialista comercial usa o catálogo e preços de referência fictícios. Para perguntas relacionadas,
os agentes tentam ajudar mesmo quando falta um detalhe específico, sem inventar política, preço ou
capacidade da empresa. Perguntas fora do domínio continuam sendo encaminhadas ou sinalizadas como
fora de escopo.

### Resposta estruturada

```json
{
  "id_atendimento": "3c91fefc-...",
  "nome_usuario": "Carlos",
  "pergunta": "Como vocês protegem as senhas dos usuários?",
  "categorias": ["seguranca"],
  "agentes_responsaveis": [
    {"id": "especialista-seguranca", "nome": "Especialista em Segurança da Informação", "tipo": "especialista_seguranca"}
  ],
  "resposta": "Carlos, as senhas são armazenadas como hashes fortes com salt (Argon2id)...",
  "proximos_passos": ["Ative a autenticação em dois fatores."],
  "status": "sucesso",
  "avisos": [],
  "correlation_id": "773011e2-...",
  "criado_em": "2026-12-11T20:33:03Z",
  "duracao_ms": 4493
}
```

## Como executar

Pré-requisitos: Docker Desktop (Compose v2). Para desenvolvimento local: Python 3.12+ e [uv](https://docs.astral.sh/uv/).

```powershell
# 1. Configuração (a mesma chave/modelo é usada pelos 3 agentes)
Copy-Item .env.example .env     # preencha OPENAI_APIKEY (ou OPENAI_API_KEY)

# 2. Subir os 3 agentes
docker compose up --build -d
docker compose ps               # 3 serviços "healthy"

# 3. Testar
#    Swagger: http://localhost:8000/docs  →  POST /api/v1/atendimentos  →  Try it out
```

**Sem custo de API** (respostas simuladas): `$env:LLM_MODE="fake"; docker compose up -d`.

**Portas ocupadas?** As portas do host são configuráveis:
`$env:ORQUESTRADOR_HOST_PORT=18000; $env:SEGURANCA_HOST_PORT=18001; $env:COMERCIAL_HOST_PORT=18002; docker compose up -d`.

### Chat web (spec 002)

O projeto React oferece uma interface de conversa em português e identifica os agentes responsáveis pelas respostas. O comando único `docker compose up --build -d` inicia os três agentes e o chat. Acesse **http://localhost:3000**. Para respostas de demonstração sem chamadas pagas, use `$env:LLM_MODE="fake"; docker compose up --build -d` no PowerShell.

O chat alcança o orquestrador pela mesma origem usando o proxy interno do frontend. Configure `ORQUESTRADOR_URL` (destino acessível pelo container) e `FRONTEND_HOST_PORT` (porta publicada, padrão 3000) sem rebuild. Em desenvolvimento, use `cd frontend; npm ci; npm run dev`; a variável `VITE_ORQUESTRADOR_PROXY` define o alvo (padrão `http://localhost:18000`). O proxy permite apenas atendimento e saúde.

Quality gates do frontend: em `frontend`, execute `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test` e `npm run build`. O E2E usa `npm run test:e2e` com o Compose em modo fake.

### Variáveis de ambiente

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `OPENAI_APIKEY` / `OPENAI_API_KEY` | — | Chave da OpenAI (obrigatória com `LLM_MODE=openai`) |
| `OPENAI_MODEL` | `gpt-6-luna` | Modelo usado pelos 3 agentes |
| `OPENAI_TIMEOUT_SECONDS` / `OPENAI_MAX_RETRIES` | `30` / `2` | Timeout e retries com backoff |
| `LLM_MODE` | `openai` | `fake` = LLM simulado |
| `SPECIALIST_URLS` | `especialista-seguranca=http://...:8001,especialista-comercial=http://...:8002` | Especialistas (`id=url`) cujos Agent Cards o orquestrador lê |
| `SPECIALIST_TIMEOUT_SECONDS` | `20` | Timeout da chamada A2A |
| `AGENT_CARD_TTL_SECONDS` | `300` | Recarga dos Agent Cards |
| `AGENT_PUBLIC_URL` | por serviço | URL anunciada no Agent Card |
| `LOG_LEVEL` | `INFO` | Logs JSON com `correlation_id` |

> ⚠️ Em execução **local fora do Docker**, uma variável de ambiente `OPENAI_API_KEY` definida no
> sistema tem precedência sobre o `.env`. Nos contêineres vale apenas o `.env`.

### Execução local sem Docker

```powershell
uv sync --all-packages
$env:LLM_MODE="fake"   # opcional
uv run uvicorn --factory especialista_seguranca.main:criar_app --port 8001
uv run uvicorn --factory especialista_comercial.main:criar_app --port 8002
$env:SPECIALIST_URLS="especialista-seguranca=http://localhost:8001,especialista-comercial=http://localhost:8002"
uv run uvicorn --factory orquestrador.main:criar_app --port 8000
```

## Endpoints

| Serviço | Endpoint | Descrição |
|---------|----------|-----------|
| Orquestrador | `POST /api/v1/atendimentos` | Atendimento (nome + pergunta → resposta estruturada) |
| Todos | `GET /health` | Saúde (orquestrador inclui `dependencias`) |
| Todos | `GET /.well-known/agent-card.json` | Agent Card A2A v1.0 |
| Todos | `POST /a2a` | JSON-RPC 2.0 A2A (`SendMessage`, cabeçalho `A2A-Version: 1.0`) |
| Especialistas | `POST /api/v1/perguntas` | Teste direto do especialista (não usado pelo orquestrador) |
| Todos | `/docs`, `/openapi.json` | Swagger UI / OpenAPI 3.1 |

## Testes e qualidade

```powershell
./scripts/check.ps1                 # ruff + mypy (strict) + pytest  (ou: make check)
uv run pytest                       # unit + contrato + integração (sem OpenAI real)

# Ponta a ponta (ambiente no ar, LLM simulado)
$env:LLM_MODE="fake"; docker compose up -d --build
uv run pytest tests_e2e -m e2e

# Avaliações com OpenAI real (roteamento SC-003 e latência SC-001/002)
uv run pytest tests_e2e/eval -m live -s
```

- Os testes automatizados usam `FakeLLMClient` e especialistas simulados com `respx`; nenhum chama a OpenAI.
- Testes de contrato comparam o OpenAPI gerado e os Agent Cards com os arquivos em `specs/.../contracts/`.

## Estrutura

```text
agents/
├── common/                    # pacote compartilhado: config, logging JSON, erros, LLMClient, A2A utils,
│                              # base reutilizável dos especialistas (serviço, executor, rotas A2A)
├── orquestrador/              # API + roteador LLM + registro de Agent Cards + cliente A2A
│   ├── prompts/               # suporte, roteador e consolidação
│   └── knowledge/             # base de suporte técnico
├── especialista_seguranca/    # servidor A2A + Agent Card + prompt e base de segurança
└── especialista_comercial/    # servidor A2A + Agent Card + prompt e base comercial
    (cada agente: pyproject.toml, Dockerfile, prompts/*.md versionados, src/, tests/)
tests_e2e/                     # ponta a ponta + avaliação live
docker-compose.yml · .env.example · Makefile · scripts/check.ps1
```

## Solução de problemas

| Sintoma | Causa provável / ação |
|---------|-----------------------|
| `port is already allocated` | Use `*_HOST_PORT` (ver acima) |
| Resposta com `status: "erro"` e aviso de especialista indisponível | `docker compose ps`; o orquestrador redescobre o especialista automaticamente quando ele volta |
| `/health` do orquestrador `degradado` | Algum Agent Card não pôde ser lido — veja `docker compose logs orquestrador` |
| Erro de chave na inicialização | Preencha `OPENAI_APIKEY` no `.env` ou use `LLM_MODE=fake` |
| Rastrear um atendimento | `docker compose logs \| Select-String <correlation_id>` |

## Publicacao no Render (plano gratuito)

O Blueprint `render.yaml` cria um unico Web Service gratuito a partir de `Dockerfile.render`. A imagem mantem os tres agentes em processos separados e o chat atras do Nginx; somente o frontend e as rotas permitidas do orquestrador ficam publicos. O deployment usa `LLM_MODE=fake`, sem chamadas pagas a OpenAI, e nao cria banco porque o projeto nao usa armazenamento persistente.

Conecte o repositorio ao Render como Blueprint e escolha o plano Free. O GitHub Actions executa testes e build; para habilitar o deploy, adicione o Deploy Hook do servico como secret `RENDER_DEPLOY_HOOK` nas configuracoes do repositorio. O endpoint de saude e `/healthz`. Servicos gratuitos entram em repouso apos 15 minutos sem trafego e podem levar cerca de um minuto para acordar.
