# Data Model: Atendimento Multiagentes com Orquestrador e Especialistas (A2A)

**Feature**: `001-atendimento-multiagentes-a2a` | **Date**: 2026-12-11

Não há persistência em banco de dados: todos os modelos são **objetos de transporte** (schemas Pydantic) e estado em memória. Nomes de campos da API REST em **snake_case português**; objetos A2A seguem a nomenclatura da especificação A2A v1.0 (camelCase).

## Diagrama de entidades

```mermaid
classDiagram
    direction LR

    class SolicitacaoAtendimento {
        +str nome_usuario
        +str pergunta
    }

    class RespostaAtendimento {
        +UUID id_atendimento
        +str nome_usuario
        +str pergunta
        +list~Categoria~ categorias
        +list~AgenteResponsavel~ agentes_responsaveis
        +str resposta
        +list~str~ proximos_passos
        +StatusAtendimento status
        +list~str~ avisos
        +UUID correlation_id
        +datetime criado_em
        +int duracao_ms
    }

    class AgenteResponsavel {
        +str id
        +str nome
        +TipoAgente tipo
    }

    class AgentCard {
        +str protocolVersion
        +str name
        +str description
        +str version
        +list supportedInterfaces
        +Capabilities capabilities
        +list~str~ defaultInputModes
        +list~str~ defaultOutputModes
        +list~AgentSkill~ skills
    }

    class AgentSkill {
        +str id
        +str name
        +str description
        +list~str~ tags
        +list~str~ examples
    }

    class TarefaDelegada {
        +str taskId
        +str contextId
        +str especialista_id
        +str pergunta
        +EstadoTarefa estado
        +str resultado
        +int duracao_ms
    }

    class DecisaoRoteamento {
        +list~Categoria~ categorias
        +list~str~ especialistas
        +str justificativa
    }

    class ErrorResponse {
        +ErrorBody erro
    }

    SolicitacaoAtendimento --> DecisaoRoteamento : classificada em
    DecisaoRoteamento --> TarefaDelegada : gera 0..2
    TarefaDelegada --> AgentCard : endereçada via
    AgentCard "1" *-- "1..*" AgentSkill
    TarefaDelegada --> RespostaAtendimento : consolidada em
    RespostaAtendimento "1" *-- "1..*" AgenteResponsavel
```

---

## Enumerações

| Enum | Valores | Uso |
|------|---------|-----|
| `Categoria` | `suporte_geral`, `seguranca`, `comercial`, `fora_de_escopo` | Classificação da pergunta (FR-003) |
| `TipoAgente` | `orquestrador`, `especialista_seguranca`, `especialista_comercial` | Identifica quem respondeu |
| `StatusAtendimento` | `sucesso`, `parcial`, `erro` | Resultado do atendimento (FR-007, FR-009) |
| `EstadoTarefa` (A2A) | `submitted`, `working`, `completed`, `failed`, `rejected`, `canceled` | Ciclo de vida da `Task` A2A. No wire v1.0: `TASK_STATE_SUBMITTED`, `TASK_STATE_WORKING`, `TASK_STATE_COMPLETED`... (validar contra o SDK fixado) |

---

## SolicitacaoAtendimento

Entrada do `POST /api/v1/atendimentos` (orquestrador).

| Campo | Tipo | Obrigatório | Validação |
|-------|------|-------------|-----------|
| `nome_usuario` | string | sim | *trim*; 1–100 caracteres; sem caracteres de controle |
| `pergunta` | string | sim | *trim*; 1–2000 caracteres; sem caracteres de controle (exceto quebra de linha) |

Campos extras são rejeitados (`extra = "forbid"`). Violação → HTTP 422 com `ErrorResponse` código `VALIDATION_ERROR`.

## RespostaAtendimento

