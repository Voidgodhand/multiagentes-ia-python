# Contrato A2A: Orquestrador ↔ Especialistas

**Protocolo**: A2A (Agent2Agent) **v1.0** · **Binding**: JSON-RPC 2.0 sobre HTTP · **Método**: `SendMessage`

> Os nomes exatos de métodos, campos e enums devem ser validados contra a versão fixada do `a2a-sdk` (ver [research.md R1/R2](../research.md)). Os exemplos abaixo seguem a especificação v1.0.

## 1. Descoberta

```mermaid
sequenceDiagram
    autonumber
    participant O as Orquestrador
    participant S as Especialista Segurança
    participant C as Especialista Comercial

    Note over O: Inicialização (e a cada AGENT_CARD_TTL_SECONDS)
    par
        O->>S: GET /.well-known/agent-card.json
        S-->>O: 200 AgentCard (skills de segurança)
    and
        O->>C: GET /.well-known/agent-card.json
        C-->>O: 200 AgentCard (skills comerciais)
    end
    Note over O: Monta catálogo de skills para o roteador.<br/>Falha em um card ⇒ especialista marcado "indisponível",<br/>orquestrador segue atendendo dúvidas gerais.
```

- URLs base configuradas por `SPECIALIST_URLS` (lista separada por vírgula), ex.: `http://especialista-seguranca:8001,http://especialista-comercial:8002`.
- O id interno do especialista é derivado de forma estável do card (slug de `name`) ou configurado explicitamente (`especialista-seguranca`, `especialista-comercial`).
- O endpoint de envio é `supportedInterfaces[0].url` do card (não hardcoded).

## 2. Requisição `SendMessage`

```http
POST /a2a HTTP/1.1
Host: especialista-seguranca:8001
Content-Type: application/json
A2A-Version: 1.0
X-Correlation-ID: 6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11
```

```json
{
  "jsonrpc": "2.0",
  "id": "req-6f1c1c0e-1",
  "method": "SendMessage",
  "params": {
    "message": {
      "role": "ROLE_USER",
      "messageId": "b3c1d2e4-7f80-4a9b-8c1d-2e3f4a5b6c7d",
      "contextId": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11",
      "parts": [
        { "text": "Como vocês protegem as senhas dos usuários?" }
      ],
      "metadata": {
        "correlationId": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11",
        "nomeUsuario": "Carlos",
        "categoria": "seguranca"
      }
    },
    "configuration": {
      "acceptedOutputModes": ["text/plain", "application/json"],
      "blocking": true
    }
  }
}
```

- `blocking: true` — o orquestrador aguarda a `Task` atingir estado terminal (sem streaming/push nesta versão).
- `contextId` = `correlation_id` do atendimento (rastreabilidade, Princípio VI).
- A pergunta trafega como texto puro; o especialista a trata como conteúdo não confiável.

## 3. Resposta de sucesso (`Task` concluída)

```json
{
  "jsonrpc": "2.0",
  "id": "req-6f1c1c0e-1",
  "result": {
    "task": {
      "id": "9d8e7f60-1a2b-4c3d-9e8f-0a1b2c3d4e5f",
      "contextId": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11",
      "status": { "state": "TASK_STATE_COMPLETED", "timestamp": "2026-12-11T14:03:21Z" },
      "artifacts": [
        {
          "artifactId": "resposta",
          "name": "resposta-especialista",
          "parts": [
            { "text": "Olá, Carlos! As senhas são armazenadas com hash forte e salt..." },
            {
              "data": {
                "agente": "especialista-seguranca",
                "resposta": "Olá, Carlos! As senhas são armazenadas com hash forte e salt...",
                "proximos_passos": ["Ative a autenticação em dois fatores no portal."],
                "dentro_do_dominio": true
              },
              "mediaType": "application/json"
            }
          ]
        }
      ]
    }
  }
}
```

O orquestrador lê preferencialmente a parte `data` (estruturada); se ausente, usa a parte `text`.

## 4. Falhas

| Situação | Como chega ao orquestrador | Tratamento no orquestrador |
|----------|---------------------------|----------------------------|
| LLM do especialista falhou | `Task` com `status.state = TASK_STATE_FAILED` e mensagem de status | aviso + `status` `parcial`/`erro` |
| Payload inválido | JSON-RPC `error` (`-32602 Invalid params`) | log ERROR + `erro` |
| Método inexistente / versão não suportada | JSON-RPC `error` (`-32601` / erro de versão A2A) | log ERROR + `erro` |
| Timeout (> `SPECIALIST_TIMEOUT_SECONDS`) | exceção de timeout HTTP | aviso "indisponível" |
| Conexão recusada / DNS | exceção de rede | especialista marcado indisponível até próximo refresh de card |
| Fora do domínio | `TASK_STATE_COMPLETED` com `dentro_do_dominio = false` | orquestrador responde como dúvida geral |

Nenhum desses casos propaga exceção ao cliente: a resposta REST é sempre `RespostaAtendimento` (FR-009, SC-005).

## 5. Fluxo ponta a ponta

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant O as Orquestrador (FastAPI)
    participant L as OpenAI (gpt-6-luna)
    participant S as Especialista Segurança
    participant C as Especialista Comercial

    U->>O: POST /api/v1/atendimentos {nome_usuario, pergunta}
    O->>O: valida entrada, gera correlation_id
    O->>L: classificar(pergunta, skills dos Agent Cards)
    L-->>O: DecisaoRoteamento {categorias, especialistas}
    alt suporte_geral / fora_de_escopo
        O->>L: responder como suporte (prompt do orquestrador)
        L-->>O: resposta
    else um especialista
        O->>S: A2A SendMessage (pergunta, nome, correlationId)
        S->>L: responder (prompt de segurança)
        L-->>S: resposta
        S-->>O: Task COMPLETED + artifact
    else múltiplos domínios
        par
            O->>S: A2A SendMessage
            S-->>O: Task
        and
            O->>C: A2A SendMessage
            C-->>O: Task
        end
        O->>L: sintetizar contribuições
        L-->>O: resposta consolidada
    end
    O-->>U: 200 RespostaAtendimento (status, agentes_responsaveis, resposta...)
```

## 6. Agent Card do orquestrador

O orquestrador também publica `/.well-known/agent-card.json` (Princípio III) com uma skill `atendimento-suporte` ("Suporte técnico e dúvidas gerais sobre a TechNova"). Ele **não** é chamado pelos especialistas (Princípio I).
