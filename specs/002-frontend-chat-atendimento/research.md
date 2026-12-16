# Research: Frontend de Chat para o Atendimento Multiagentes

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-12-14

Cada item registra a decisão, o motivo e as alternativas avaliadas. Não há itens "NEEDS CLARIFICATION" em aberto.

---

## R1. Base do projeto React

- **Decision**: React + **TypeScript** (modo `strict`) com **Vite** como servidor de desenvolvimento e empacotador. Node.js **24 LTS** e **npm** (com `package-lock.json` versionado). Versões: a estável mais recente de cada pacote no momento da implementação, fixadas no lockfile (`npm ci` em todos os ambientes).
- **Rationale**: React é exigência da spec. Vite é o padrão atual para SPAs React (início rápido, build otimizado, proxy de desenvolvimento nativo). TypeScript dá tipagem equivalente ao "type hints obrigatórios" da constituição. Node 24 já está instalado na máquina de desenvolvimento.
- **Alternatives considered**: Create React App (descontinuado); Next.js (SSR e rotas de servidor desnecessários para uma SPA de uma tela; adicionaria um servidor Node em produção); pnpm/yarn (sem ganho relevante para um único pacote, e o npm já está disponível).

## R2. Integração com o orquestrador: mesma origem via proxy reverso

- **Decision**: o navegador **nunca chama o orquestrador diretamente**. O chat faz chamadas relativas para o prefixo `/orquestrador/` na **mesma origem** em que é servido:
  - em produção (container), o **nginx** que serve os arquivos estáticos encaminha `/orquestrador/*` para `ORQUESTRADOR_URL` (ex.: `http://orquestrador:8000`);
  - em desenvolvimento, o **proxy do Vite** faz o mesmo papel.

  Com isso **não é preciso habilitar CORS no orquestrador** e nenhum código da spec 001 é alterado. O FR-027 ("o orquestrador MUST aceitar chamadas vindas do endereço do chat") fica atendido porque as chamadas chegam pela mesma origem.
- **Rationale**: elimina a superfície de CORS (nada de liberar origens no orquestrador), mantém o orquestrador intocado (menor risco para a spec 001) e resolve a configuração em tempo de execução (R3). O cabeçalho `X-Correlation-ID` fica legível sem `Access-Control-Expose-Headers`.
- **Alternatives considered**: CORS no orquestrador com `CORS_ALLOWED_ORIGINS` (exigiria alterar e testar a spec 001, expor cabeçalhos e manter uma lista de origens); servir o chat pelo próprio FastAPI do orquestrador (acopla frontend ao agente e mistura responsabilidades, contra o Princípio I).
- **Consequência para a spec**: a premissa "a única mudança esperada no orquestrador é aceitar chamadas do endereço do chat" passa a ser "nenhuma mudança no orquestrador". Recomenda-se ajustar o texto do FR-027 na spec (via `/speckit-clarify` ou edição direta) para "o chat MUST alcançar o orquestrador pela mesma origem, sem exigir liberação de CORS".

## R3. Configuração do endereço do orquestrador sem alterar código (FR-025)

- **Decision**: o endereço do orquestrador é a variável de ambiente **`ORQUESTRADOR_URL`** do container do frontend, aplicada na inicialização pelo mecanismo de *templates* da imagem oficial do nginx (`/etc/nginx/templates/*.template` → `envsubst`). O bundle JavaScript usa só o caminho relativo `/orquestrador`, então **a mesma imagem** funciona com qualquer endereço. Em desenvolvimento, `VITE_ORQUESTRADOR_PROXY` (padrão `http://localhost:18000`) define o destino do proxy do Vite.
- **Rationale**: variáveis `VITE_*` são resolvidas no build; trocar o endereço exigiria reconstruir a imagem. O template do nginx dá configuração em tempo de execução sem script próprio.
- **Alternatives considered**: `config.json` gerado no start e lido pelo app (mais código e uma requisição extra no boot); variável de build (exige rebuild para cada ambiente).

## R4. Servidor do frontend em produção