Saída estruturada do orquestrador (FR-007). Retornada **sempre** com este formato em HTTP 200 quando o atendimento foi processado — inclusive `parcial` e `erro` de dependência (SC-004, SC-005).

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id_atendimento` | UUID | Identificador único do atendimento |
| `nome_usuario` | string | Eco do nome informado |
| `pergunta` | string | Eco da pergunta |
| `categorias` | `Categoria[]` (≥1) | Categoria(s) identificada(s) |
| `agentes_responsaveis` | `AgenteResponsavel[]` (≥1) | Agente(s) que produziram a resposta |
| `resposta` | string | Texto final ao usuário, personalizado com o nome (FR-008) |
| `proximos_passos` | string[] | Sugestões de ação (pode ser vazio) |
| `status` | `StatusAtendimento` | `sucesso` / `parcial` / `erro` |
| `avisos` | string[] | Mensagens como "Especialista comercial indisponível no momento" |
| `correlation_id` | UUID | Id de correlação (também no cabeçalho `X-Correlation-ID`) |
| `criado_em` | datetime (ISO-8601, UTC) | Data/hora do atendimento |
| `duracao_ms` | int | Tempo total de processamento |

**Regras de status**

| Situação | `status` | `agentes_responsaveis` |
|----------|----------|------------------------|
| Respondida pelo orquestrador ou por todos os especialistas acionados | `sucesso` | quem respondeu |
| Pelo menos um especialista acionado falhou, mas houve conteúdo útil | `parcial` | quem respondeu + aviso |
| Nenhum conteúdo útil (especialista único falhou / LLM indisponível) | `erro` | `orquestrador`; `resposta` com mensagem amigável |

## AgenteResponsavel

| Campo | Tipo | Exemplo |
|-------|------|---------|
| `id` | string | `especialista-seguranca` |
| `nome` | string | `Especialista em Segurança da Informação` (do Agent Card) |
| `tipo` | `TipoAgente` | `especialista_seguranca` |

## DecisaoRoteamento (interno ao orquestrador)

Saída estruturada da classificação via LLM (research R5).

| Campo | Tipo | Regras |
|-------|------|--------|
| `categorias` | `Categoria[]` | ≥1; `fora_de_escopo` é exclusivo |
| `especialistas` | string[] | ids de especialistas **presentes nos Agent Cards carregados**; vazio = orquestrador responde |
| `justificativa` | string | Apenas para log (nível DEBUG) |

Ids desconhecidos são descartados; se o domínio foi identificado mas o especialista não está disponível → aviso + `status` `erro`/`parcial`.

## AgentCard / AgentSkill (A2A v1.0)

Publicado por cada agente em `GET /.well-known/agent-card.json`. Exemplos concretos em [contracts/agent-card-seguranca.json](./contracts/agent-card-seguranca.json) e [contracts/agent-card-comercial.json](./contracts/agent-card-comercial.json).

| Campo | Regras |
|-------|--------|
| `name`, `description`, `version` | obrigatórios, não vazios |
| `supportedInterfaces[]` | ≥1, com `url` (URL pública do endpoint A2A, vinda de `AGENT_PUBLIC_URL`), `protocolBinding = "JSONRPC"`, `protocolVersion = "1.0"` |
| `capabilities` | `streaming: false`, `pushNotifications: false` |
| `defaultInputModes` / `defaultOutputModes` | `["text/plain"]` / `["text/plain", "application/json"]` |
| `skills[]` | ≥1 (SC-007); cada skill com `id`, `name`, `description`, `tags[]` ≥1, `examples[]` ≥2 |

## TarefaDelegada (Task A2A)

Representa a chamada orquestrador → especialista.

| Campo | Origem |
|-------|--------|
| `taskId` | gerado pelo servidor do especialista |
| `contextId` | = `correlation_id` do atendimento |
| `message.parts[0].text` | pergunta encaminhada |
| `message.metadata` | `{ "correlationId", "nomeUsuario", "categoria" }` |
| `artifacts[0]` | resultado: parte texto (resposta) + parte dados `{ "resposta", "proximos_passos", "dentro_do_dominio" }` |

**Transições de estado**

```mermaid
stateDiagram-v2
    [*] --> submitted: SendMessage recebido
    submitted --> working: executor inicia
    working --> completed: LLM respondeu (artifact gerado)
    working --> failed: erro LLM / timeout interno
    submitted --> rejected: pergunta fora do domínio do especialista
    completed --> [*]
    failed --> [*]
    rejected --> [*]
```

> Pergunta fora do domínio (FR-015): o especialista responde `completed` com `dentro_do_dominio = false` (preferido, permite resposta útil) — `rejected` reservado para entradas inválidas/maliciosas.

## ErrorResponse

Formato único de erro REST nos 3 agentes (FR-021).

```json
{
  "erro": {
    "codigo": "VALIDATION_ERROR",
    "mensagem": "O campo 'pergunta' é obrigatório.",
    "detalhes": [{ "campo": "pergunta", "problema": "obrigatório" }],
    "correlation_id": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11"
  }
}
```

| `codigo` | HTTP | Quando |
|----------|------|--------|
| `VALIDATION_ERROR` | 422 | Entrada inválida |
| `PAYLOAD_TOO_LARGE` | 413 | Corpo > 16 KB |
| `LLM_UNAVAILABLE` | 503 | Endpoints diretos dos especialistas quando a OpenAI falha |
| `INTERNAL_ERROR` | 500 | Erro inesperado (sem detalhes internos) |

Erros no endpoint A2A seguem o formato JSON-RPC 2.0 (`error.code`/`error.message`) definido pela especificação.

## HealthStatus

`GET /health` em cada agente:

| Campo | Tipo | Exemplo |
|-------|------|---------|
| `status` | `ok` \| `degradado` | `ok` |
| `agente` | string | `orquestrador` |
| `versao` | string | `1.0.0` |
| `dependencias` | objeto | orquestrador: `{ "especialista-seguranca": "ok", "especialista-comercial": "indisponivel" }` |

Não chama a OpenAI (evita custo); apenas verifica configuração e cards em cache.
