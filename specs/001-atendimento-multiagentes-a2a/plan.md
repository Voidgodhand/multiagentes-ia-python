# Implementation Plan: Atendimento Multiagentes com Orquestrador e Especialistas (A2A)

**Branch**: `001-atendimento-multiagentes-a2a` | **Date**: 2026-12-11 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-atendimento-multiagentes-a2a/spec.md`

## Summary

Sistema de atendimento para uma empresa de TI composto por **3 agentes de IA independentes** (serviços Python/FastAPI em contêineres Docker), todos usando a OpenAI (`gpt-6-luna`, configurável):

1. **Orquestrador** — ponto de entrada único (`POST /api/v1/atendimentos`): recebe nome + pergunta, classifica a pergunta via LLM com saída estruturada, responde suporte/dúvidas gerais e delega a especialistas, devolvendo uma `RespostaAtendimento` estruturada.
2. **Especialista em Segurança da Informação** e 3. **Especialista Comercial** — servidores **A2A v1.0** (JSON-RPC 2.0) que publicam **Agent Cards** em `/.well-known/agent-card.json`; o orquestrador os descobre por esses cards e envia `SendMessage`.

Abordagem técnica detalhada em [research.md](./research.md); entidades em [data-model.md](./data-model.md); contratos em [contracts/](./contracts/); validação em [quickstart.md](./quickstart.md).

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI + Uvicorn (REST/Swagger), `a2a-sdk[http-server]` (protocolo A2A v1.0, servidor e cliente), `openai` (SDK oficial, Responses API, `AsyncOpenAI`), Pydantic v2 + `pydantic-settings`, `httpx`

**Storage**: N/A — sem banco de dados; `InMemoryTaskStore` do A2A e cache em memória dos Agent Cards

**Testing**: pytest, pytest-asyncio, httpx (`ASGITransport`), respx (mock de especialistas), fake `LLMClient`; marcador `live` para testes com OpenAI real

**Target Platform**: Contêineres Linux (`python:3.12-slim`) orquestrados por Docker Compose; desenvolvimento em Windows/macOS/Linux

**Project Type**: Web services — 3 microsserviços de API (multiagentes) + pacote comum

**Performance Goals**: p95 ≤ 10 s para perguntas gerais e ≤ 20 s para perguntas delegadas (SC-001/SC-002); dominado pela latência do LLM. Carga esperada baixa (uso em curso/demonstração, < 10 req/s)

**Constraints**: timeout A2A 20 s; timeout OpenAI 30 s com 2 retries; corpo da requisição ≤ 16 KB; pergunta ≤ 2000 caracteres; nenhum segredo em código, logs ou respostas; orquestrador nunca falha por indisponibilidade de especialista

**Scale/Scope**: 3 serviços, 1 pacote comum, 3 bases de conhecimento Markdown versionadas carregadas na inicialização, ~5 endpoints REST por serviço, 2 Agent Cards de especialistas (+1 do orquestrador) com 3 skills cada

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Verificação | Pré-design | Pós-design |
|-----------|-------------|:----------:|:----------:|
| I. Orquestrador + Especialistas | Exatamente 3 agentes (1 orquestrador + 2 especialistas com domínios não sobrepostos: segurança × comercial); orquestrador é o único ponto de entrada externo; especialistas não se chamam (FR-016); cada agente com processo, porta, `pyproject.toml` e Dockerfile próprios | ✅ | ✅ |
| II. API REST + OpenAPI/Swagger | FastAPI nos 3; `/docs`, `/openapi.json`, `/health`; prefixo `/api/v1`; modelos Pydantic tipados; `ErrorResponse` único ([data-model](./data-model.md#errorresponse)) | ✅ | ✅ |
| III. Comunicação via A2A | A2A **v1.0**, JSON-RPC 2.0, `SendMessage`; Agent Card em `/.well-known/agent-card.json` nos 3 agentes; descoberta por URLs configuráveis (`SPECIALIST_URLS`); roteamento baseado nas skills dos cards; timeout + tratamento de falhas ([a2a-protocol.md](./contracts/a2a-protocol.md)) | ✅ | ✅ |
| IV. OpenAI (gpt-6-luna) | SDK oficial; `OPENAI_MODEL` (padrão `gpt-6-luna`); `OPENAI_API_KEY` só por env; timeout + retry/backoff nativo; prompts e bases Markdown versionados por agente; `LLMClient` encapsulado e mockável | ✅ | ✅ |
| V. Testes de contrato e integração | Unitários + contrato (OpenAPI, Agent Card, payload A2A) por agente; E2E via compose com `LLM_MODE=fake`; nenhum teste depende da OpenAI real por padrão | ✅ | ✅ |
| VI. Observabilidade | Logs JSON; `X-Correlation-ID` → `contextId`/`metadata.correlationId`; métricas de chamada OpenAI (modelo, latência, tokens, status) sem conteúdo sensível | ✅ | ✅ |
| VII. Segurança, configuração, simplicidade | Config por env + `.env.example`; validação e limite de payload; delimitação de conteúdo do usuário nos prompts; saída LLM tratada como texto; sem DB, fila, cache distribuído ou frameworks de agentes (YAGNI) | ✅ | ✅ |
| Restrições técnicas | Python 3.12, FastAPI nos 3, Pydantic, a2a-sdk, openai, pytest, ruff, deps fixadas (`uv.lock`), Docker Compose | ✅ | ✅ |

**Resultado**: nenhuma violação. *Complexity Tracking* não necessário.

**Ponto de atenção registrado**: o nome do modelo na descrição da feature ("chatgpt-6-luna") diverge da constituição (`gpt-6-luna`); resolvido por configuração (research R4), sem violar o Princípio IV.

## Arquitetura

### Visão de contêineres

```mermaid
flowchart LR
    U([Usuário / Cliente HTTP<br/>Swagger UI])

    subgraph compose["Docker Compose · rede interna 'agentes-net'"]
        direction LR
        O["<b>Orquestrador</b><br/>FastAPI · :8000<br/>REST /api/v1/atendimentos<br/>A2A client + Agent Card"]
        S["<b>Especialista Segurança</b><br/>FastAPI · :8001<br/>A2A server /a2a<br/>Agent Card"]
        C["<b>Especialista Comercial</b><br/>FastAPI · :8002<br/>A2A server /a2a<br/>Agent Card"]
    end

    AI[(OpenAI API<br/>gpt-6-luna)]

    U -- "HTTP/JSON (REST)" --> O
    O -- "A2A v1.0 · JSON-RPC<br/>SendMessage" --> S
    O -- "A2A v1.0 · JSON-RPC<br/>SendMessage" --> C
    O -. "GET agent-card.json" .-> S
    O -. "GET agent-card.json" .-> C
    O -- HTTPS --> AI
    S -- HTTPS --> AI
    C -- HTTPS --> AI
