# Tasks: Frontend de Chat para o Atendimento Multiagentes

**Input**: Design documents from `specs/002-frontend-chat-atendimento/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: INCLUÍDOS. A constituição (Princípio V) exige testes de contrato e de integração. Nenhum teste automatizado pode chamar a OpenAI real: componentes usam MSW; o E2E usa o `docker compose` com `LLM_MODE=fake`.

**Organization**: tarefas agrupadas por história de usuário para permitir implementação e teste independentes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: história de usuário da [spec](./spec.md) (US1…US5)
- Caminhos relativos à raiz do repositório

## Path Conventions

- Aplicação: `frontend/src/` (`api/`, `domain/`, `hooks/`, `components/<Componente>/`, `styles/`)
- Testes: `frontend/tests/` (`unit/`, `components/`, `contract/`, `mocks/`) e `frontend/e2e/`
- Cada componente em `frontend/src/components/<Nome>/<Nome>.tsx` + `<Nome>.module.css`
- Nenhum arquivo em `agents/**` é alterado

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: governança, estrutura do projeto React e ferramentas.

- [ ] T001 Aplicar emenda MINOR **1.1.0** em `.specify/memory/constitution.md` (research R14): nova seção "Clientes (Frontend)" com stack React + TypeScript strict + Vite; o frontend MUST consumir apenas o orquestrador (nunca especialistas nem `/a2a`); conteúdo de LLM MUST ser exibido só como texto; testes do frontend MUST NOT chamar a OpenAI real; quality gates do frontend (ESLint, Prettier, `tsc --noEmit`, Vitest, axe sem violações A/AA). Atualizar o Sync Impact Report, `Version: 1.1.0` e `Last Amended: <data>`
- [ ] T002 [P] Ajustar o FR-027 e a Assumption correspondente em `specs/002-frontend-chat-atendimento/spec.md` para refletir a research R2: "O chat MUST alcançar o orquestrador pela mesma origem (proxy reverso), sem exigir liberação de CORS nem alteração nos agentes"
- [ ] T003 Criar o projeto em `frontend/` (ex.: `npm create vite@latest frontend -- --template react-ts`) e remover o conteúdo de exemplo; `frontend/index.html` com `lang="pt-BR"`, `<title>TechNova · Atendimento</title>`, `meta viewport`; `frontend/public/favicon.svg` próprio
- [ ] T004 Definir `frontend/package.json`: `"engines": {"node": ">=24"}`, `"type": "module"` e scripts `dev`, `build` (`tsc -b && vite build`), `preview`, `lint`, `format`, `format:check`, `typecheck` (`tsc --noEmit`), `test` (`vitest run`), `test:watch`, `test:e2e` (`playwright test`)
- [ ] T005 Instalar dependências e gerar `frontend/package-lock.json`: runtime `react`, `react-dom`, `zod`; dev `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom`, `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `msw`, `vitest-axe`, `eslint`, `typescript-eslint`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y`, `prettier`, `@playwright/test`, `@axe-core/playwright`, `yaml` (leitura do OpenAPI no teste de contrato). Versões estáveis mais recentes, fixadas pelo lockfile
- [ ] T006 [P] Configurar `frontend/tsconfig.json` (e `tsconfig.node.json`, se o template usar): `strict: true`, `noUncheckedIndexedAccess`, `noImplicitOverride`, `jsx: react-jsx`, `types` com `vitest/globals` e `@testing-library/jest-dom`
- [ ] T007 [P] Configurar `frontend/vite.config.ts`: plugin React; proxy de desenvolvimento `'/orquestrador'` → `process.env.VITE_ORQUESTRADOR_PROXY ?? 'http://localhost:18000'` com `rewrite` removendo o prefixo e `changeOrigin: true`; bloco `test` do Vitest (`environment: 'jsdom'`, `globals: true`, `setupFiles: ['./tests/setup.ts']`, `include: ['tests/**/*.test.{ts,tsx}']`)
- [ ] T008 [P] Configurar `frontend/eslint.config.js` (flat config: `typescript-eslint` strict, `react`, `react-hooks`, `jsx-a11y` recommended, regra `react/no-danger: error` para proibir `dangerouslySetInnerHTML`) e `frontend/.prettierrc` + `frontend/.prettierignore` (`dist`, `playwright-report`, `test-results`)
- [ ] T009 [P] Criar `frontend/tests/setup.ts`: importa `@testing-library/jest-dom/vitest`, registra os matchers do `vitest-axe`, inicia o servidor MSW (`setupServer`) com `onUnhandledRequest: 'error'`, `resetHandlers` após cada teste, limpa `localStorage` e define `Element.prototype.scrollIntoView` como mock
- [ ] T010 [P] Atualizar `.gitignore` da raiz com `frontend/node_modules/`, `frontend/dist/`, `frontend/playwright-report/`, `frontend/test-results/`; criar `frontend/.env.example` com `VITE_ORQUESTRADOR_PROXY=http://localhost:18000` (sem segredos)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: contrato com o orquestrador, cliente HTTP, tipos, validação e estilos base usados por todas as histórias. ⚠️ Nenhuma história começa antes desta fase.

