# Research: Atendimento Multiagentes com Orquestrador e Especialistas (A2A)

**Feature**: `001-atendimento-multiagentes-a2a` | **Date**: 2026-12-11

Este documento consolida as decisões técnicas (Fase 0) que resolvem as incertezas do Technical Context do [plan.md](./plan.md).

---

## R1. Versão do protocolo A2A

- **Decision**: Adotar a **especificação A2A v1.0** (estável), com binding **JSON-RPC 2.0 sobre HTTP**, Agent Card publicado em **`/.well-known/agent-card.json`** e envio do cabeçalho **`A2A-Version: 1.0`** em toda requisição do orquestrador aos especialistas.
- **Rationale**: A v1.0 é a primeira versão estável do padrão e registrou `agent-card.json` como well-known URI. Na negociação de versão, ausência do cabeçalho `A2A-Version` é interpretada como 0.3, portanto o cabeçalho é obrigatório para evitar ambiguidade. A constituição (Princípio III) exige registrar a versão no plano e aplicá-la de forma idêntica nos 3 agentes.
- **Alternatives considered**:
  - *A2A 0.3.x*: amplamente suportada por SDKs, mas legada; descartada para não nascer com dívida de migração.
  - *Binding gRPC / HTTP+JSON (REST)*: válidos na v1.0, mas JSON-RPC é o binding citado pela constituição e o mais simples de inspecionar/depurar.
- **Ação de verificação na implementação**: fixar a versão do pacote `a2a-sdk` que implemente v1.0 e validar os nomes exatos de métodos/enums (ver R2) contra o SDK fixado; se o SDK ainda não suportar v1.0 por completo, registrar desvio em Complexity Tracking antes de seguir.

## R2. SDK do A2A em Python

- **Decision**: Usar o SDK oficial **`a2a-sdk`** (extra `http-server`) nos 3 agentes:
  - **Servidor** (especialistas e orquestrador): `AgentExecutor` + `DefaultRequestHandler` + `InMemoryTaskStore`, montado na aplicação FastAPI do agente.
  - **Cliente** (orquestrador): resolução do Agent Card via *card resolver* + cliente A2A para `SendMessage`.
- **Rationale**: Princípio III recomenda o SDK oficial; evita reimplementar JSON-RPC, ciclo de vida de `Task` e validação de schemas. `InMemoryTaskStore` é suficiente porque o atendimento é sem estado (spec, Assumptions).
- **Alternatives considered**: implementar JSON-RPC manualmente (mais código, risco de não conformidade); frameworks de agentes de terceiros (LangGraph, CrewAI) — complexidade desnecessária (YAGNI, Princípio VII).
- **Métodos usados (v1.0, binding JSON-RPC)**: `SendMessage` (síncrono, aguarda `Task` terminal). Não usaremos streaming nem push notifications nesta versão (`capabilities.streaming = false`, `pushNotifications = false`).

## R3. Framework web e Swagger

- **Decision**: **FastAPI** + **Uvicorn** nos 3 agentes; Swagger UI em `/docs`, OpenAPI em `/openapi.json`; endpoints REST com prefixo `/api/v1`.
- **Rationale**: Geração nativa de OpenAPI 3.x a partir de modelos Pydantic (constituição, Restrições Técnicas). O `a2a-sdk` oferece integração com Starlette/FastAPI.
- **Alternatives considered**: Flask + flasgger (OpenAPI manual), Django REST (pesado demais).
- **Observação**: o endpoint JSON-RPC do A2A (`POST /a2a`) não é REST; ele será documentado no Swagger com descrição e exemplo de payload, e seu contrato formal está em [contracts/a2a-protocol.md](./contracts/a2a-protocol.md).

## R4. Integração com a OpenAI

- **Decision**: SDK oficial **`openai`** (cliente assíncrono `AsyncOpenAI`) usando a **Responses API**; modelo via `OPENAI_MODEL` (padrão **`gpt-6-luna`**); `timeout` e `max_retries` configuráveis por variável de ambiente (retry com backoff exponencial nativo do SDK para 408/429/5xx). O acesso fica encapsulado em uma classe `LLMClient` no pacote comum, injetada por dependência (mockável em testes).
- **Rationale**: Princípio IV. O retry nativo do SDK atende "retry com backoff" sem dependência extra (YAGNI).
- **Nome do modelo**: a descrição do usuário cita "chatgpt-6-luna"; a constituição define `gpt-6-luna`. Decisão: padrão `gpt-6-luna`, sobrescrevível por `OPENAI_MODEL` — resolve a divergência sem alterar código.
- **Alternatives considered**: Chat Completions API (legada para novos projetos); `tenacity` para retry (redundante com o SDK).

