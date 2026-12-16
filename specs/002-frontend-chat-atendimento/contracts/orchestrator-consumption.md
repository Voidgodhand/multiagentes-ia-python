# Contrato: Consumo da API do Orquestrador pelo Chat

**Fonte da verdade da API**: [`specs/001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml`](../../001-atendimento-multiagentes-a2a/contracts/orchestrator-openapi.yaml). Este documento define **apenas** o que o chat usa, como chama e como interpreta cada resposta. Nada aqui altera a API da spec 001.

## Caminhos (sempre relativos à origem do chat)

O navegador chama o prefixo **`/orquestrador`**. O proxy (nginx em produção, Vite em desenvolvimento) remove o prefixo e encaminha ao `ORQUESTRADOR_URL` (ver [frontend-server.md](./frontend-server.md)).

| Chamada no navegador | Encaminhada para | Uso |
|---|---|---|
| `POST /orquestrador/api/v1/atendimentos` | `POST {ORQUESTRADOR_URL}/api/v1/atendimentos` | enviar pergunta (US1, US2) |
| `GET /orquestrador/health` | `GET {ORQUESTRADOR_URL}/health` | indicador de disponibilidade (US4) |

O chat **não** chama `/.well-known/agent-card.json`, `/a2a` nem qualquer endpoint dos especialistas.

## 1. Enviar pergunta

**Requisição**

```http
POST /orquestrador/api/v1/atendimentos
Content-Type: application/json
Accept: application/json
X-Correlation-ID: <uuid v4 gerado pelo chat a cada envio e reenvio>

{ "nome_usuario": "Maria", "pergunta": "Como abro um chamado de suporte?" }
```

- Corpo com **exatamente** os dois campos, já normalizados (`trim`) e validados no chat (ver [data-model.md](../data-model.md) §1).
- Tempo limite no cliente: **60 s** (`AbortController`). Uma nova conversa iniciada durante o envio também cancela a requisição; respostas que chegarem para perguntas já removidas são ignoradas.
- Sem novas tentativas automáticas; o reenvio é sempre uma ação do usuário.

**Interpretação da resposta**

| HTTP | Corpo esperado | Resultado no chat |
|---|---|---|
| 200 | `RespostaAtendimento` válida | `ok` → mensagem de resposta (status `sucesso`, `parcial` ou `erro` exibidos como tal) |
| 200 | corpo fora do contrato | `respostaInvalida` |
| 413 | `ErrorResponse` (ou HTML do proxy) | `erroHttp` → "pergunta grande demais", sem reenviar |
| 422 | `ErrorResponse` `VALIDATION_ERROR` | `erroHttp` → mensagem com campo/problema traduzidos, sem reenviar |
| 500 | `ErrorResponse` `INTERNAL_ERROR` | `erroHttp` → erro inesperado, com reenviar |
| 502/503/504 | qualquer (proxy ou `LLM_UNAVAILABLE`) | `erroHttp` → atendimento indisponível, com reenviar |
| — | conexão recusada / rede | `erroRede`, com reenviar |
| — | sem resposta em 60 s | `tempoEsgotado`, com reenviar |

O correlation id exibido é, nesta ordem: `correlation_id` do corpo, cabeçalho `X-Correlation-ID` da resposta ou o id gerado no envio.

## 2. Consultar disponibilidade

```http
GET /orquestrador/health
Accept: application/json
```

- Tempo limite: **5 s**. Frequência: ao abrir, a cada 30 s com a aba visível, ao voltar para a aba e logo após cada resposta de atendimento.
- Mapeamento para `Disponibilidade`: ver [data-model.md](../data-model.md) §3.

| HTTP | Corpo | Estado |
|---|---|---|
| 200 | `HealthStatus` com `status=ok` | disponível |
| 200 | `HealthStatus` com `status=degradado` | limitado (lista `dependencias` = `indisponivel`) |
| 200 | corpo inválido | indisponível |
| ≠ 200, rede, tempo esgotado | — | indisponível |

## 3. Compatibilidade

- Campos extras nas respostas são ignorados.
- Valores novos em `tipo` de agente e em `categorias` são exibidos com estilo genérico e o valor recebido, sem erro.
- A ausência de um campo obrigatório de `RespostaAtendimento` torna a resposta `respostaInvalida`.
- Teste de contrato (frontend): todos os exemplos de `RespostaAtendimento`, `HealthStatus` e `ErrorResponse` do OpenAPI da spec 001 MUST passar nos esquemas Zod do chat; uma mudança nesse OpenAPI exige atualizar os esquemas e este documento.