- [ ] T011 [P] Criar `frontend/src/styles/tokens.css` e `frontend/src/styles/global.css` (research R9): tokens `--agente-orquestrador` (azul-índigo), `--agente-seguranca` (verde-azulado), `--agente-comercial` (âmbar escuro), `--agente-generico` (cinza) e cores de status (sucesso, alerta, erro, verificando), todas com contraste **≥ 4,5:1** para texto sobre o fundo usado; espaçamentos e tipografia; foco visível com contorno **≥ 2 px** e contraste **≥ 3:1**; `@media (prefers-reduced-motion: reduce)` desliga animações e rolagem suave; layout fluido sem rolagem horizontal a partir de **360 px**
- [ ] T012 [P] Implementar os esquemas Zod em `frontend/src/api/esquemas.ts` conforme data-model.md §1: `RespostaAtendimento` com `id_atendimento` string, `nome_usuario` string, `pergunta` string, `categorias` array de string com **mínimo 1 item** (valores desconhecidos aceitos), `agentes_responsaveis` array com **mínimo 1 item** de `{id: string, nome: string, tipo: string}` (`tipo` aceita **qualquer texto**), `resposta` string, `proximos_passos` string[], `status` enum `sucesso | parcial | erro`, `avisos` string[], `correlation_id` string, `criado_em` data ISO 8601 válida, `duracao_ms` **inteiro ≥ 0**; campos extras ignorados. `HealthStatus` com `status` enum `ok | degradado`, `agente`, `versao`, `dependencias` opcional `Record<string, "ok" | "indisponivel">`. `ErrorResponse` `{ erro: { codigo, mensagem, detalhes?: [{campo, problema}], correlation_id } }`. Exportar os tipos inferidos e as constantes `MAX_NOME = 100`, `MAX_PERGUNTA = 2000`
- [ ] T013 [P] Criar os tipos de domínio em `frontend/src/domain/tipos.ts` conforme data-model.md §3: `MensagemUsuario` (`autor: "usuario"`, `id`, `texto`, `nomeUsuario`, `enviadaEm: Date`, `correlationId`, `estado: "enviando" | "respondida" | "falhou"`, `falha: FalhaEnvio | null`), `MensagemResposta` (`autor: "atendimento"`, `id`, `perguntaId`, `texto`, `agentes: AgenteExibicao[]`, `proximosPassos`, `status`, `avisos`, `categorias`, `correlationId`, `duracaoMs`, `recebidaEm: Date`), `Mensagem` (união), `FalhaEnvio` (`mensagem`, `podeReenviar`, `correlationId`), `AgenteExibicao` (`id`, `nome`, `rotuloTipo`, `icone: "balao" | "escudo" | "maleta" | "robo"`, `tema`), `Disponibilidade` (`estado: "verificando" | "disponivel" | "limitado" | "indisponivel"`, `especialistasIndisponiveis: string[]`, `verificadoEm: Date | null`)
- [ ] T014 [P] Implementar `frontend/src/domain/validacao.ts`: `validarNome(texto)` (aplica `trim`; **1 a 100 caracteres**; sem caracteres de controle) e `validarPergunta(texto)` (aplica `trim`; **1 a 2000 caracteres**; sem caracteres de controle **exceto quebra de linha e tabulação**), retornando `{ valido, valor, erro? }` com as mensagens do ui-contract ("Informe um nome de 1 a 100 caracteres.", "Limite de 2000 caracteres atingido.")
- [ ] T015 Implementar `frontend/src/api/clienteOrquestrador.ts` (research R6, contracts/orchestrator-consumption.md): `enviarPergunta({nomeUsuario, pergunta, correlationId, signal?})` faz `POST /orquestrador/api/v1/atendimentos` com corpo **exatamente** `{nome_usuario, pergunta}`, cabeçalhos `Content-Type`/`Accept: application/json` e `X-Correlation-ID`, tempo limite de **60 s** via `AbortController` (combinado com o `signal` externo); `consultarSaude({signal?})` faz `GET /orquestrador/health` com tempo limite de **5 s**. Ambos retornam `ResultadoChamada` discriminado (`ok` | `erroHttp {status, codigo?, mensagemServidor?, detalhes?, correlationId?}` | `erroRede` | `tempoEsgotado` | `respostaInvalida`) e **nunca lançam**; cancelamento pelo `signal` externo retorna `cancelado`. Correlation id resolvido na ordem: corpo → cabeçalho da resposta → id enviado
- [ ] T016 [P] Implementar `frontend/src/api/erros.ts`: `paraFalhaEnvio(resultado, correlationId) -> FalhaEnvio` com o mapeamento de data-model.md §2 (422 `VALIDATION_ERROR` → "Não foi possível enviar: {campo traduzido} {problema}." sem reenviar; 413 → "A pergunta é grande demais. Reduza o texto e tente de novo." sem reenviar; 502/503/504 ou `LLM_UNAVAILABLE` → "O atendimento está indisponível no momento. Tente novamente em instantes." com reenviar; 500/outros → "Ocorreu um erro inesperado no atendimento." com reenviar; `erroRede` → "Não foi possível conectar ao atendimento. Verifique sua conexão."; `tempoEsgotado` → "O atendimento demorou mais que o esperado."; `respostaInvalida` → "Recebemos uma resposta inesperada do atendimento.", todos os três com reenviar). Tradução de campos: `nome_usuario` → "o nome", `pergunta` → "a pergunta". Nunca incluir stack, URL ou corpo bruto
- [ ] T017 [P] Criar ícones SVG próprios (com `aria-hidden="true"`) em `frontend/src/components/icones/` (`IconeBalao`, `IconeEscudo`, `IconeMaleta`, `IconeRobo`, `IconeAlerta`, `IconeErro`, `IconeCopiar`, `IconeEnviar`, `IconeEditar`)
- [ ] T018 [P] Criar fixtures e handlers MSW em `frontend/tests/mocks/`: `fixtures.ts` com respostas `suporte` (agente `orquestrador`), `seguranca`, `comercial`, `multidominio` (2 agentes), `parcial`, `erroEspecialista` (HTTP 200 `status=erro`), `agenteDesconhecido` (`tipo: "especialista_juridico"`) e saúdes `ok`/`degradado`, baseadas nos exemplos do `specs/001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml`; `handlers.ts` com fábricas para `POST /orquestrador/api/v1/atendimentos` (sucesso por fixture, 413, 422 com `detalhes`, 500, 503 `LLM_UNAVAILABLE`, erro de rede `HttpResponse.error()`, atraso configurável, corpo inválido) e `GET /orquestrador/health`; `server.ts` exportando o `setupServer`
- [ ] T019 [P] Testes unitários da base em `frontend/tests/unit/`: `esquemas.test.ts` (aceita fixtures; rejeita `agentes_responsaveis` vazio, `duracao_ms` negativo, `criado_em` inválido; aceita `tipo` desconhecido e campos extras), `validacao.test.ts` (limites 0/1/100/101 e 0/1/2000/2001, só espaços, caracteres de controle, quebra de linha permitida na pergunta), `clienteOrquestrador.test.ts` com MSW (corpo exato com 2 campos, cabeçalho `X-Correlation-ID`, cada variante de `ResultadoChamada`, tempo limite de 60 s com fake timers, cancelamento), `erros.test.ts` (cada linha da tabela de data-model.md §2)
- [ ] T020 [P] Teste de contrato em `frontend/tests/contract/contrato-orquestrador.test.ts`: lê `specs/001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml` com `yaml`; valida **todos** os exemplos de `RespostaAtendimento` contra o esquema Zod; confere que os enums do contrato (`Categoria`, `TipoAgente`, `StatusAtendimento`, `HealthStatus.status`, `ErrorResponse.codigo`) são cobertos pelo chat (rótulos de categoria, mapeamento de agentes e de erros) e que `maxLength` de `nome_usuario`/`pergunta` é igual a `MAX_NOME`/`MAX_PERGUNTA`