```

### Componentes internos de cada agente

```mermaid
flowchart TB
    subgraph orq["Orquestrador"]
        API1[api/routes.py<br/>POST /api/v1/atendimentos · /health]
        SVC[services/atendimento.py<br/>fluxo do atendimento]
        RT[services/roteador.py<br/>classificação LLM estruturada]
        REG[a2a/registry.py<br/>cache de Agent Cards + TTL]
        CLI[a2a/cliente.py<br/>SendMessage + timeout]
        SYN[services/consolidador.py<br/>síntese multi-domínio]
        CARD1[a2a/card.py<br/>Agent Card do orquestrador]
        API1 --> SVC --> RT
        SVC --> CLI --> REG
        SVC --> SYN
    end

    subgraph esp["Especialista (segurança | comercial)"]
        API2[api/routes.py<br/>/api/v1/perguntas · /health]
        A2AS[a2a/servidor.py<br/>DefaultRequestHandler + rota /a2a]
        EXE[a2a/executor.py<br/>AgentExecutor]
        DOM[services/especialista.py<br/>responder no domínio]
        CARD2[a2a/card.py<br/>Agent Card + skills]
        PR2[prompts/sistema.md]
        API2 --> DOM
        A2AS --> EXE --> DOM --> PR2
    end

    subgraph common["Pacote comum"]
        LLM[llm.py · LLMClient<br/>OpenAI + FakeLLM]
        CFG[config.py · Settings]
        LOG[logging.py · JSON + correlation]
        ERR[errors.py · ErrorResponse + handlers]
    end

    orq -.usa.-> common
    esp -.usa.-> common