- **Decision**: build multi-stage: estágio `node:24-alpine` roda `npm ci` e `npm run build`; estágio final **`nginxinc/nginx-unprivileged:stable-alpine`** (usuário não-root, porta 8080) serve `dist/`. O nginx:
  - responde `GET /healthz` com 200 (healthcheck do container, sem depender do orquestrador);
  - encaminha `/orquestrador/` com `proxy_read_timeout 65s` (maior que o limite de 60 s do chat, para que quem expira primeiro seja o chat, com mensagem amigável);
  - limita o corpo a 32 KB (o orquestrador já recusa acima de 16 KB);
  - envia cabeçalhos de segurança: `Content-Security-Policy` restritiva (`default-src 'self'`; sem scripts inline), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`;
  - aplica cache longo nos arquivos com hash e `no-cache` no `index.html`.
- **Rationale**: imagem pequena, sem runtime Node em produção, não-root (paralelo ao Dockerfile dos agentes) e proxy embutido.
- **Alternatives considered**: `vite preview` ou `serve` em Node (não indicado para produção e sem proxy robusto); Caddy (equivalente, mas o nginx é mais conhecido e já tem templates com envsubst).

## R5. Estado da aplicação

- **Decision**: estado local com **`useReducer`** para a conversa (ações tipadas, transições puras e testáveis) e hooks próprios (`useConversa`, `useDisponibilidade`, `useNomeUsuario`). Sem biblioteca de estado global e sem roteador (uma única tela).
- **Rationale**: há uma tela e um fluxo; um reducer puro cobre as transições da mensagem (enviando → respondida | falhou → reenviando) e é testável sem DOM.
- **Alternatives considered**: Redux Toolkit/Zustand (desnecessários para uma tela); TanStack Query (útil para cache de leituras, mas o fluxo principal é uma mutação sequencial com estado de conversa próprio; para o polling de saúde um hook com `setInterval` basta).

## R6. Cliente HTTP, tempo limite e correlação

- **Decision**: `fetch` nativo encapsulado em `api/clienteOrquestrador.ts`:
  - `AbortController` com tempo limite de **60 s** por pergunta (FR-014) e de **5 s** para a saúde;
  - o chat **gera o `X-Correlation-ID`** (`crypto.randomUUID()`) de cada pergunta e o envia no cabeçalho. Assim o id existe mesmo quando a resposta não chega (falha de rede ou tempo esgotado) e pode ser exibido para suporte (FR-015). O orquestrador já reutiliza ids válidos recebidos;
  - todo resultado é normalizado em um tipo discriminado `ResultadoChamada` (`ok` | `erroHttp` | `erroRede` | `tempoEsgotado` | `respostaInvalida`), e a interface nunca recebe exceções.
- **Rationale**: sem dependência extra; o limite de tempo e o tratamento de erros ficam explícitos e testáveis.
- **Alternatives considered**: axios (dependência desnecessária); deixar o servidor gerar o id (o id se perde quando a resposta não chega).

## R7. Validação das respostas em tempo de execução

- **Decision**: esquemas **Zod** espelhando `RespostaAtendimento`, `HealthStatus` e `ErrorResponse` do contrato da spec 001; os tipos TypeScript são inferidos dos esquemas. Respostas que não passam na validação viram `respostaInvalida` (mensagem amigável e registro no console com o correlation id). Enums desconhecidos (ex.: um novo `tipo` de agente) **não quebram** a validação: o `tipo` aceita qualquer texto e o mapeamento visual usa um estilo genérico (edge case da spec).
- **Rationale**: o frontend trata dados externos como não confiáveis (Princípio VII) e detecta divergências de contrato cedo. Um teste de contrato valida os exemplos do `orchestrator-openapi.yaml` da spec 001 contra esses esquemas.
- **Alternatives considered**: tipos gerados do OpenAPI (`openapi-typescript`) sem validação em tempo de execução (não protege contra respostas inesperadas); validação manual (verbosa e propensa a erro).

## R8. Exibição segura do conteúdo

- **Decision**: todo texto recebido é renderizado como **texto React** (escapado por padrão), com `white-space: pre-wrap` para preservar quebras de linha. É proibido usar `dangerouslySetInnerHTML` (regra de lint). URLs `http(s)://` no texto viram links por uma função própria `linkificar` (sem regex sobre HTML; gera nós React), com `target="_blank"` e `rel="noopener noreferrer"`. Markdown **não** é interpretado nesta versão.
- **Rationale**: atende FR-012 e o edge case de conteúdo malicioso; a CSP do R4 é a segunda barreira.
- **Alternatives considered**: `react-markdown` com HTML desativado (melhora a formatação, mas adiciona dependência e superfície; pode entrar depois se as respostas do LLM vierem com Markdown com frequência; nesse caso, a alternativa mais simples é instruir os prompts a responder em texto puro).

## R9. Estilos, identidade visual dos agentes e acessibilidade

- **Decision**: **CSS Modules** + variáveis CSS (tokens de cor, espaçamento e tipografia) em `styles/tokens.css`, sem biblioteca de componentes. Cada tipo de agente tem **cor, ícone e rótulo de texto** (nunca só a cor):

  | Tipo | Rótulo | Ícone (SVG inline próprio) | Cor base |
  |---|---|---|---|
  | `orquestrador` | Orquestrador | balão de conversa | azul-índigo |
  | `especialista_seguranca` | Segurança | escudo | verde-azulado |
  | `especialista_comercial` | Comercial | maleta | âmbar escuro |
  | desconhecido | nome recebido | robô genérico | cinza |

  As cores finais são validadas para contraste AA (≥ 4,5:1 para texto). Acessibilidade: a lista de mensagens usa `role="log"` com `aria-live="polite"`; o indicador "respondendo" tem `role="status"`; os diálogos (nome e nova conversa) usam o `<dialog>` nativo com foco preso e retorno de foco; o foco é visível em todos os controles; o layout é fluido a partir de 360 px.