**Checkpoint**: `npm run lint && npm run typecheck && npm test` verdes em `frontend/`.

---

## Phase 3: User Story 1 - Conversar com o atendimento e ver quem respondeu (Priority: P1) 🎯 MVP

**Goal**: informar o nome, enviar perguntas e ver cada resposta com texto, selo(s) do(s) agente(s) responsável(is) e próximos passos.

**Independent Test**: com os 3 agentes no ar (ou MSW), informar um nome e enviar perguntas de suporte, segurança, comercial e multidomínio; cada resposta mostra o texto e os selos corretos (quickstart F1–F5, F10, F14).

### Tests for User Story 1 ⚠️ (escrever primeiro e ver falhar)

- [ ] T021 [P] [US1] Testes unitários do reducer (parte US1) em `frontend/tests/unit/conversaReducer.test.ts`: `ENVIAR` adiciona `MensagemUsuario` em `enviando`; `ENVIAR` com outra mensagem `enviando` é ignorado; `RESPOSTA_RECEBIDA` marca a pergunta `respondida` e insere a `MensagemResposta` logo após ela; `RESPOSTA_RECEBIDA` para `perguntaId` inexistente é ignorado; HTTP 200 com `status=erro` resulta em pergunta `respondida`
- [ ] T022 [P] [US1] Testes unitários em `frontend/tests/unit/agentes.test.ts`, `categorias.test.ts` e `linkificar.test.ts`: cada `tipo` conhecido → rótulo/ícone/tema da tabela de data-model.md §3 e tipo desconhecido → "Agente"/`robo`/`--agente-generico` com o nome recebido; rótulos pt-BR das 4 categorias e fallback para o valor recebido; `linkificar` só transforma `http://`/`https://` em links, ignora `javascript:` e preserva o restante como texto
- [ ] T023 [P] [US1] Teste de integração em `frontend/tests/components/fluxo-conversa.test.tsx` (App + MSW): primeiro acesso abre o diálogo "Como podemos te chamar?" e o campo "Sua pergunta" fica desabilitado; após "Maria", enviar pergunta mostra a mensagem do usuário e o status "Atendimento respondendo…" imediatamente; respostas `suporte`, `seguranca`, `comercial` exibem os selos "Orquestrador", "Segurança · Especialista em Segurança da Informação" e "Comercial · Especialista Comercial"; `multidominio` exibe **dois** selos em uma única resposta; próximos passos aparecem como lista "Próximos passos"; Enter envia e Shift+Enter quebra linha; o corpo enviado tem só `nome_usuario`/`pergunta` e o cabeçalho `X-Correlation-ID`; `<script>alert(1)</script>` na resposta aparece como texto literal; nome persiste após remontar o App (F14); `expect(await axe(container)).toHaveNoViolations()`

