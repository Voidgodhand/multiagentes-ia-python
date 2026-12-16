# Data Model: Frontend de Chat para o Atendimento Multiagentes

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Research**: [research.md](./research.md)

O frontend não tem banco de dados. Os modelos abaixo existem **no navegador** e se dividem em:

1. **Modelos de API**: espelham o contrato do orquestrador (spec 001) e são validados em tempo de execução (Zod, ver R7). Ficam em `frontend/src/api/esquemas.ts`.
2. **Modelos de domínio da interface**: estado da conversa e da disponibilidade. Ficam em `frontend/src/domain/`.

Os nomes seguem o português usado nos agentes; os campos vindos da API mantêm o `snake_case` do contrato.

---

## 1. Modelos de API (contrato da spec 001)

Fonte da verdade: [`specs/001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml`](../001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml).

### SolicitacaoAtendimento (enviado)

| Campo | Tipo | Regras aplicadas no chat antes de enviar |
|---|---|---|
| `nome_usuario` | string | `trim`; 1–100 caracteres; sem caracteres de controle |
| `pergunta` | string | `trim`; 1–2000 caracteres; sem caracteres de controle, exceto quebra de linha e tabulação |

Nenhum outro campo é enviado (o contrato usa `additionalProperties: false`).

### RespostaAtendimento (recebido, HTTP 200)

| Campo | Tipo | Validação no chat | Uso na interface |
|---|---|---|---|
| `id_atendimento` | string (uuid) | obrigatório | detalhes |
| `nome_usuario` | string | obrigatório | não exibido (o chat já conhece o nome) |
| `pergunta` | string | obrigatório | não exibido (a mensagem do usuário já está na conversa) |
| `categorias` | `Categoria[]` | ≥ 1 item; valores desconhecidos aceitos como texto | detalhes (rótulos em pt-BR) |
| `agentes_responsaveis` | `AgenteResponsavel[]` | ≥ 1 item | **selo(s) do agente que respondeu** |
| `resposta` | string | obrigatório | texto principal do balão |
| `proximos_passos` | string[] | obrigatório (pode ser vazio) | lista "Próximos passos" |
| `status` | `sucesso` \| `parcial` \| `erro` | obrigatório | destaque visual do balão |
| `avisos` | string[] | obrigatório (pode ser vazio) | faixa de avisos |
| `correlation_id` | string | obrigatório | detalhes |
| `criado_em` | string (ISO 8601) | data válida | horário do balão |
| `duracao_ms` | inteiro ≥ 0 | obrigatório | detalhes ("Respondido em 4,2 s") |

### AgenteResponsavel

| Campo | Tipo | Observação |
|---|---|---|
| `id` | string | ex.: `especialista-seguranca` |
| `nome` | string | exibido no selo (ex.: "Especialista em Segurança da Informação") |
| `tipo` | string | valores conhecidos: `orquestrador`, `especialista_seguranca`, `especialista_comercial`; **qualquer outro valor é aceito** e exibido com estilo genérico |

### HealthStatus (`GET /health`)

| Campo | Tipo |
|---|---|
| `status` | `ok` \| `degradado` |
| `agente` | string |
| `versao` | string |
| `dependencias` | `Record<string, "ok" \| "indisponivel">` (opcional) |

### ErrorResponse (HTTP 413, 422, 500, 503)

`{ erro: { codigo, mensagem, detalhes?: [{ campo, problema }], correlation_id } }`, com `codigo` ∈ `VALIDATION_ERROR`, `PAYLOAD_TOO_LARGE`, `LLM_UNAVAILABLE`, `INTERNAL_ERROR`.

---

## 2. Resultado normalizado do cliente HTTP

`api/clienteOrquestrador.ts` nunca lança exceções para a interface; devolve um tipo discriminado:

| `tipo` | Quando ocorre | Dados |
|---|---|---|
| `ok` | HTTP 200 com corpo válido | `resposta: RespostaAtendimento` |
| `erroHttp` | HTTP ≠ 200 | `status`, `codigo?`, `mensagemServidor?`, `correlationId?` |
| `erroRede` | falha de conexão (orquestrador ou proxy fora do ar) | `correlationId` |
| `tempoEsgotado` | mais de 60 s sem resposta | `correlationId` |
| `respostaInvalida` | corpo fora do contrato | `correlationId` |

### Mapeamento de falha → mensagem ao usuário

| Resultado | Mensagem exibida (pt-BR) | Reenviar? |
|---|---|---|
| `erroHttp` 422 `VALIDATION_ERROR` | "Não foi possível enviar: {campo traduzido} {problema}." (ex.: "a pergunta é obrigatória") | não (o usuário corrige o texto) |
| `erroHttp` 413 | "A pergunta é grande demais. Reduza o texto e tente de novo." | não |
| `erroHttp` 502/503/504 ou 503 `LLM_UNAVAILABLE` | "O atendimento está indisponível no momento. Tente novamente em instantes." | sim |
| `erroHttp` 500 / outros | "Ocorreu um erro inesperado no atendimento." | sim |
| `erroRede` | "Não foi possível conectar ao atendimento. Verifique sua conexão." | sim |
| `tempoEsgotado` | "O atendimento demorou mais que o esperado." | sim |
| `respostaInvalida` | "Recebemos uma resposta inesperada do atendimento." | sim |

Em todos os casos o **código de atendimento** (correlation id) é exibido em letra pequena para suporte (FR-015). Nenhum detalhe técnico (stack, URL, corpo bruto) é mostrado.

---

## 3. Modelos de domínio da interface

### Conversa (estado do reducer)