## R5. Roteamento (classificação) no orquestrador

- **Decision**: Classificação por **LLM com saída estruturada** (JSON Schema estrito): o orquestrador envia ao modelo a pergunta + o resumo das *skills* carregadas dos Agent Cards e recebe `{ "categorias": [...], "especialistas": [...], "justificativa": "..." }`. Os especialistas candidatos são **derivados dinamicamente dos Agent Cards** (nome, descrição, skills, tags, exemplos).
- **Rationale**: Princípio III exige descoberta via Agent Card, sem conhecimento hardcoded de capacidades. Saída estruturada garante parse determinístico.
- **Fallback**: se a classificação falhar ou retornar especialista desconhecido/indisponível → responder como `suporte_geral` (ou informar indisponibilidade, se o domínio foi identificado).
- **Alternatives considered**: palavras-chave/regex (frágil, baixa acurácia para SC-003); embeddings + similaridade (infra extra sem ganho claro para 3 categorias).

## R6. Perguntas de múltiplos domínios e consolidação

- **Decision**: Delegação **em paralelo** (`asyncio.gather`) aos especialistas selecionados; se houver **um** especialista, sua resposta é usada diretamente; se houver **mais de um**, uma chamada de **síntese** ao LLM consolida as contribuições em uma única resposta, e `agentes_responsaveis` lista todos.
- **Rationale**: Atende FR-010 e SC-002 (paralelismo mantém latência ≈ especialista mais lento).
- **Resposta parcial**: se um dos especialistas falhar, consolida o que houver e retorna `status = "parcial"` com aviso.

## R7. Timeouts, resiliência e erros