```

### Fluxo do atendimento

O diagrama de sequência ponta a ponta e o de descoberta estão em [contracts/a2a-protocol.md](./contracts/a2a-protocol.md#5-fluxo-ponta-a-ponta). Resumo da lógica do orquestrador:

```mermaid
flowchart TD
    A[Recebe nome + pergunta] --> B{Entrada válida?}
    B -- não --> E422[422 VALIDATION_ERROR]
    B -- sim --> C[Gera correlation_id<br/>carrega cards em cache]
    C --> D[LLM classifica com skills dos cards]
    D --> F{Especialistas selecionados?}
    F -- nenhum --> G{fora_de_escopo?}
    G -- sim --> G1[Recusa educada]
    G -- não --> G2[LLM responde como suporte]
    F -- 1 --> H[A2A SendMessage ao especialista]
    F -- 2 --> I[A2A SendMessage em paralelo]
    H --> J{Sucesso?}
    J -- sim --> K[Usa resposta do especialista]
    J -- não --> L[status=erro + aviso]
    I --> M{Quantos responderam?}
    M -- 2 --> N[LLM sintetiza → sucesso]
    M -- 1 --> O1[LLM sintetiza → parcial + aviso]
    M -- 0 --> L
    G1 & G2 & K & L & N & O1 --> Z[200 RespostaAtendimento]
