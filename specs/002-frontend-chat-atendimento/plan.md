# Implementation Plan: Frontend de Chat para o Atendimento Multiagentes

**Branch**: `002-frontend-chat-atendimento` | **Date**: 2026-12-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-frontend-chat-atendimento/spec.md`

## Summary

Criar uma SPA **React + TypeScript** (Vite) com interface de chat em pt-BR que envia perguntas ao **Agente Orquestrador** (spec 001) e exibe cada resposta com o texto, **o(s) agente(s) que responderam** (selo com ícone, rótulo e nome), próximos passos, status (`sucesso`/`parcial`/`erro`) e avisos. O chat também mostra a disponibilidade do atendimento, trata falhas com reenvio e permite gerenciar a conversa.

Abordagem técnica: o chat é servido por **nginx** em um 4º container (não é um agente) que também atua como **proxy reverso de mesma origem** para o orquestrador (`/orquestrador/*`). Isso dispensa CORS e **não exige alteração nos agentes**. As respostas da API são validadas em tempo de execução com **Zod**; o estado da conversa é um **reducer** puro; os testes usam Vitest, Testing Library, MSW, axe e Playwright, sem chamar a OpenAI real.

## Technical Context

**Language/Version**: TypeScript (modo `strict`) sobre Node.js 24 LTS (build/dev); código executado no navegador.

**Primary Dependencies**: React, React DOM, Vite (+ plugin React), Zod. Imagem de produção: `nginxinc/nginx-unprivileged:stable-alpine`. Versões estáveis mais recentes no momento da implementação, fixadas no `package-lock.json`.

**Storage**: nenhum no servidor. No navegador: `localStorage` apenas para o nome do usuário; histórico só em memória.

**Testing**: Vitest + @testing-library/react + @testing-library/user-event + MSW (componentes/integração), vitest-axe (acessibilidade de componentes), Playwright + @axe-core/playwright (E2E contra o `docker compose` com `LLM_MODE=fake`).

**Target Platform**: navegadores modernos (últimas 2 versões de Chrome, Edge, Firefox e Safari), desktop e celular (≥ 360 px).

**Project Type**: aplicação web (SPA) consumindo o serviço existente; novo diretório `frontend/` no monorepo.

**Performance Goals**: pergunta visível e indicador "respondendo" em < 0,5 s após o envio (SC-003); sobrecarga do chat < 1 s no p95 (SC-004); bundle JS inicial ≤ 200 KB gzip.

**Constraints**: tempo limite de 60 s por pergunta; uma pergunta em andamento por vez; conteúdo do LLM exibido só como texto (sem HTML); WCAG 2.1 AA; sem segredos no frontend; nenhuma alteração de contrato nos agentes.

**Scale/Scope**: 1 tela, ~16 componentes, 3 hooks, 1 reducer, 2 endpoints consumidos; uso de demonstração (dezenas de usuários simultâneos no máximo).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constituição **1.0.0**. O chat é um cliente externo do sistema, não um agente.

| Princípio / regra | Avaliação | Situação |
|---|---|---|
| I. Exatamente 3 agentes; orquestrador como único ponto de entrada | O frontend não é agente; chama **apenas** o orquestrador (o proxy bloqueia qualquer outro caminho, inclusive `/a2a`) | ✅ |
| II. API REST com OpenAPI/Swagger (agentes em Python) | Nenhuma API nova; o chat consome o contrato OpenAPI existente e valida as respostas contra ele | ✅ |
| III. A2A entre agentes | Não afetado; o chat não fala A2A | ✅ |
| IV. OpenAI encapsulada, chave só em variável de ambiente | O frontend não acessa a OpenAI nem recebe o `.env` | ✅ |
| V. Testes de contrato e integração, sem OpenAI real | Teste de contrato contra o OpenAPI da spec 001; integração com MSW; E2E com `LLM_MODE=fake` | ✅ |
| VI. Observabilidade e correlação | O chat gera e envia `X-Correlation-ID` por pergunta e o exibe ao usuário, ligando a tela aos logs dos 3 agentes | ✅ |
| VII. Segurança, configuração, YAGNI | Saída do LLM tratada como texto; CSP restritiva; validação de entrada; configuração por variável de ambiente; sem biblioteca de estado, de UI ou cliente HTTP extra | ✅ |
| Restrições técnicas e quality gates (redigidos só para Python) | A constituição não prevê um frontend. Proposta: **emenda MINOR 1.1.0** adicionando a seção "Clientes (Frontend)" com stack e quality gates (lint, tipos, testes, acessibilidade). Primeira tarefa do `tasks.md` (research R14) | ⚠️ condicionado à emenda |
| Fluxo Spec Kit e README atualizado | spec → plan → tasks → implementação; README e `quickstart.md` atualizados na implementação | ✅ |

**Resultado (pré-pesquisa)**: aprovado, com a emenda da constituição como pré-requisito da implementação.

**Reavaliação pós-design (Fase 1)**: o design (proxy de mesma origem, sem mudança nos agentes, Zod, reducer, nginx não-root) não introduz violações. O 4º container é justificado em Complexity Tracking. Resultado mantido: **aprovado, condicionado à emenda 1.1.0**.

## Project Structure

### Documentation (this feature)

```text
specs/002-frontend-chat-atendimento/
├── plan.md                         # este arquivo
├── research.md                     # Fase 0: decisões R1–R14
├── data-model.md                   # Fase 1: modelos de API e de domínio, máquina de estados
├── quickstart.md                   # Fase 1: execução e cenários F1–F16
├── contracts/
│   ├── orchestrator-consumption.md # como o chat consome a API do orquestrador
│   ├── frontend-server.md          # rotas, proxy, cabeçalhos, configuração e serviço no compose
│   └── ui-contract.md              # tela, componentes, estados, textos e acessibilidade
├── checklists/requirements.md      # checklist da spec
└── tasks.md                        # Fase 2 (/speckit-tasks, ainda não criado)
```

### Source Code (repository root)

```text
frontend/                               # NOVO: SPA React (4º container, não é agente)
├── package.json / package-lock.json
├── index.html
├── vite.config.ts                      # plugin React, proxy /orquestrador em dev, config do Vitest
├── tsconfig.json                       # strict
├── eslint.config.js / .prettierrc
├── playwright.config.ts
├── Dockerfile                          # node:24-alpine (build) → nginx-unprivileged (8080)
├── nginx/
│   └── default.conf.template           # SPA, /healthz, proxy /orquestrador → ${ORQUESTRADOR_URL}, CSP
├── public/
│   └── favicon.svg
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── api/
│   │   ├── esquemas.ts                 # Zod: RespostaAtendimento, HealthStatus, ErrorResponse
│   │   ├── clienteOrquestrador.ts      # enviarPergunta / consultarSaude → ResultadoChamada
│   │   └── erros.ts                    # ResultadoChamada → FalhaEnvio (mensagens pt-BR)
│   ├── domain/
│   │   ├── tipos.ts                    # Mensagem, MensagemUsuario, MensagemResposta, FalhaEnvio…
│   │   ├── conversaReducer.ts          # ações ENVIAR/RESPOSTA_RECEBIDA/FALHA/REENVIAR/NOVA_CONVERSA
│   │   ├── agentes.ts                  # tipo de agente → rótulo, ícone, tema
│   │   ├── categorias.ts               # rótulos pt-BR
│   │   ├── disponibilidade.ts          # HealthStatus → Disponibilidade
│   │   └── validacao.ts                # regras de nome e pergunta
│   ├── hooks/
│   │   ├── useConversa.ts              # reducer + envio/reenvio/cancelamento
│   │   ├── useDisponibilidade.ts       # polling 30 s com pausa em aba oculta
│   │   └── useNomeUsuario.ts           # estado + localStorage
│   ├── components/
│   │   ├── CabecalhoChat/  IndicadorDisponibilidade/  DialogoNome/  DialogoNovaConversa/
│   │   ├── ListaMensagens/  MensagemUsuario/  MensagemResposta/  SeloAgente/
│   │   ├── ListaProximosPassos/  AvisosAtendimento/  DetalhesAtendimento/  BotaoCopiar/
│   │   ├── TextoComLinks/  IndicadorRespondendo/  FalhaEnvio/  CampoPergunta/
│   │   └── icones/                     # SVGs próprios (balão, escudo, maleta, robô, status)
│   └── styles/
│       ├── tokens.css                  # cores (contraste AA), espaçamentos, tipografia
│       └── global.css
├── tests/
│   ├── setup.ts                        # Testing Library, vitest-axe, servidor MSW
│   ├── mocks/                          # handlers MSW e fixtures (exemplos do contrato 001)
│   ├── unit/                           # reducer, validação, agentes, disponibilidade, erros, cliente, linkificar
│   ├── components/                     # fluxos US1–US4 com MSW + axe
│   └── contract/                       # exemplos do orchestrator-openapi.yaml × esquemas Zod
└── e2e/                                # Playwright contra o compose (LLM_MODE=fake)

docker-compose.yml                      # ALTERADO: + serviço frontend (3000:8080)
Makefile / scripts/check.ps1            # ALTERADOS: lint/typecheck/test do frontend; e2e do chat
README.md                               # ALTERADO: chat, porta, configuração e testes
.specify/memory/constitution.md         # ALTERADO: emenda 1.1.0 (seção Clientes/Frontend)
agents/**                               # SEM ALTERAÇÃO
```

**Structure Decision**: monorepo com o novo diretório `frontend/` ao lado de `agents/` e `tests_e2e/`. O frontend tem seu próprio toolchain (npm) e Dockerfile e se integra ao `docker-compose.yml` existente como 4º serviço. Os pacotes Python e os contratos da spec 001 não mudam.

### Arquitetura

```mermaid
flowchart LR
    U[Usuário<br/>navegador] -->|HTTP :3000| N[frontend<br/>nginx + SPA React]
    N -->|/orquestrador/api/v1/atendimentos<br/>/orquestrador/health| O[orquestrador :8000]
    O -->|A2A| S[especialista-seguranca :8001]
    O -->|A2A| C[especialista-comercial :8002]
    O --> AI[(OpenAI)]
    S --> AI
    C --> AI
```

Fluxo de uma pergunta:

1. `CampoPergunta` valida o texto → `useConversa.enviar()` gera `id` e `correlationId` e despacha `ENVIAR` (pergunta e "respondendo" aparecem na hora).
2. `clienteOrquestrador.enviarPergunta()` faz `POST /orquestrador/api/v1/atendimentos` com `X-Correlation-ID` e tempo limite de 60 s.
3. O nginx encaminha ao orquestrador, que responde diretamente ou delega via A2A.
4. A resposta é validada (Zod) → `RESPOSTA_RECEBIDA` (com selos dos agentes) ou `FALHA` (mensagem amigável + reenviar).
5. `useDisponibilidade` atualiza o indicador; o foco volta ao campo de pergunta.

## Complexity Tracking

| Item | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| 4º container (`frontend`, nginx) | Servir a SPA e fazer proxy de mesma origem para o orquestrador, com endereço configurável em tempo de execução | Servir pelo FastAPI do orquestrador acopla UI ao agente (Princípio I); chamar o orquestrador direto exigiria CORS e alteração da spec 001 |
| Toolchain Node/npm no repositório Python | Exigência da spec (React) | Não há alternativa sem Node para build de React |
| Zod (dependência de runtime) | Validar respostas externas e detectar divergência de contrato (Princípio VII) | Tipos estáticos sozinhos não protegem contra respostas inesperadas; validação manual é verbosa |