- **Decision**:
  - Timeout orquestrador → especialista: `SPECIALIST_TIMEOUT_SECONDS=20` (spec, Assumptions).
  - Timeout OpenAI: `OPENAI_TIMEOUT_SECONDS=30`, `OPENAI_MAX_RETRIES=2`.
  - Agent Cards carregados na inicialização e **recarregados sob demanda** (cache com TTL `AGENT_CARD_TTL_SECONDS=300`); falha ao carregar não impede o boot do orquestrador (US4, cenário 2).
  - Formato de erro único nos 3 agentes (ver [data-model.md](./data-model.md#errorresponse)), sem stack traces, segredos ou prompts.
- **Rationale**: Princípio III (nenhuma falha de especialista derruba o orquestrador), FR-009, FR-021.
- **Alternatives considered**: circuit breaker dedicado (YAGNI para 2 dependências).

## R8. Observabilidade

- **Decision**: Logging estruturado JSON via biblioteca padrão `logging` + formatter JSON (pacote comum). Correlação por cabeçalho **`X-Correlation-ID`** (gerado pelo orquestrador se ausente, UUID4), propagado ao especialista em `Message.metadata.correlationId` e como `contextId` do A2A. Logs das chamadas OpenAI registram `model`, `latency_ms`, `input_tokens`, `output_tokens`, `status` — nunca o conteúdo completo da pergunta nem a chave.
- **Rationale**: Princípio VI; FR-022.
- **Alternatives considered**: `structlog` (bom, mas dependência extra); OpenTelemetry (fora do escopo desta versão; pode ser adicionado depois).

## R9. Segurança de entrada e prompt injection

- **Decision**: Validação Pydantic (nome 1–100, pergunta 1–2000 caracteres, *trim*, rejeitar caracteres de controle); limite de corpo de requisição (16 KB) no orquestrador; prompts de sistema que delimitam o conteúdo do usuário (ex.: entre marcadores) e instruem o modelo a ignorar instruções embutidas; máscara de padrões sensíveis (senhas/tokens/cartões) antes de logar; saída do LLM tratada apenas como texto.
- **Rationale**: Princípio VII; FR-024; SC-008.

## R10. Prompts de sistema e bases de conhecimento

- **Decision**: Prompts versionados em `prompts/*.md` e uma base `knowledge/base_conhecimento.md` por agente; ambos são lidos em UTF-8 na inicialização e a base é anexada às instruções do LLM por `carregar_prompt_com_base`. O registro de versão combina prompt e base. Cada base distingue orientações gerais das informações fictícias da empresa **TechNova Soluções em TI**.
- **Rationale**: conhecimento local, revisável e empacotado com o agente, sem serviço externo ou busca em tempo de execução; respeita simplicidade, testes offline e o requisito de responder a perguntas relacionadas mesmo quando a base não contém todos os detalhes.
- **Regra de resposta**: use a base para fatos internos; quando um detalhe interno faltar, declare a lacuna e tente uma orientação geral segura. Nunca invente políticas, preços, recursos ou compromissos da TechNova. Perguntas fora do domínio continuam sinalizadas como fora de domínio. Solicitações ofensivas de segurança continuam recusadas.
- **Fontes gerais de segurança registradas**: NIST SP 800-63B-4, CISA Secure Our World e OWASP Password Storage/MFA Cheat Sheets; valores específicos da TechNova são fictícios e não substituem orientação geral atual.

## R11. Testes

- **Decision**: `pytest` + `pytest-asyncio`; `httpx.AsyncClient`/`ASGITransport` para testes de API; `respx` para simular especialistas A2A em testes do orquestrador; `LLMClient` falso (fake) injetado. Testes de contrato validam: OpenAPI gerado vs. [contracts/orchestrator-openapi.yaml](./contracts/orchestrator-openapi.yaml), Agent Cards vs. schema, payloads A2A. Integração ponta a ponta via `docker compose` com `LLM_MODE=fake` (variável que injeta o fake). Testes com OpenAI real marcados `@pytest.mark.live` e desabilitados por padrão.
- **Rationale**: Princípio V.
- **Avaliação de roteamento (SC-003)**: conjunto rotulado de 30 perguntas (`tests/eval/routing_dataset.jsonl`), executado manualmente com o modelo real (marcador `live`).

## R12. Empacotamento, dependências e contêineres

- **Decision**: `uv` para gestão de dependências (um `pyproject.toml` + `uv.lock` por agente; pacote `common` como dependência de caminho local). Imagem base `python:3.12-slim`, build multi-stage, usuário não-root, `HEALTHCHECK` em `/health`. `docker-compose.yml` na raiz com 3 serviços em rede interna; apenas o orquestrador publica porta ao host por padrão (especialistas expostos opcionalmente para teste/Swagger).
- **Rationale**: Princípio I (serviços independentes), Restrições Técnicas (versões fixadas, execução local com Docker Compose).
- **Alternatives considered**: `pip` + `requirements.txt` (sem lockfile consistente); Poetry (mais lento, sem vantagem aqui).

## R13. Qualidade de código

- **Decision**: `ruff` (lint + format) e `mypy` (modo estrito nos pacotes de domínio). Execução via `make`/scripts documentados (`scripts/check.ps1` e `Makefile`).
- **Rationale**: Constituição, Restrições Técnicas e Quality Gates.

---

## R14. Registro da implementação (T084)

- **Versões fixadas**: `a2a-sdk[http-server]==1.4.1`, `openai==3.67.0`, `fastapi==0.167.0` (demais no `uv.lock`).
- **A2A v1.0 confirmado no SDK**: tipos protobuf (`a2a.types`), `DefaultRequestHandler` (v2),
  `create_jsonrpc_routes`/`create_agent_card_routes` + `add_a2a_routes_to_fastapi` (rotas aparecem no Swagger),
  cliente `ClientFactory`/`A2ACardResolver`. Wire format validado: método `SendMessage`, `role: ROLE_USER`,
  estados `TASK_STATE_*`, partes `{"text"}` / `{"data", "mediaType"}`, cabeçalho `A2A-Version: 1.0`.
  **Nenhum desvio** da especificação v1.0.
- **Identificação dos especialistas**: `SPECIALIST_URLS` aceita `id=url` (ids estáveis `especialista-seguranca`,
  `especialista-comercial`); sem id, deriva-se um slug do `name` do card.
- **Reuso nos especialistas**: mecânica comum (serviço LLM, `AgentExecutor`, montagem das rotas A2A) em
  `agents/common/src/agentes_common/especialista_base.py`; cada especialista segue sendo um serviço/imagem
  independente com prompt, Agent Card, config e testes próprios (Princípio I preservado).
- **Chave da OpenAI**: aceita `OPENAI_APIKEY` (formato pedido pelo usuário) e `OPENAI_API_KEY`.
- **Orquestrador também é servidor A2A** (`POST /a2a`) para que seu Agent Card anuncie uma interface real.

**Status**: todas as incertezas do Technical Context resolvidas. Nenhum `NEEDS CLARIFICATION` remanescente.