### Implementation for User Story 1

- [ ] T024 [P] [US1] Implementar `frontend/src/domain/conversaReducer.ts` com estado `{ mensagens: Mensagem[] }`, seletor `aguardandoResposta` (existe `MensagemUsuario` com `estado = "enviando"`) e as ações `ENVIAR` e `RESPOSTA_RECEBIDA` conforme data-model.md §4 (convertendo `RespostaAtendimento` em `MensagemResposta` via `agentes.ts`/`categorias.ts`; `recebidaEm` a partir de `criado_em`)
- [ ] T025 [P] [US1] Implementar `frontend/src/domain/agentes.ts` (`paraAgenteExibicao(agente)` com a tabela de data-model.md §3) e `frontend/src/domain/categorias.ts` (`rotuloCategoria(valor)`)
- [ ] T026 [P] [US1] Implementar `frontend/src/hooks/useNomeUsuario.ts`: estado do nome + leitura/gravação em `localStorage` na chave `technova.chat.nomeUsuario`, ignorando exceções de acesso ao `localStorage` (research R10)
- [ ] T027 [US1] Implementar `frontend/src/hooks/useConversa.ts`: `useReducer(conversaReducer)`; `enviar(texto, nomeUsuario)` valida com `validarPergunta`, gera `id` e `correlationId` com `crypto.randomUUID()`, despacha `ENVIAR`, chama `enviarPergunta` e despacha `RESPOSTA_RECEBIDA` (falhas tratadas em US2); cancela a requisição pendente ao desmontar; expõe `mensagens`, `aguardandoResposta`, `enviar` e callback `aoReceberResposta` (usado por US4)
- [ ] T028 [P] [US1] Implementar `frontend/src/components/TextoComLinks/` (`linkificar.ts` + `TextoComLinks.tsx`): gera nós React (nunca HTML), links com `target="_blank"` e `rel="noopener noreferrer"`, `white-space: pre-wrap`
- [ ] T029 [P] [US1] Implementar `frontend/src/components/SeloAgente/`: ícone + rótulo do tipo + nome (ex.: "Segurança · Especialista em Segurança da Informação"), cor pelo token do `tema`, texto sempre visível (não só cor)
- [ ] T030 [P] [US1] Implementar `frontend/src/components/ListaProximosPassos/`: `<ul aria-label="Próximos passos">` com título visível; não renderiza nada se a lista estiver vazia
- [ ] T031 [P] [US1] Implementar `frontend/src/components/MensagemUsuario/`: `article` "Sua pergunta", balão alinhado à direita, texto com quebras de linha, horário `HH:mm` e indicação "Enviando…" no estado `enviando`
- [ ] T032 [US1] Implementar `frontend/src/components/MensagemResposta/`: `article` "Resposta de {nomes dos agentes}", selos de **todos** os agentes na ordem recebida (FR-009), `TextoComLinks`, `ListaProximosPassos` e horário (depende de T028–T030)
- [ ] T033 [P] [US1] Implementar `frontend/src/components/IndicadorRespondendo/`: `role="status"` com texto "Atendimento respondendo…" e animação desligada em `prefers-reduced-motion`
- [ ] T034 [US1] Implementar `frontend/src/components/ListaMensagens/`: `role="log"`, `aria-live="polite"`, `aria-label="Conversa"`; boas-vindas "Olá, {nome}! Pergunte sobre suporte, segurança da informação ou nossos produtos e planos." quando vazia; rola até a última mensagem a cada nova mensagem (rolagem suave só sem `prefers-reduced-motion`); renderiza `IndicadorRespondendo` enquanto `aguardandoResposta`
- [ ] T035 [P] [US1] Implementar `frontend/src/components/CampoPergunta/`: `textarea` "Sua pergunta" com placeholder "Digite sua pergunta…", contador "{n} de 2000 caracteres", botão "Enviar pergunta" desabilitado para pergunta inválida ou com `aguardandoResposta`; Enter envia, Shift+Enter quebra linha; o campo continua editável durante o envio; expõe `ref` para devolver o foco
- [ ] T036 [P] [US1] Implementar `frontend/src/components/DialogoNome/`: `<dialog>` nativo "Como podemos te chamar?", campo "Seu nome", botão "Começar" desabilitado para nome inválido com a mensagem de `validarNome`; no primeiro acesso abre automaticamente e não fecha com Esc; foco preso e retorno de foco
- [ ] T037 [US1] Implementar `frontend/src/components/CabecalhoChat/` (versão US1): `banner` com o título "TechNova · Atendimento" e o nome em uso
- [ ] T038 [US1] Compor `frontend/src/App.tsx` e `frontend/src/main.tsx`: importa `styles/tokens.css` e `styles/global.css`; usa `useNomeUsuario` e `useConversa`; abre `DialogoNome` sem nome salvo; layout cabeçalho / `ListaMensagens` / `CampoPergunta`; devolve o foco ao campo após cada resposta