| Campo | Tipo | Regra |
|---|---|---|
| `mensagens` | `Mensagem[]` | ordem cronológica de inserção |
| `aguardandoResposta` | boolean | derivado: existe `MensagemUsuario` com `estado = "enviando"`; bloqueia novos envios (FR-005) |

O **nome do usuário** não faz parte do reducer: fica em `useNomeUsuario` (estado + `localStorage`, ver R10).

### Mensagem (união discriminada por `autor`)

**MensagemUsuario** (`autor: "usuario"`)

| Campo | Tipo | Observação |
|---|---|---|
| `id` | string | `crypto.randomUUID()` local |
| `texto` | string | pergunta já normalizada (`trim`) |
| `nomeUsuario` | string | nome usado no envio (preserva histórico após troca de nome, US3) |
| `enviadaEm` | Date | horário local |
| `correlationId` | string | gerado pelo chat e enviado em `X-Correlation-ID` |
| `estado` | `enviando` \| `respondida` \| `falhou` | ver máquina de estados |
| `falha` | `FalhaEnvio` \| null | preenchido quando `estado = falhou` |

**MensagemResposta** (`autor: "atendimento"`)

| Campo | Tipo | Observação |
|---|---|---|
| `id` | string | `id_atendimento` da API |
| `perguntaId` | string | id da `MensagemUsuario` respondida |
| `texto` | string | `resposta` |
| `agentes` | `AgenteExibicao[]` | derivado de `agentes_responsaveis` |
| `proximosPassos` | string[] | |
| `status` | `sucesso` \| `parcial` \| `erro` | |
| `avisos` | string[] | |
| `categorias` | string[] | rótulos pt-BR (ver tabela abaixo) |
| `correlationId` | string | |
| `duracaoMs` | number | |
| `recebidaEm` | Date | `criado_em` convertido para o fuso local |

**FalhaEnvio**: `{ mensagem: string; podeReenviar: boolean; correlationId: string }` (ver mapeamento na seção 2).

### AgenteExibicao (mapeamento visual, `domain/agentes.ts`)

| `tipo` recebido | `rotuloTipo` | `icone` | `tema` (token CSS) |
|---|---|---|---|
| `orquestrador` | Orquestrador | `balao` | `--agente-orquestrador` |
| `especialista_seguranca` | Segurança | `escudo` | `--agente-seguranca` |
| `especialista_comercial` | Comercial | `maleta` | `--agente-comercial` |
| qualquer outro | Agente | `robo` | `--agente-generico` |

`nome` vem sempre da API (`agentes_responsaveis[].nome`). Se houver mais de um agente, todos os selos aparecem na ordem recebida (FR-009).

### Rótulos de categoria

| Valor | Rótulo |
|---|---|
| `suporte_geral` | Suporte e dúvidas gerais |
| `seguranca` | Segurança da informação |
| `comercial` | Comercial |
| `fora_de_escopo` | Fora do escopo |
| outro | o próprio valor |

### Destaque por status

| `status` | Apresentação |
|---|---|
| `sucesso` | balão padrão, sem destaque |
| `parcial` | borda e ícone de alerta + texto "Resposta parcial"; avisos em destaque |
| `erro` | borda e ícone de erro + texto "Não foi possível atender completamente"; avisos em destaque |

O estado é sempre comunicado por **texto e ícone**, não só por cor.

### Disponibilidade (`domain/disponibilidade.ts`)

| Campo | Tipo |
|---|---|
| `estado` | `verificando` \| `disponivel` \| `limitado` \| `indisponivel` |
| `especialistasIndisponiveis` | string[] (ids com `indisponivel`, exibidos com nomes amigáveis) |
| `verificadoEm` | Date \| null |

Regras: `HealthStatus.status = ok` → `disponivel`; `degradado` → `limitado` + ids com `indisponivel`; erro, tempo esgotado ou resposta inválida → `indisponivel`. O estado `indisponivel` **não** bloqueia o envio (US4, cenário 3).

---

## 4. Máquina de estados da MensagemUsuario

```mermaid
stateDiagram-v2
    [*] --> enviando: ENVIAR (validação ok)
    enviando --> respondida: RESPOSTA_RECEBIDA (HTTP 200 válido, qualquer status)
    enviando --> falhou: FALHA (erroHttp | erroRede | tempoEsgotado | respostaInvalida)
    falhou --> enviando: REENVIAR (só se podeReenviar; novo correlationId)
    respondida --> [*]
```

- Uma resposta HTTP 200 com `status=erro` é **respondida** (o orquestrador respondeu, com aviso); só falhas sem `RespostaAtendimento` levam a `falhou`.
- Somente uma mensagem pode estar `enviando` por vez.

### Ações do reducer (`domain/conversaReducer.ts`)

| Ação | Payload | Efeito |
|---|---|---|
| `ENVIAR` | `id`, `texto`, `nomeUsuario`, `correlationId`, `enviadaEm` | adiciona `MensagemUsuario` em `enviando` |
| `RESPOSTA_RECEBIDA` | `perguntaId`, `resposta: RespostaAtendimento` | pergunta → `respondida`; adiciona `MensagemResposta` logo após ela |
| `FALHA` | `perguntaId`, `falha: FalhaEnvio` | pergunta → `falhou` |
| `REENVIAR` | `perguntaId`, `correlationId` | pergunta `falhou` → `enviando` (novo id), `falha = null` |
| `NOVA_CONVERSA` | – | `mensagens = []` (o nome é mantido, fora do reducer) |

Ações inválidas para o estado atual (ex.: `REENVIAR` de mensagem respondida, `ENVIAR` com outra em andamento) são ignoradas e cobertas por testes unitários.