- **Rationale**: poucos componentes, controle total de contraste e acessibilidade, sem peso de biblioteca (YAGNI).
- **Alternatives considered**: Tailwind (exige configuração e convenções novas para poucos componentes); MUI/Chakra (bundle grande e estilo genérico).

## R10. Persistência no navegador

- **Decision**: apenas o nome do usuário é salvo em `localStorage` (chave `technova.chat.nomeUsuario`). O histórico fica só em memória (perdido ao recarregar, conforme a spec). Falhas de acesso ao `localStorage` (modo privado, bloqueio) são ignoradas: o nome volta a ser pedido.
- **Rationale**: segue as Assumptions da spec; não há dado sensível além do nome.
- **Alternatives considered**: `sessionStorage` para o histórico (fora do escopo da spec).

## R11. Indicador de disponibilidade

- **Decision**: `useDisponibilidade` consulta `GET /orquestrador/health` ao abrir e a cada **30 s**, pausando enquanto a aba está oculta (`visibilitychange`) e consultando de novo ao voltar. Mapeamento: `status=ok` → **disponível**; `status=degradado` → **limitado** (lista os especialistas com `indisponivel`); falha, tempo esgotado ou resposta inválida → **indisponível**. Após uma resposta de atendimento, o indicador é atualizado de imediato (o `/health` do orquestrador reflete o último estado conhecido e se corrige depois de uma chamada real).
- **Rationale**: cumpre FR-021 sem carga desnecessária. A atualização após cada atendimento contorna o estado em cache do `/health` observado na spec 001.
- **Alternatives considered**: consultar os especialistas diretamente (viola o ponto de entrada único do Princípio I).

## R12. Estratégia de testes

- **Decision**:
  - **Unitários** (Vitest): reducer da conversa, validações de entrada, mapeamento de agentes, linkificação, mapeamento de erros e de saúde, cliente HTTP (tempo limite, normalização de erros).
  - **Componentes/integração** (Vitest + Testing Library + `user-event` + **MSW** simulando o orquestrador): fluxos das US1–US4, incluindo sucesso, parcial, erro, 422, 413, 500, falha de rede e tempo esgotado.
  - **Contrato** (Vitest): exemplos e esquemas do `specs/001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml` validados contra os esquemas Zod.
  - **Acessibilidade**: `vitest-axe` nos componentes e `@axe-core/playwright` no E2E (360 px e 1920 px).
  - **E2E** (Playwright, Chromium) contra o `docker compose` com `LLM_MODE=fake`: fluxo completo, identificação dos agentes, falha com especialista parado e smoke do proxy.
  - Nenhum teste chama a OpenAI real (Princípio V).
- **Rationale**: pirâmide de testes equivalente à usada nos agentes; MSW testa a camada de rede real do app sem servidor.
- **Alternatives considered**: Jest (mais lento e com configuração extra para ESM/Vite); Cypress (mais pesado; Playwright cobre múltiplos tamanhos de tela e axe com facilidade).

## R13. Qualidade de código

- **Decision**: ESLint (flat config) com `typescript-eslint` (strict), `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y` e regra que proíbe `dangerouslySetInnerHTML`; Prettier para formatação; `tsc --noEmit` como verificação de tipos. Scripts `npm run lint`, `format:check`, `typecheck`, `test`, `test:e2e` integrados ao `Makefile` e ao `scripts/check.ps1`.
- **Rationale**: equivalente ao conjunto ruff + mypy + pytest dos agentes, cumprindo os quality gates da constituição.
- **Alternatives considered**: Biome (lint + formatação em uma ferramenta, mas sem cobertura equivalente ao `jsx-a11y`).

## R14. Constituição

- **Decision**: o chat **não é um agente** e não altera a regra de "exatamente 3 agentes" nem o protocolo A2A. Mas a constituição 1.0.0 trata só de serviços Python ("Restrições Técnicas e Stack" e quality gates). Antes da implementação, aplicar uma **emenda MINOR (1.1.0)** via `/speckit-constitution` que acrescente uma seção "Clientes (Frontend)" com: stack React + TypeScript, consumo exclusivo do orquestrador (nunca dos especialistas), conteúdo de LLM exibido só como texto, testes sem a OpenAI real e quality gates do frontend (lint, tipos, testes, acessibilidade). A emenda será a primeira tarefa do `tasks.md`.
- **Rationale**: a governança exige que desvios e expansões sejam formalizados na constituição; a emenda é aditiva (não redefine princípios), portanto MINOR.
- **Alternatives considered**: registrar só em Complexity Tracking (deixaria a constituição desatualizada em relação ao repositório).