**Checkpoint**: MVP funcional. `npm test` verde; `npm run dev` com o compose no ar (porta 18000) executa F1–F5 e F14.

---

## Phase 4: User Story 2 - Entender respostas parciais, falhas e entradas inválidas (Priority: P2)

**Goal**: sinalizar status `parcial`/`erro` e avisos, e tratar falhas de envio com mensagem amigável e reenvio, sem travar o chat.

**Independent Test**: com MSW (ou compose com especialista/orquestrador parados), verificar destaque de resposta parcial e de erro, mensagens de falha, "Tentar novamente" e bloqueio de envios duplicados (quickstart F6–F9).

### Tests for User Story 2 ⚠️

- [ ] T039 [P] [US2] Testes unitários do reducer (parte US2) em `frontend/tests/unit/conversaReducer.test.ts`: `FALHA` marca a pergunta `falhou` com `falha`; `REENVIAR` volta para `enviando` com novo `correlationId` e `falha = null`; `REENVIAR` de pergunta `respondida` ou com `podeReenviar=false` é ignorado
- [ ] T040 [P] [US2] Teste de integração em `frontend/tests/components/falhas.test.tsx` (App + MSW): `parcial` exibe "Resposta parcial" com avisos; HTTP 200 `status=erro` exibe "Não foi possível atender completamente" com avisos; 422 exibe a mensagem de validação traduzida sem "Tentar novamente"; 413 exibe "A pergunta é grande demais…" sem reenviar; 500, 503, erro de rede e tempo esgotado (fake timers, 60 s) exibem as mensagens de data-model.md §2 com "Tentar novamente" e o código do atendimento; reenviar após o servidor voltar mostra a resposta sem redigitar; segundo envio bloqueado enquanto o primeiro está pendente; pergunta com 2001 caracteres bloqueada com "Limite de 2000 caracteres atingido."; após qualquer falha é possível enviar nova pergunta; foco volta ao campo; axe sem violações

### Implementation for User Story 2

- [ ] T041 [US2] Adicionar as ações `FALHA` e `REENVIAR` em `frontend/src/domain/conversaReducer.ts` conforme a máquina de estados de data-model.md §4
- [ ] T042 [US2] Estender `frontend/src/hooks/useConversa.ts`: resultados ≠ `ok` → `paraFalhaEnvio` → `FALHA`; `reenviar(perguntaId)` gera novo `correlationId`, despacha `REENVIAR` e repete a chamada com o mesmo texto e nome; resultado `cancelado` não gera falha
- [ ] T043 [P] [US2] Implementar `frontend/src/components/AvisosAtendimento/`: `role="note"`; para `parcial` ícone de alerta + "Resposta parcial"; para `erro` ícone de erro + "Não foi possível atender completamente"; lista os avisos; nada para `sucesso` sem avisos
- [ ] T044 [P] [US2] Implementar `frontend/src/components/FalhaEnvio/`: texto da falha, "Código do atendimento: {correlationId}" em letra pequena e botão "Tentar novamente" apenas se `podeReenviar`
- [ ] T045 [US2] Integrar `AvisosAtendimento` e o destaque de borda por status (texto + ícone, não só cor) em `frontend/src/components/MensagemResposta/MensagemResposta.tsx`
- [ ] T046 [US2] Estender `frontend/src/components/MensagemUsuario/MensagemUsuario.tsx` com o estado `falhou` ("Não enviada" + `FalhaEnvio` com a ação de reenviar)
- [ ] T047 [US2] Estender `frontend/src/components/CampoPergunta/CampoPergunta.tsx`: contador em destaque de erro acima de 2000 caracteres com a mensagem "Limite de 2000 caracteres atingido." e envio bloqueado; ligar o reenvio no `frontend/src/App.tsx`

**Checkpoint**: US1 e US2 funcionam; todas as falhas levam a um chat utilizável.

---

## Phase 5: User Story 3 - Gerenciar a conversa (Priority: P3)

**Goal**: nova conversa, troca de nome, detalhes do atendimento e cópia da resposta.

**Independent Test**: com duas respostas na conversa, abrir detalhes, copiar, trocar o nome e iniciar nova conversa (quickstart F11–F13).

### Tests for User Story 3 ⚠️

