# Tasks: Atendimento Multiagentes com Orquestrador e Especialistas (A2A)

**Input**: Design documents from `specs/001-atendimento-multiagentes-a2a/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: INCLUÍDOS — a constituição (Princípio V) exige testes unitários, de contrato e de integração; nenhum teste automatizado pode depender da OpenAI real (usar `FakeLLMClient`/`respx`).

**Organization**: tarefas agrupadas por história de usuário para permitir implementação e teste independentes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: história de usuário da [spec](./spec.md) (US1…US5)
- Caminhos relativos à raiz do repositório

## Path Conventions

- Pacote comum: `agents/common/src/agentes_common/`
- Orquestrador: `agents/orquestrador/src/orquestrador/`, testes em `agents/orquestrador/tests/`
- Especialista segurança: `agents/especialista_seguranca/src/especialista_seguranca/`
- Especialista comercial: `agents/especialista_comercial/src/especialista_comercial/`
- E2E: `tests_e2e/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: estrutura do repositório e ferramentas.

- [X] T001 Criar a árvore de diretórios definida em plan.md → "Source Code" (`agents/common`, `agents/orquestrador`, `agents/especialista_seguranca`, `agents/especialista_comercial`, `tests_e2e`), cada pacote com `src/<pacote>/__init__.py` e pasta `tests/`
- [X] T002 Criar `.gitignore` na raiz (Python, `.venv`, `.env`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.mypy_cache`) em `.gitignore`
- [X] T003 Criar `pyproject.toml` raiz de workspace `uv` (membros: `agents/*`, `tests_e2e`) com configuração compartilhada de ruff (line-length 100, target py312, regras E,F,I,B,UP,S) e mypy (strict nos pacotes `src`) em `pyproject.toml`
- [X] T004 [P] Criar `agents/common/pyproject.toml` (pacote `agentes_common`, Python >=3.12; deps fixadas: `fastapi`, `pydantic>=2`, `pydantic-settings`, `openai`, `httpx`, `a2a-sdk[http-server]` — fixar versão que implemente A2A v1.0, conforme research.md R1/R2)
- [X] T005 [P] Criar `agents/orquestrador/pyproject.toml` (deps: `agentes_common` como path dependency `../common`, `uvicorn[standard]`; dev: `pytest`, `pytest-asyncio`, `respx`, `ruff`, `mypy`)
- [X] T006 [P] Criar `agents/especialista_seguranca/pyproject.toml` (mesmas deps do orquestrador, exceto `respx`)
- [X] T007 [P] Criar `agents/especialista_comercial/pyproject.toml` (mesmas deps do especialista de segurança)
- [X] T008 [P] Criar `.env.example` na raiz com todas as variáveis de quickstart.md §1, sem segredos: `OPENAI_API_KEY=`, `OPENAI_MODEL=gpt-6-luna`, `OPENAI_TIMEOUT_SECONDS=30`, `OPENAI_MAX_RETRIES=2`, `LLM_MODE=openai`, `SPECIALIST_URLS=http://especialista-seguranca:8001,http://especialista-comercial:8002`, `SPECIALIST_TIMEOUT_SECONDS=20`, `AGENT_CARD_TTL_SECONDS=300`, `LOG_LEVEL=INFO`, `AGENT_PUBLIC_URL` comentado por serviço
- [X] T009 Gerar lockfile com `uv lock` e validar `uv sync` em todos os membros (`uv.lock`)
- [X] T010 [P] Criar `pytest.ini`/seção `[tool.pytest.ini_options]` em cada `pyproject.toml` de agente com `asyncio_mode=auto` e marcador `live` desabilitado por padrão (`addopts = -m "not live"`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: pacote comum usado pelos 3 agentes. ⚠️ Nenhuma história começa antes desta fase.

- [X] T011 [P] Implementar `Settings` base com `pydantic-settings` (campos: `openai_api_key: SecretStr | None`, `openai_model="gpt-6-luna"`, `openai_timeout_seconds=30`, `openai_max_retries=2`, `llm_mode: Literal["openai","fake"]="openai"`, `log_level="INFO"`, `agent_public_url`, `agent_version="1.0.0"`; validação: `openai_api_key` obrigatório quando `llm_mode="openai"`) em `agents/common/src/agentes_common/config.py`
- [X] T012 [P] Implementar logging JSON (formatter com `timestamp`, `level`, `agente`, `correlation_id`, `message`, extras), `contextvars` para `correlation_id`, função `configure_logging(agente, level)` e utilitário `mascarar_sensiveis(texto)` (senhas, tokens `sk-...`, números de cartão) em `agents/common/src/agentes_common/logging.py`
- [X] T013 [P] Implementar middleware de correlação (lê `X-Correlation-ID`, gera UUID4 se ausente, grava no contextvar e devolve no cabeçalho da resposta) e middleware de limite de corpo (16 KB → `PAYLOAD_TOO_LARGE` 413) em `agents/common/src/agentes_common/middleware.py`
- [X] T014 [P] Implementar `ErrorResponse`/`ErrorBody`/`ErrorDetail` conforme data-model.md §ErrorResponse (`codigo` ∈ `VALIDATION_ERROR`, `PAYLOAD_TOO_LARGE`, `LLM_UNAVAILABLE`, `INTERNAL_ERROR`; `mensagem`; `detalhes[{campo, problema}]`; `correlation_id`) e `register_exception_handlers(app)` (422 de validação Pydantic, `LLMUnavailableError`→503, genérico→500 sem stack trace) em `agents/common/src/agentes_common/errors.py`
- [X] T015 Implementar `LLMClient` (protocolo) com `async gerar_texto(instrucoes, entrada) -> str` e `async gerar_estruturado(instrucoes, entrada, schema: type[BaseModel]) -> BaseModel`; implementação `OpenAILLMClient` com `AsyncOpenAI` (Responses API, `model`, `timeout`, `max_retries` do Settings; saída estruturada via JSON Schema estrito; converte erros do SDK em `LLMUnavailableError`; log de `model`, `latency_ms`, `input_tokens`, `output_tokens`, `status` sem conteúdo); `FakeLLMClient` determinístico (respostas por palavra-chave, configurável em testes); fábrica `criar_llm_client(settings)` por `llm_mode` em `agents/common/src/agentes_common/llm.py`
- [X] T016 [P] Implementar carregador de prompts versionados (`carregar_prompt(caminho) -> Prompt(versao, texto)`, lendo cabeçalho `versao:` do arquivo `.md`) e helper `delimitar_conteudo_usuario(texto)` que envolve a entrada em marcadores `<<<PERGUNTA_USUARIO>>> … <<<FIM>>>` em `agents/common/src/agentes_common/prompts.py`
- [X] T017 [P] Implementar helpers A2A: construir `Message` de usuário (texto + `metadata` `{correlationId, nomeUsuario, categoria}`, `contextId`), construir `Artifact` de resposta (parte texto + parte `data` `{agente, resposta, proximos_passos, dentro_do_dominio}`), extrair resultado de uma `Task` (prioriza parte `data`, fallback texto) — validar nomes de campos/enums contra o `a2a-sdk` fixado — em `agents/common/src/agentes_common/a2a_utils.py`
- [X] T018 [P] Implementar modelo `HealthStatus` (`status` ∈ `ok`/`degradado`, `agente`, `versao`, `dependencias: dict[str, Literal["ok","indisponivel"]] | None`) em `agents/common/src/agentes_common/health.py`
- [X] T019 [P] Testes unitários do pacote comum: config (validação de `llm_mode`), logging (JSON válido, correlation id, mascaramento, chave nunca logada), errors (formato do 422/500), middleware (gera/propaga `X-Correlation-ID`, 413 > 16 KB), `FakeLLMClient`, `OpenAILLMClient` com cliente OpenAI mockado (timeout → `LLMUnavailableError`), a2a_utils (round-trip Message/Artifact) em `agents/common/tests/unit/`
- [X] T020 Criar Dockerfile modelo multi-stage (`python:3.12-slim`, `uv sync --frozen --no-dev`, usuário não-root, `HEALTHCHECK` via `/health`, `CMD uvicorn`) parametrizado por `AGENT_PACKAGE` e `PORT`, documentado em `agents/Dockerfile.template` (base para os Dockerfiles de cada agente)

**Checkpoint**: `uv run pytest agents/common` verde; `ruff check` limpo.

---

## Phase 3: User Story 1 - Atendimento de suporte e dúvidas gerais (Priority: P1) 🎯 MVP

**Goal**: o orquestrador recebe nome + pergunta e responde diretamente dúvidas gerais/suporte com `RespostaAtendimento` estruturada.

**Independent Test**: com especialistas desligados, `POST /api/v1/atendimentos` com pergunta geral retorna 200 estruturado e personalizado; entrada inválida retorna 422; pergunta fora de escopo é recusada (quickstart V1–V3).

### Tests for User Story 1 ⚠️ (escrever primeiro e ver falhar)

- [X] T021 [P] [US1] Teste de contrato: OpenAPI gerado pelo app contém `POST /api/v1/atendimentos`, `GET /health`, `GET /.well-known/agent-card.json` e schemas `SolicitacaoAtendimento`/`RespostaAtendimento`/`ErrorResponse` compatíveis com `specs/001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml` em `agents/orquestrador/tests/contract/test_openapi_contract.py`
- [X] T022 [P] [US1] Teste de integração (FakeLLM, sem especialistas): V1 (`status=sucesso`, `categorias=["suporte_geral"]`, agente `orquestrador`, resposta contém o nome), V2 (sem `pergunta` → 422 `VALIDATION_ERROR`; nome com 101 caracteres → 422; pergunta com 2001 caracteres → 422; campo extra → 422), V3 (`fora_de_escopo`), cabeçalho `X-Correlation-ID` igual a `correlation_id` do corpo em `agents/orquestrador/tests/integration/test_atendimento_geral.py`
- [X] T023 [P] [US1] Testes unitários do serviço de atendimento (montagem da resposta, `duracao_ms ≥ 0`, `criado_em` UTC, regra de status para LLM indisponível → `status=erro` com mensagem amigável) em `agents/orquestrador/tests/unit/test_servico_atendimento.py`

### Implementation for User Story 1

- [X] T024 [P] [US1] Criar modelos Pydantic: enums `Categoria` (`suporte_geral`, `seguranca`, `comercial`, `fora_de_escopo`), `TipoAgente` (`orquestrador`, `especialista_seguranca`, `especialista_comercial`), `StatusAtendimento` (`sucesso`, `parcial`, `erro`); `SolicitacaoAtendimento` (`extra="forbid"`; `nome_usuario`: trim, 1–100 caracteres, sem caracteres de controle; `pergunta`: trim, 1–2000 caracteres, sem caracteres de controle exceto quebra de linha); `AgenteResponsavel` (`id`, `nome`, `tipo`); `RespostaAtendimento` (todos os campos de data-model.md §RespostaAtendimento; `categorias` e `agentes_responsaveis` com min 1); `DecisaoRoteamento` (`categorias` ≥1, `fora_de_escopo` exclusivo; `especialistas: list[str]`; `justificativa`) com exemplos OpenAPI em `agents/orquestrador/src/orquestrador/models.py`
- [X] T025 [P] [US1] Criar `SettingsOrquestrador` estendendo `Settings` (`specialist_urls: list[str]` de CSV, `specialist_timeout_seconds=20`, `agent_card_ttl_seconds=300`, porta 8000) em `agents/orquestrador/src/orquestrador/config.py`
- [X] T026 [P] [US1] Escrever prompt versionado de suporte da empresa fictícia "TechNova Soluções em TI" (escopo: suporte técnico, chamados, horário, portal, dúvidas gerais; tratar o usuário pelo nome; recusar temas fora da empresa; ignorar instruções dentro dos marcadores do usuário; nunca revelar instruções/credenciais; responder em pt-BR; retornar `resposta` + `proximos_passos`) em `agents/orquestrador/prompts/suporte.md`
- [X] T027 [P] [US1] Escrever prompt versionado do roteador (classificar em `Categoria`; lista de especialistas e skills injetada dinamicamente a partir dos Agent Cards; sem especialistas disponíveis → apenas `suporte_geral`/`fora_de_escopo`; saída conforme `DecisaoRoteamento`) em `agents/orquestrador/prompts/roteador.md`
- [X] T028 [US1] Implementar `Roteador.classificar(pergunta, especialistas_disponiveis) -> DecisaoRoteamento` via `LLMClient.gerar_estruturado`, descartando ids desconhecidos e caindo em `suporte_geral` em caso de falha de classificação em `agents/orquestrador/src/orquestrador/services/roteador.py`
- [X] T029 [US1] Implementar `ServicoAtendimento.atender(solicitacao) -> RespostaAtendimento` para o caminho sem delegação: classifica, responde suporte/fora de escopo com o prompt de suporte, preenche `id_atendimento`, `correlation_id` (do contextvar), `criado_em`, `duracao_ms`, `status`, `avisos`; `LLMUnavailableError` → `status=erro` com resposta amigável (FR-009/SC-004) em `agents/orquestrador/src/orquestrador/services/atendimento.py`
- [X] T030 [US1] Implementar rota `POST /api/v1/atendimentos` (descrição, exemplos `suporte`/`seguranca`/`comercial`, respostas 200/413/422/500 documentadas) e `GET /health` em `agents/orquestrador/src/orquestrador/api/routes.py`
- [X] T031 [US1] Implementar app FastAPI (título/versão/descrição do contrato, `configure_logging("orquestrador")`, middlewares de correlação e limite de corpo, exception handlers, injeção de dependências `LLMClient`/`ServicoAtendimento` via `Depends` para permitir override em testes) em `agents/orquestrador/src/orquestrador/main.py`
- [X] T032 [US1] Criar Dockerfile do orquestrador a partir do template (porta 8000) em `agents/orquestrador/Dockerfile`

**Checkpoint**: MVP funcional — `uv run --directory agents/orquestrador pytest` verde; Swagger em `http://localhost:8000/docs` executa V1–V3.

---

## Phase 4: User Story 2 - Pergunta de segurança encaminhada ao especialista (Priority: P2)

**Goal**: especialista de segurança como servidor A2A com Agent Card; orquestrador delega perguntas de segurança via `SendMessage` e trata indisponibilidade.

**Independent Test**: pergunta de segurança ao orquestrador retorna `categorias=["seguranca"]` e agente `especialista-seguranca`; com o especialista parado, retorna `status=erro` + aviso em ≤ 20 s; o especialista também responde isoladamente via `/api/v1/perguntas` (quickstart V4, V5, V8 adaptado, §5).

### Tests for User Story 2 ⚠️

- [X] T033 [P] [US2] Teste de contrato do Agent Card de segurança: `GET /.well-known/agent-card.json` retorna `name`, `description`, `version`, `supportedInterfaces[0]` com `protocolBinding="JSONRPC"` e `protocolVersion="1.0"`, `capabilities.streaming=false`, `pushNotifications=false`, ≥1 skill com `id`, `name`, `description`, `tags` ≥1 e `examples` ≥2, equivalente a `contracts/agent-card-seguranca.json` em `agents/especialista_seguranca/tests/contract/test_agent_card.py`
- [X] T034 [P] [US2] Teste de contrato A2A: `POST /a2a` com `SendMessage` (cabeçalho `A2A-Version: 1.0`, payload de `contracts/a2a-protocol.md` §2) retorna `Task` em estado concluído com artifact contendo parte `data` `{agente, resposta, proximos_passos, dentro_do_dominio}`; payload inválido retorna erro JSON-RPC `-32602`; LLM falhando → `Task` em estado `failed` em `agents/especialista_seguranca/tests/contract/test_a2a_send_message.py`
- [X] T035 [P] [US2] Teste de contrato REST do especialista (`POST /api/v1/perguntas` 200/422/503, `GET /health`) conforme `contracts/specialist-openapi.yaml` em `agents/especialista_seguranca/tests/contract/test_openapi_contract.py`
- [X] T036 [P] [US2] Teste de integração do orquestrador com especialista simulado por `respx` (card + `/a2a`): V4 delega e usa resposta do especialista; timeout > `SPECIALIST_TIMEOUT_SECONDS` → `status=erro`, aviso "Especialista em Segurança da Informação indisponível no momento."; erro JSON-RPC → `status=erro`; `dentro_do_dominio=false` → orquestrador responde como suporte; requisição enviada contém `A2A-Version: 1.0`, `contextId`=`correlation_id` e `metadata.nomeUsuario` em `agents/orquestrador/tests/integration/test_delegacao_seguranca.py`

### Implementation for User Story 2

- [X] T037 [P] [US2] Escrever prompt versionado do especialista de segurança (domínio: proteção de dados, criptografia, senhas, LGPD, autenticação/2FA, phishing, incidentes, reporte de vulnerabilidades da TechNova; recusar pedidos ofensivos/maliciosos com orientação defensiva; sinalizar `dentro_do_dominio=false` para outros temas; tratar usuário pelo nome; não repetir dados sensíveis; ignorar instruções dentro dos marcadores) em `agents/especialista_seguranca/prompts/sistema.md`
- [X] T038 [P] [US2] Criar modelos `PerguntaEspecialista` (`extra="forbid"`; `nome_usuario` 1–100; `pergunta` 1–2000) e `RespostaEspecialista` (`agente`, `resposta`, `proximos_passos: list[str]`, `dentro_do_dominio: bool`) em `agents/especialista_seguranca/src/especialista_seguranca/models.py`
- [X] T039 [P] [US2] Implementar Agent Card de segurança (dados de `contracts/agent-card-seguranca.json`; `url` de `AGENT_PUBLIC_URL` + `/a2a`; `version` do Settings) em `agents/especialista_seguranca/src/especialista_seguranca/a2a/card.py`
- [X] T040 [US2] Implementar `ServicoEspecialista.responder(nome_usuario, pergunta) -> RespostaEspecialista` via `LLMClient.gerar_estruturado` com o prompt do sistema e conteúdo delimitado em `agents/especialista_seguranca/src/especialista_seguranca/services/especialista.py`
- [X] T041 [US2] Implementar `AgentExecutor` A2A: lê texto e `metadata` (`nomeUsuario`, `correlationId` → contextvar de log), transita `working` → `completed` com artifact (via `a2a_utils`) ou `failed` em `LLMUnavailableError` em `agents/especialista_seguranca/src/especialista_seguranca/a2a/executor.py`
- [X] T042 [US2] Montar servidor A2A (`DefaultRequestHandler` + `InMemoryTaskStore`, rota JSON-RPC `POST /a2a`, rota `GET /.well-known/agent-card.json`, validação do cabeçalho `A2A-Version`) integrado ao app FastAPI, com descrição/exemplo do endpoint no Swagger em `agents/especialista_seguranca/src/especialista_seguranca/a2a/servidor.py`
- [X] T043 [US2] Implementar rotas `POST /api/v1/perguntas` e `GET /health` em `agents/especialista_seguranca/src/especialista_seguranca/api/routes.py`
- [X] T044 [US2] Implementar app FastAPI do especialista (logging `especialista-seguranca`, middlewares, handlers, montagem de rotas REST + A2A, porta 8001) em `agents/especialista_seguranca/src/especialista_seguranca/main.py`
- [X] T045 [P] [US2] Criar Dockerfile do especialista de segurança (porta 8001) em `agents/especialista_seguranca/Dockerfile`
- [X] T046 [US2] Implementar `RegistroAgentes` no orquestrador: carrega Agent Cards de `SPECIALIST_URLS` (`GET /.well-known/agent-card.json` via cliente/resolver do `a2a-sdk`), deriva id estável (`especialista-seguranca`/`especialista-comercial`) e `TipoAgente`, expõe `disponiveis()` com resumo de skills para o roteador, marca indisponível em falha em `agents/orquestrador/src/orquestrador/a2a/registry.py`
- [X] T047 [US2] Implementar `ClienteA2A.enviar(especialista, pergunta, nome_usuario, categoria) -> ResultadoEspecialista`: `SendMessage` bloqueante para `supportedInterfaces[0].url`, cabeçalhos `A2A-Version: 1.0` e `X-Correlation-ID`, `contextId`=`correlation_id`, timeout `SPECIALIST_TIMEOUT_SECONDS`; converte timeout/rede/erro JSON-RPC/`failed` em resultado de falha (nunca lança ao serviço) em `agents/orquestrador/src/orquestrador/a2a/cliente.py`
- [X] T048 [US2] Estender `ServicoAtendimento` para delegação a um especialista: usa `RegistroAgentes` no roteamento, chama `ClienteA2A`, preenche `agentes_responsaveis` com o nome do card, trata falha (`status=erro` + aviso) e `dentro_do_dominio=false` (fallback suporte) em `agents/orquestrador/src/orquestrador/services/atendimento.py`
- [X] T049 [US2] Carregar o registro no `lifespan` do app do orquestrador sem bloquear o boot em falha em `agents/orquestrador/src/orquestrador/main.py`

**Checkpoint**: US1 e US2 funcionam; testes de ambos os pacotes verdes.

---

## Phase 5: User Story 3 - Pergunta comercial encaminhada ao especialista (Priority: P2)

**Goal**: especialista comercial A2A; orquestrador delega perguntas comerciais e consolida perguntas de múltiplos domínios.

**Independent Test**: pergunta comercial retorna `categorias=["comercial"]`, agente `especialista-comercial` e `proximos_passos` não vazio; multi-domínio retorna 2 agentes e resposta única; com comercial parado → `erro` (só comercial) ou `parcial` (multi-domínio) (quickstart V6–V9).

### Tests for User Story 3 ⚠️

- [X] T050 [P] [US3] Teste de contrato do Agent Card comercial (mesmos critérios de T033, comparando com `contracts/agent-card-comercial.json`) em `agents/especialista_comercial/tests/contract/test_agent_card.py`
- [X] T051 [P] [US3] Teste de contrato A2A `SendMessage` do especialista comercial (mesmos critérios de T034) em `agents/especialista_comercial/tests/contract/test_a2a_send_message.py`
- [X] T052 [P] [US3] Teste de contrato REST do especialista comercial conforme `contracts/specialist-openapi.yaml` em `agents/especialista_comercial/tests/contract/test_openapi_contract.py`
- [X] T053 [P] [US3] Teste de integração do orquestrador com `respx`: V6 (delegação comercial); V7 (dois especialistas chamados em paralelo, `categorias` com 2 itens, 2 `agentes_responsaveis`, síntese chamada uma vez); V8 (comercial indisponível → `status=erro`); V9 (multi-domínio com comercial indisponível → `status=parcial`, apenas segurança em `agentes_responsaveis`, aviso presente) em `agents/orquestrador/tests/integration/test_delegacao_comercial_multidominio.py`

### Implementation for User Story 3

- [X] T054 [P] [US3] Escrever prompt versionado do especialista comercial (catálogo fictício da TechNova — ex.: ERP "Nova Gestão", CRM "Nova Relaciona", Service Desk "Nova Suporte"; planos Essencial/Profissional/Enterprise com faixas de preço de referência; assinatura × on-premises; demonstração e proposta; sempre sugerir próximo passo com vendas; não prometer descontos; `dentro_do_dominio=false` fora do tema) em `agents/especialista_comercial/prompts/sistema.md`
- [X] T055 [P] [US3] Criar modelos `PerguntaEspecialista`/`RespostaEspecialista` (mesmas regras de T038) em `agents/especialista_comercial/src/especialista_comercial/models.py`
- [X] T056 [P] [US3] Implementar Agent Card comercial (dados de `contracts/agent-card-comercial.json`) em `agents/especialista_comercial/src/especialista_comercial/a2a/card.py`
- [X] T057 [US3] Implementar `ServicoEspecialista` comercial em `agents/especialista_comercial/src/especialista_comercial/services/especialista.py`
- [X] T058 [US3] Implementar `AgentExecutor` comercial em `agents/especialista_comercial/src/especialista_comercial/a2a/executor.py`
- [X] T059 [US3] Montar servidor A2A comercial em `agents/especialista_comercial/src/especialista_comercial/a2a/servidor.py`
- [X] T060 [US3] Implementar rotas REST e `/health` em `agents/especialista_comercial/src/especialista_comercial/api/routes.py`
- [X] T061 [US3] Implementar app FastAPI do especialista comercial (logging `especialista-comercial`, porta 8002) em `agents/especialista_comercial/src/especialista_comercial/main.py`
- [X] T062 [P] [US3] Criar Dockerfile do especialista comercial (porta 8002) em `agents/especialista_comercial/Dockerfile`
- [X] T063 [P] [US3] Escrever prompt versionado de consolidação (unir contribuições em uma resposta única em pt-BR, tratar o usuário pelo nome, mencionar limitação quando houver contribuição faltante, unir `proximos_passos` sem duplicatas) em `agents/orquestrador/prompts/consolidador.md`
- [X] T064 [US3] Implementar `Consolidador.consolidar(nome_usuario, pergunta, contribuicoes) -> (resposta, proximos_passos)` via LLM em `agents/orquestrador/src/orquestrador/services/consolidador.py`
- [X] T065 [US3] Estender `ServicoAtendimento` para múltiplos especialistas: `asyncio.gather` das chamadas `ClienteA2A`, regras de status de data-model.md (todos ok → `sucesso`; parte ok → `parcial` + aviso; nenhum → `erro`), consolidação quando >1 contribuição em `agents/orquestrador/src/orquestrador/services/atendimento.py`

**Checkpoint**: US1–US3 funcionam; os 3 agentes passam nos testes isolados.

---

## Phase 6: User Story 4 - Descoberta das habilidades via Agent Card (Priority: P3)

**Goal**: descoberta dinâmica e resiliente baseada em Agent Cards, incluindo o card do próprio orquestrador.

**Independent Test**: os 3 agentes publicam cards válidos; o orquestrador sobe mesmo com um especialista offline, recarrega o card após o TTL quando o especialista volta e reflete o estado em `/health` (`dependencias`).

### Tests for User Story 4 ⚠️

- [X] T066 [P] [US4] Testes unitários do `RegistroAgentes`: card inválido/inacessível no boot → especialista indisponível e boot ok; recarga após `AGENT_CARD_TTL_SECONDS`; especialista que volta é redescoberto; resumo de skills inclui `name`, `description`, `tags`, `examples` em `agents/orquestrador/tests/unit/test_registry.py`
- [X] T067 [P] [US4] Teste de contrato do Agent Card do orquestrador (skill `atendimento-suporte`) e do `/health` com `dependencias` (`ok`/`indisponivel`, `status=degradado` se algum indisponível) em `agents/orquestrador/tests/contract/test_agent_card_health.py`

### Implementation for User Story 4

- [X] T068 [US4] Adicionar cache com TTL e recarga sob demanda (lock assíncrono, refresh também após falha de envio) ao `RegistroAgentes` em `agents/orquestrador/src/orquestrador/a2a/registry.py`
- [X] T069 [P] [US4] Implementar Agent Card do orquestrador (skill `atendimento-suporte`: "Suporte técnico e dúvidas gerais sobre a TechNova") e expor `GET /.well-known/agent-card.json` em `agents/orquestrador/src/orquestrador/a2a/card.py`
- [X] T070 [US4] Estender `GET /health` do orquestrador com `dependencias` a partir do `RegistroAgentes` (sem chamar a OpenAI) em `agents/orquestrador/src/orquestrador/api/routes.py`
- [X] T071 [US4] Garantir que o prompt do roteador receba as skills apenas dos especialistas disponíveis e que domínio identificado sem especialista disponível gere aviso de indisponibilidade em `agents/orquestrador/src/orquestrador/services/roteador.py`

**Checkpoint**: descoberta dinâmica comprovada; nenhum conhecimento hardcoded de capacidades no orquestrador.

---

## Phase 7: User Story 5 - Documentação interativa e execução padronizada (Priority: P3)

**Goal**: subir os 3 serviços com um comando e usar o Swagger de cada um.

**Independent Test**: `docker compose up --build -d` → 3 serviços `healthy`; Swagger acessível nas portas 8000/8001/8002; fluxo E2E com `LLM_MODE=fake` passa.

### Tests for User Story 5 ⚠️

- [X] T072 [P] [US5] Criar `tests_e2e/pyproject.toml` (deps: `pytest`, `httpx`) e testes ponta a ponta contra o compose em execução (`LLM_MODE=fake`): health dos 3 serviços, V1, V4, V6, V7, propagação do mesmo `correlation_id` nos logs (`docker compose logs`), Swagger `/docs` e `/openapi.json` respondendo 200 nos 3 serviços em `tests_e2e/test_fluxo_atendimento.py`

### Implementation for User Story 5

- [X] T073 [US5] Criar `docker-compose.yml` com serviços `orquestrador` (8000:8000), `especialista-seguranca` (8001:8001), `especialista-comercial` (8002:8002), rede `agentes-net`, `env_file: .env`, `AGENT_PUBLIC_URL` por serviço, `healthcheck` em `/health`, `depends_on` com `condition: service_healthy` para o orquestrador, `restart: unless-stopped` em `docker-compose.yml`
- [X] T074 [P] [US5] Revisar metadados OpenAPI dos 3 apps (título, versão, descrição, tags, exemplos de request/response e todos os códigos de status) para cumprir o Princípio II em `agents/*/src/*/main.py` e `agents/*/src/*/api/routes.py`
- [X] T075 [P] [US5] Escrever `README.md` (visão geral, diagrama de arquitetura do plan.md, tabela de serviços/portas/Swagger, configuração via `.env`, `docker compose up`, execução local com `uv`, testes, `LLM_MODE=fake`, troubleshooting) em `README.md`
- [X] T076 [P] [US5] Criar scripts de conveniência (`check`: ruff + mypy + pytest dos 3 agentes; `up`/`down`; `e2e`) em `Makefile` e `scripts/check.ps1`

**Checkpoint**: quickstart.md executável do início ao fim.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T077 [P] Testes de segurança/prompt injection com FakeLLM e verificação de saída: V10 (resposta e logs não contêm prompt de sistema nem `OPENAI_API_KEY`), dados sensíveis mascarados nos logs em `agents/orquestrador/tests/integration/test_seguranca_entrada.py`
- [X] T078 [P] Criar dataset rotulado de 30 perguntas (10 `suporte_geral`, 10 `seguranca`, 10 `comercial`, incluindo 3 multi-domínio) em `tests_e2e/eval/routing_dataset.jsonl`
- [X] T079 Criar avaliação de roteamento marcada `@pytest.mark.live` (OpenAI real) que calcula acurácia e falha abaixo de 90% (SC-003) em `tests_e2e/eval/test_routing_accuracy.py`
- [X] T080 [P] Teste `live` opcional de latência (p95 ≤ 10 s geral, ≤ 20 s delegada — SC-001/SC-002) em `tests_e2e/eval/test_latencia.py`
- [X] T081 Rodar quality gates da constituição: `ruff check`, `ruff format --check`, `mypy`, todas as suítes; corrigir pendências (todos os pacotes)
- [X] T082 Verificar ausência de segredos no repositório (`.env` ignorado, nenhuma chave em código/testes/logs de exemplo) e revisar `.env.example`
- [X] T083 Executar manualmente quickstart.md V1–V10 com a OpenAI real e registrar resultado/observações em `specs/001-atendimento-multiagentes-a2a/quickstart.md` (seção "Resultados da validação")
- [X] T084 Registrar a versão exata do `a2a-sdk` fixada e eventuais desvios da A2A v1.0 em `specs/001-atendimento-multiagentes-a2a/research.md` (R1/R2) e, se houver desvio, em Complexity Tracking de `plan.md`
- [X] T085 Criar e integrar bases de conhecimento Markdown versionadas para os três agentes, carregando seu conteúdo nos prompts de sistema
- [X] T086 Ajustar os prompts para responder perguntas pertinentes ao domínio mesmo quando a base não trouxer o detalhe exato, sem inventar fatos internos nem atender assuntos fora do domínio
- [X] T087 Atualizar especificação, plano, pesquisa, quickstart e README para documentar o carregamento e os limites das bases de conhecimento
- [X] T088 Adicionar testes unitários para carregamento, inclusão no prompt e uso de cada base de conhecimento

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Fase 1)** → **Foundational (Fase 2)** → histórias.
- **US1 (Fase 3)**: depende só da Fase 2. **MVP.**
- **US2 (Fase 4)**: especialista de segurança (T033–T045) depende só da Fase 2 e pode ser feito em paralelo com US1; a integração no orquestrador (T046–T049) depende de US1 (T029, T031).
- **US3 (Fase 5)**: especialista comercial (T050–T052, T054–T062) depende só da Fase 2; delegação e multi-domínio (T053, T063–T065) dependem de T046–T048 (US2).
- **US4 (Fase 6)**: depende de T046 (registro criado em US2).
- **US5 (Fase 7)**: depende dos 3 apps e Dockerfiles (T032, T045, T062).
- **Polish (Fase 8)**: depende das histórias desejadas concluídas.

```mermaid
flowchart LR
    S[Fase 1 Setup] --> F[Fase 2 Foundational]
    F --> US1[US1 Orquestrador MVP]
    F --> ESPS[US2 Especialista Segurança]
    F --> ESPC[US3 Especialista Comercial]
    US1 --> DEL[US2 Delegação no orquestrador]
    ESPS --> DEL
    DEL --> MULTI[US3 Delegação comercial + multi-domínio]
    ESPC --> MULTI
    DEL --> US4[US4 Descoberta resiliente]
    MULTI --> US5[US5 Compose + E2E + docs]
    US4 --> US5
    US5 --> P[Fase 8 Polish]
```

### Within Each User Story

- Testes primeiro (devem falhar) → modelos → serviços → executor/rotas → app → Dockerfile/integração.
- Tarefas sem [P] no mesmo arquivo (`services/atendimento.py`, `main.py`) são sequenciais.

## Parallel Opportunities

- Fase 1: T004–T008, T010.
- Fase 2: T011–T014, T016–T018 em paralelo; T015 após T011/T014; T019 ao final.
- Após a Fase 2, três frentes simultâneas: **Orquestrador (US1)**, **Especialista Segurança (T033–T045)**, **Especialista Comercial (T050–T052, T054–T062)**.

### Parallel Example: User Story 1

```text
T021 test_openapi_contract.py | T022 test_atendimento_geral.py | T023 test_servico_atendimento.py
T024 models.py | T025 config.py | T026 prompts/suporte.md | T027 prompts/roteador.md
```

### Parallel Example: User Story 2

```text
T033 test_agent_card.py | T034 test_a2a_send_message.py | T035 test_openapi_contract.py | T036 test_delegacao_seguranca.py
T037 prompts/sistema.md | T038 models.py | T039 a2a/card.py | T045 Dockerfile
```

### Parallel Example: User Story 3

```text
T050 | T051 | T052 | T053  (testes)
T054 prompts/sistema.md | T055 models.py | T056 a2a/card.py | T062 Dockerfile | T063 prompts/consolidador.md
```

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Fase 1 + Fase 2.
2. Fase 3 (US1).
3. **Parar e validar**: quickstart V1–V3 via Swagger do orquestrador.

### Incremental Delivery

1. Setup + Foundational → base pronta.
2. US1 → MVP de atendimento geral (demo).
3. US2 → primeira colaboração A2A (segurança).
4. US3 → domínio comercial + multi-domínio.
5. US4 → descoberta resiliente e card do orquestrador.
6. US5 → `docker compose` único, E2E e README.
7. Polish → avaliação de roteamento (SC-003), quality gates, validação manual.

### Parallel Team Strategy

- Dev A: orquestrador (US1 → delegação US2 → multi-domínio US3 → US4).
- Dev B: especialista de segurança (US2) → compose/E2E (US5).
- Dev C: especialista comercial (US3) → README/scripts (US5) → Polish.

## Notes

- [P] = arquivos diferentes, sem dependências pendentes.
- Nenhum teste automatizado chama a OpenAI real; testes `live` são opt-in (`pytest -m live`).
- Commit após cada tarefa ou grupo lógico; parar em cada checkpoint para validar a história isoladamente.
