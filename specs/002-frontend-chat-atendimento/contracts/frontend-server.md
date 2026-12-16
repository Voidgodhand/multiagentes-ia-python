# Contrato: Servidor do Frontend (container `frontend`)

Define o que o container do chat expõe, como é configurado e como se integra ao `docker compose` existente. Decisões em [research.md](../research.md) R2–R4.

## Rotas HTTP

| Rota | Método | Resposta |
|---|---|---|
| `/` e qualquer rota sem extensão | GET | `index.html` (SPA), `Cache-Control: no-cache` |
| `/assets/*` (arquivos com hash) | GET | arquivo estático, `Cache-Control: public, max-age=31536000, immutable` |
| `/healthz` | GET | `200 ok` em texto puro (saúde do próprio container; não depende do orquestrador) |
| `/orquestrador/*` | GET, POST | proxy reverso para `${ORQUESTRADOR_URL}/*` (prefixo removido) |

### Regras do proxy `/orquestrador/`

- Repassa `Content-Type`, `Accept` e `X-Correlation-ID`; devolve o `X-Correlation-ID` da resposta.
- `proxy_connect_timeout 5s`; `proxy_read_timeout 65s` (maior que os 60 s do chat).
- `client_max_body_size 32k`.
- Bloqueia qualquer caminho fora de `api/v1/atendimentos` e `health` (resposta 404), para o proxy não expor outros endpoints do orquestrador (ex.: `/a2a`, `/docs`).
- Orquestrador inacessível → 502/504 (tratados pelo chat como "indisponível").

### Cabeçalhos de segurança (todas as respostas)

| Cabeçalho | Valor |
|---|---|
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `no-referrer` |
| `X-Frame-Options` | `DENY` |

## Configuração (variáveis de ambiente)

| Variável | Onde | Padrão | Descrição |
|---|---|---|---|
| `ORQUESTRADOR_URL` | container `frontend` (runtime) | `http://orquestrador:8000` | destino do proxy `/orquestrador/` |
| `FRONTEND_HOST_PORT` | `docker compose` (host) | `3000` | porta publicada no host (container escuta em 8080) |
| `VITE_ORQUESTRADOR_PROXY` | desenvolvimento (`npm run dev`) | `http://localhost:18000` | destino do proxy do Vite |

Nenhuma variável contém segredo; o frontend **não** recebe `OPENAI_API_KEY` nem `env_file: .env`.

## Serviço no `docker-compose.yml`

```yaml
  frontend:
    build:
      context: ./frontend
    image: multiagentes/frontend:1.0.0
    environment:
      ORQUESTRADOR_URL: http://orquestrador:8000
    ports:
      - "${FRONTEND_HOST_PORT:-3000}:8080"
    depends_on:
      orquestrador:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1:8080/healthz"]
      interval: 15s
      timeout: 5s
      retries: 3
    networks: [agentes-net]
    restart: unless-stopped
```

O trecho é ilustrativo; o arquivo final é produzido na implementação. Os 3 agentes não mudam.