- [ ] T048 [P] [US3] Testes unitários em `frontend/tests/unit/conversaReducer.test.ts`: `NOVA_CONVERSA` esvazia `mensagens`; resposta que chega depois da nova conversa é ignorada
- [ ] T049 [P] [US3] Teste de integração em `frontend/tests/components/gestao-conversa.test.tsx` (App + MSW): "Nova conversa" abre "Iniciar nova conversa?", "Cancelar" mantém o histórico, "Limpar conversa" o esvazia e mantém o nome; nova conversa durante envio cancela a requisição; trocar o nome para "Ana" envia `nome_usuario: "Ana"` nas próximas perguntas e não altera as mensagens antigas; "Detalhes do atendimento" mostra "Categoria", "Código do atendimento" e "Tempo de resposta" ("4,2 s" para `duracao_ms: 4210`); "Copiar resposta" chama `navigator.clipboard.writeText` (mock) com o texto e anuncia "Resposta copiada"; axe sem violações

### Implementation for User Story 3

- [ ] T050 [US3] Adicionar a ação `NOVA_CONVERSA` em `frontend/src/domain/conversaReducer.ts` e `novaConversa()` em `frontend/src/hooks/useConversa.ts` (aborta a requisição pendente antes de limpar)
- [ ] T051 [P] [US3] Implementar `frontend/src/components/DialogoNovaConversa/`: `<dialog>` "Iniciar nova conversa?" com "Limpar conversa" e "Cancelar"; Esc cancela; retorno de foco ao botão de origem
- [ ] T052 [P] [US3] Implementar `frontend/src/components/DetalhesAtendimento/`: `<details>` com `role="group"` "Detalhes do atendimento" listando categorias (rótulos pt-BR), "Código do atendimento" e "Tempo de resposta" em segundos com 1 casa decimal e vírgula
- [ ] T053 [P] [US3] Implementar `frontend/src/components/BotaoCopiar/`: botão "Copiar resposta" com `navigator.clipboard.writeText`, confirmação "Resposta copiada" em `role="status"` por 2 s e falha silenciosa com mensagem "Não foi possível copiar"
- [ ] T054 [US3] Integrar `DetalhesAtendimento` e `BotaoCopiar` em `frontend/src/components/MensagemResposta/MensagemResposta.tsx`
- [ ] T055 [US3] Estender `frontend/src/components/CabecalhoChat/CabecalhoChat.tsx` com o botão "Alterar nome" (abre `DialogoNome` em modo edição, Esc fecha, botão "Salvar") e o botão "Nova conversa" (abre `DialogoNovaConversa`); ligar ambos em `frontend/src/App.tsx`

**Checkpoint**: US1–US3 funcionam.

---

## Phase 6: User Story 4 - Ver a disponibilidade do atendimento (Priority: P3)

**Goal**: indicador de disponibilidade (disponível, limitado, indisponível) baseado no `/health` do orquestrador.

**Independent Test**: com MSW (ou compose), `/health` `ok` → "Disponível"; `degradado` → "Limitado" com o especialista fora; falha → "Indisponível", e o envio continua permitido (quickstart F6, F8).

### Tests for User Story 4 ⚠️

- [ ] T056 [P] [US4] Testes unitários em `frontend/tests/unit/disponibilidade.test.ts`: `status=ok` → `disponivel`; `status=degradado` → `limitado` com os ids de `dependencias` = `indisponivel`; erro HTTP, rede, tempo esgotado e corpo inválido → `indisponivel`; nomes amigáveis ("Segurança", "Comercial", fallback para o id)
- [ ] T057 [P] [US4] Testes do hook em `frontend/tests/unit/useDisponibilidade.test.tsx` (fake timers + MSW): consulta ao montar, a cada **30 s** com a aba visível, pausa com `document.visibilityState = "hidden"` e consulta ao voltar; `atualizar()` força nova consulta; tempo limite de **5 s**
- [ ] T058 [P] [US4] Teste de integração em `frontend/tests/components/disponibilidade.test.tsx` (App + MSW): indicador mostra "Verificando…", depois "Disponível"; com `degradado` mostra "Limitado: Comercial fora do ar"; com erro mostra "Indisponível" e o envio de perguntas continua habilitado; após uma resposta de atendimento o `/health` é consultado de novo; axe sem violações

### Implementation for User Story 4

- [ ] T059 [P] [US4] Implementar `frontend/src/domain/disponibilidade.ts` (`paraDisponibilidade(resultadoSaude)`) conforme data-model.md §3 e contracts/orchestrator-consumption.md §2
- [ ] T060 [US4] Implementar `frontend/src/hooks/useDisponibilidade.ts`: estado inicial `verificando`; consulta ao montar e a cada 30 s; pausa/retoma por `visibilitychange`; `atualizar()`; cancela requisições ao desmontar
- [ ] T061 [P] [US4] Implementar `frontend/src/components/IndicadorDisponibilidade/`: `role="status"` com rótulo "Disponibilidade do atendimento", ponto colorido + texto ("Verificando…", "Disponível", "Limitado: {especialistas} fora do ar", "Indisponível")
- [ ] T062 [US4] Integrar o indicador em `frontend/src/components/CabecalhoChat/CabecalhoChat.tsx` e, em `frontend/src/App.tsx`, chamar `atualizar()` da disponibilidade no callback `aoReceberResposta` de `useConversa`