```

### Tecnologias, contratos e protocolos

| Camada | Escolha | Referência |
|--------|---------|------------|
| Linguagem | Python 3.12 | Constituição |
| API REST + Swagger | FastAPI / Uvicorn, OpenAPI 3.1 | [orchestrator-openapi.yaml](./contracts/orchestrator-openapi.yaml), [specialist-openapi.yaml](./contracts/specialist-openapi.yaml) |
| Protocolo inter-agentes | A2A v1.0, JSON-RPC 2.0/HTTP, `SendMessage`, cabeçalho `A2A-Version: 1.0` | [a2a-protocol.md](./contracts/a2a-protocol.md), research R1/R2 |
| Descoberta | Agent Card em `/.well-known/agent-card.json` | [agent-card-seguranca.json](./contracts/agent-card-seguranca.json), [agent-card-comercial.json](./contracts/agent-card-comercial.json) |
| LLM | OpenAI Responses API, `gpt-6-luna`, saída estruturada para roteamento | research R4/R5 |
| Validação | Pydantic v2 | [data-model.md](./data-model.md) |
| Configuração | `pydantic-settings` + `.env` | [quickstart.md](./quickstart.md#1-configuração) |
| Logs | `logging` + formatter JSON, `X-Correlation-ID` | research R8 |
| Testes | pytest, pytest-asyncio, respx, fake LLM | research R11 |
| Dependências | `uv` + `uv.lock` por agente | research R12 |
| Contêineres | Dockerfile multi-stage `python:3.12-slim`, usuário não-root, `HEALTHCHECK`; `docker-compose.yml` | research R12 |
| Qualidade | ruff (lint/format), mypy | research R13 |

### Plano de execução (fases de implementação)

Ordem prevista — o detalhamento em tarefas será gerado por `/speckit-tasks`.

| Fase | Entrega | Histórias | Critério de saída |
|------|---------|-----------|-------------------|
| 0. Fundação | Estrutura de repositório, pacote `common` (config, logging, erros, `LLMClient` + fake), `.env.example`, ruff/mypy, Dockerfile base | — | lint ok; testes unitários do `common` |
| 1. MVP Orquestrador | `POST /api/v1/atendimentos`, validação, `RespostaAtendimento`, resposta de suporte/fora de escopo, `/health`, Swagger, Dockerfile | US1 (P1) | V1–V3 do quickstart; contrato OpenAPI validado |
| 2. Especialista Segurança | Servidor A2A, Agent Card, executor, prompt, `/api/v1/perguntas`, Dockerfile | US2, US4 | card válido; `SendMessage` responde `COMPLETED` |
| 3. Integração A2A no orquestrador | Registry de cards, cliente A2A, roteador LLM, tratamento de timeout/falha | US2, US4 | V4, V5, V8; testes com respx |
| 4. Especialista Comercial | Igual à fase 2 para o domínio comercial | US3 | V6; card válido |
| 5. Multi-domínio | Delegação paralela + consolidação + status `parcial` | Edge cases | V7, V9 |
| 6. Compose, E2E e documentação | `docker-compose.yml`, testes E2E (`LLM_MODE=fake`), README com arquitetura, avaliação de roteamento `live` | US5 | quickstart completo; SC-003 ≥ 90%; quality gates |

## Project Structure

### Documentation (this feature)

```text
specs/001-atendimento-multiagentes-a2a/
├── plan.md              # Este arquivo
├── research.md          # Fase 0 — decisões técnicas
├── data-model.md        # Fase 1 — entidades, enums, estados
├── quickstart.md        # Fase 1 — execução e validação
├── contracts/
│   ├── orchestrator-openapi.yaml
│   ├── specialist-openapi.yaml
│   ├── a2a-protocol.md
│   ├── agent-card-seguranca.json
│   └── agent-card-comercial.json
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks — ainda não criado)
```

### Source Code (repository root)

```text
agents/
├── common/                         # pacote compartilhado (dependência de caminho)
│   ├── pyproject.toml
│   ├── src/agentes_common/
│   │   ├── config.py               # Settings base (env)
│   │   ├── llm.py                  # LLMClient (OpenAI) + FakeLLMClient
│   │   ├── logging.py              # logs JSON + correlation id
│   │   ├── errors.py               # ErrorResponse + exception handlers
│   │   └── a2a_utils.py            # helpers de Message/Artifact A2A
│   └── tests/unit/
├── orquestrador/
│   ├── pyproject.toml · uv.lock · Dockerfile
│   ├── prompts/                    # roteador.md, suporte.md, consolidador.md
│   ├── knowledge/base_conhecimento.md # suporte técnico geral + referências fictícias da empresa
│   ├── src/orquestrador/
│   │   ├── main.py                 # app FastAPI
│   │   ├── api/routes.py
│   │   ├── models.py               # SolicitacaoAtendimento, RespostaAtendimento...
│   │   ├── services/{atendimento,roteador,consolidador}.py
│   │   └── a2a/{registry,cliente,card}.py
│   └── tests/{unit,contract,integration}/
├── especialista_seguranca/
│   ├── pyproject.toml · uv.lock · Dockerfile
│   ├── prompts/sistema.md
│   ├── knowledge/base_conhecimento.md # segurança geral + políticas fictícias da empresa
│   ├── src/especialista_seguranca/
│   │   ├── main.py
│   │   ├── api/routes.py
│   │   ├── models.py
│   │   ├── services/especialista.py
│   │   └── a2a/{servidor,executor,card}.py
│   └── tests/{unit,contract}/
├── especialista_comercial/
│   ├── prompts/sistema.md
│   └── knowledge/base_conhecimento.md # catálogo, preços de referência e contatos fictícios
tests_e2e/                          # fluxo ponta a ponta via docker compose (LLM_MODE=fake)
├── pyproject.toml
└── test_fluxo_atendimento.py
docker-compose.yml
.env.example
README.md
```

**Structure Decision**: três serviços independentes sob `agents/`, cada um com `pyproject.toml`, lockfile, Dockerfile e testes próprios (Princípio I), compartilhando apenas o pacote explícito `agents/common` (Restrições Técnicas). Os especialistas têm estrutura idêntica, mudando apenas prompt, Agent Card e porta — evita-se, porém, uma "classe especialista genérica parametrizada" em um único serviço, para manter a independência de implantação exigida pela constituição.

## Complexity Tracking

Nenhuma violação da constituição — seção não aplicável.