**Checkpoint**: US1–US4 funcionam com `npm run dev`.

---

## Phase 7: User Story 5 - Executar o chat junto com os agentes (Priority: P3)

**Goal**: o chat sobe com o mesmo `docker compose up` dos agentes, servido por nginx com proxy de mesma origem configurável.

**Independent Test**: `docker compose up --build -d` deixa 4 serviços `healthy`; o chat em `http://localhost:3000` responde perguntas; `/orquestrador/a2a` retorna 404; trocar `ORQUESTRADOR_URL` não exige rebuild (quickstart §2, F15, F16).

### Tests for User Story 5 ⚠️

- [ ] T063 [P] [US5] Configurar `frontend/playwright.config.ts`: `baseURL` de `CHAT_URL` (padrão `http://localhost:3000`), projeto Chromium, projetos de viewport **360×740** e **1920×1080**, relatório em `playwright-report/`, sem `webServer` (usa o compose no ar)
- [ ] T064 [P] [US5] Testes E2E em `frontend/e2e/chat.spec.ts` contra o compose com `LLM_MODE=fake`: `GET /healthz` 200; `GET /orquestrador/health` 200 com `HealthStatus`; `GET /orquestrador/a2a` e `/orquestrador/docs` retornam 404; cabeçalhos `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options` presentes; fluxo F1–F5 (nome, perguntas de suporte/segurança/comercial/multidomínio com os selos corretos); F10 (texto `<script>` literal, nenhum `dialog` do navegador); navegação só por teclado; `AxeBuilder` sem violações A/AA nos dois viewports e sem rolagem horizontal em 360 px

### Implementation for User Story 5

- [ ] T065 [P] [US5] Criar `frontend/nginx/default.conf.template` conforme contracts/frontend-server.md: `listen 8080`; SPA com fallback para `index.html` (`Cache-Control: no-cache`); `/assets/` com cache imutável de 1 ano; `location = /healthz` → `200 ok`; `location ~ ^/orquestrador/(api/v1/atendimentos|health)$` com `proxy_pass ${ORQUESTRADOR_URL}/$1` (repassando `X-Correlation-ID`), `proxy_connect_timeout 5s`, `proxy_read_timeout 65s`; qualquer outro `/orquestrador/` → 404; `client_max_body_size 32k`; cabeçalhos `Content-Security-Policy` (valor exato do contrato), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` com `always`
- [ ] T066 [P] [US5] Criar `frontend/Dockerfile` multi-stage: `node:24-alpine` (`npm ci`, `npm run build`) → `nginxinc/nginx-unprivileged:stable-alpine` copiando `dist/` para `/usr/share/nginx/html` e o template para `/etc/nginx/templates/default.conf.template`; `ENV ORQUESTRADOR_URL=http://orquestrador:8000`; `EXPOSE 8080`; `HEALTHCHECK` com `wget -qO- http://127.0.0.1:8080/healthz`; e `frontend/.dockerignore` (`node_modules`, `dist`, `tests`, `e2e`, `playwright-report`, `test-results`)
- [ ] T067 [US5] Adicionar o serviço `frontend` ao `docker-compose.yml` conforme contracts/frontend-server.md (`build.context: ./frontend`, `image: multiagentes/frontend:1.0.0`, `ORQUESTRADOR_URL: http://orquestrador:8000`, porta `${FRONTEND_HOST_PORT:-3000}:8080`, `depends_on.orquestrador.condition: service_healthy`, `healthcheck`, rede `agentes-net`, `restart: unless-stopped`, **sem** `env_file`), sem alterar os 3 agentes
- [ ] T068 [P] [US5] Atualizar `Makefile` e `scripts/check.ps1`: `check` inclui `npm ci`, `npm run lint`, `npm run format:check`, `npm run typecheck` e `npm test` em `frontend/`; novo alvo `e2e-front` (`npm run test:e2e` em `frontend/`)
- [ ] T069 [P] [US5] Atualizar `README.md`: seção do chat (o que é, endereço `http://localhost:3000`, diagrama atualizado com o serviço `frontend`), variáveis `ORQUESTRADOR_URL`, `FRONTEND_HOST_PORT`, `VITE_ORQUESTRADOR_PROXY`, desenvolvimento com `npm run dev`, testes do frontend e troubleshooting (porta ocupada, orquestrador indisponível)

**Checkpoint**: quickstart §2–§4 executável do início ao fim.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T070 [P] Verificar o tamanho do bundle após `npm run build` em `frontend/` (JS inicial **≤ 200 KB gzip**, plan.md) e registrar o valor em `specs/002-frontend-chat-atendimento/quickstart.md` §6
- [ ] T071 [P] Verificar ausência de segredos e de chamadas diretas aos especialistas: `grep` em `frontend/src` e `frontend/dist` por `OPENAI`, `sk-`, `:8001`, `:8002`, `/a2a` (nenhuma ocorrência); confirmar que o serviço `frontend` do `docker-compose.yml` não recebe `.env`
- [ ] T072 Rodar todos os quality gates (`make check` ou `./scripts/check.ps1`: agentes + frontend) e `npm run test:e2e` com o compose em `LLM_MODE=fake`; corrigir pendências em `frontend/`
- [ ] T073 Executar manualmente o quickstart F1–F16 com a OpenAI real e registrar data, ambiente e resultados em `specs/002-frontend-chat-atendimento/quickstart.md` §6 ("Resultados da validação")

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Fase 1)** → **Foundational (Fase 2)** → histórias. T001 (emenda da constituição) deve ser concluída antes de qualquer código.
- **US1 (Fase 3)**: depende só da Fase 2. **MVP.**
- **US2 (Fase 4)**: depende de US1 (estende `conversaReducer.ts`, `useConversa.ts`, `MensagemResposta`, `MensagemUsuario`, `CampoPergunta`).
- **US3 (Fase 5)**: depende de US1; independente de US2 (arquivos compartilhados exigem execução sequencial com US2 se feitas juntas).
- **US4 (Fase 6)**: depende só de US1 (cabeçalho e `App.tsx`); independente de US2 e US3.
- **US5 (Fase 7)**: T065–T069 dependem só da Fase 1 e podem começar cedo; o E2E (T064) depende de US1 (e cobre US2–US4 quando prontas).
- **Polish (Fase 8)**: depende das histórias desejadas concluídas.

```mermaid
flowchart LR
    S[Fase 1 Setup<br/>+ emenda 1.1.0] --> F[Fase 2 Foundational]
    F --> US1[US1 Chat + agente que respondeu]
    US1 --> US2[US2 Falhas e status]
    US1 --> US3[US3 Gerenciar conversa]
    US1 --> US4[US4 Disponibilidade]
    S --> US5I[US5 nginx/Docker/compose/README]
    US1 --> US5T[US5 E2E]
    US5I --> US5T
    US2 --> P[Fase 8 Polish]
    US3 --> P
    US4 --> P
    US5T --> P
```

### Within Each User Story

- Testes primeiro (devem falhar) → domínio (`domain/`) → hooks → componentes folha → componentes compostos → `App.tsx`.
- Tarefas sem [P] que tocam o mesmo arquivo (`conversaReducer.ts`, `useConversa.ts`, `MensagemResposta.tsx`, `CabecalhoChat.tsx`, `App.tsx`) são sequenciais.

## Parallel Opportunities

- Fase 1: T002, T006–T010 (após T003–T005).
- Fase 2: T011–T014, T016–T020 em paralelo; T015 após T012.
- Após US1: US2, US3 e US4 por pessoas diferentes, coordenando os arquivos compartilhados; US5 (T065–T069) em paralelo desde o fim da Fase 1.

### Parallel Example: User Story 1

```text
T021 conversaReducer.test.ts | T022 agentes/categorias/linkificar.test.ts | T023 fluxo-conversa.test.tsx
T024 conversaReducer.ts | T025 agentes.ts + categorias.ts | T026 useNomeUsuario.ts
T028 TextoComLinks | T029 SeloAgente | T030 ListaProximosPassos | T031 MensagemUsuario | T033 IndicadorRespondendo | T035 CampoPergunta | T036 DialogoNome
```

### Parallel Example: User Story 2

```text
T039 conversaReducer.test.ts | T040 falhas.test.tsx
T043 AvisosAtendimento | T044 FalhaEnvio
```

### Parallel Example: User Story 4

```text
T056 disponibilidade.test.ts | T057 useDisponibilidade.test.tsx | T058 disponibilidade.test.tsx
T059 disponibilidade.ts | T061 IndicadorDisponibilidade
```

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Fase 1 (incluindo a emenda 1.1.0) + Fase 2.
2. Fase 3 (US1).
3. **Parar e validar**: `npm run dev` contra o compose; quickstart F1–F5 e F14.

### Incremental Delivery

1. Setup + Foundational → contrato, cliente HTTP e estilos prontos.
2. US1 → chat que mostra quem respondeu (demo).
3. US2 → robustez a falhas e status parcial/erro.
4. US3 → gestão da conversa.
5. US4 → indicador de disponibilidade.
6. US5 → container nginx, compose único, E2E e README.
7. Polish → bundle, segredos, quality gates e validação manual.

### Parallel Team Strategy

- Dev A: Fase 2 (API e domínio) → US1 → US2.
- Dev B: estilos e ícones (T011, T017) → componentes de US1 → US3.
- Dev C: US5 (nginx, Dockerfile, compose, README) → US4 → E2E.

## Notes

- [P] = arquivos diferentes, sem dependências pendentes.
- Nenhum teste chama a OpenAI real; a validação com a OpenAI real (T073) é manual.
- Nenhum arquivo em `agents/**` é alterado por esta feature.
- Commit após cada tarefa ou grupo lógico; parar em cada checkpoint para validar a história isoladamente.
