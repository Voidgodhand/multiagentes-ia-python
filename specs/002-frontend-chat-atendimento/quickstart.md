# Quickstart: Validação do Chat de Atendimento

Guia para executar e validar o chat de ponta a ponta. Contratos em [contracts/](./contracts/); modelos em [data-model.md](./data-model.md).

## 1. Pré-requisitos

- Docker com Compose v2.
- Node.js 24 LTS e npm (só para desenvolvimento e testes locais).
- `.env` na raiz configurado como na spec 001 (`OPENAI_API_KEY`, `LLM_MODE`).

Portas usadas no host: chat `3000` (`FRONTEND_HOST_PORT`); agentes conforme a spec 001 (`8000–8002`, ou `18000–18002` nesta máquina via `ORQUESTRADOR_HOST_PORT`, `SEGURANCA_HOST_PORT`, `COMERCIAL_HOST_PORT`).

## 2. Subir tudo com um comando

```bash
docker compose up --build -d            # OpenAI real
LLM_MODE=fake docker compose up --build -d   # respostas simuladas, sem custo
docker compose ps                       # 4 serviços "healthy": 3 agentes + frontend
```

Acesse **http://localhost:3000**.

Verificações rápidas:

```bash
curl -i http://localhost:3000/healthz                    # 200 ok
curl -s http://localhost:3000/orquestrador/health        # HealthStatus do orquestrador via proxy
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000/orquestrador/a2a   # 404 (bloqueado)
```

## 3. Desenvolvimento local

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173, proxy /orquestrador → VITE_ORQUESTRADOR_PROXY (padrão http://localhost:18000)
```

## 4. Quality gates do frontend

```bash
cd frontend
npm run lint && npm run format:check && npm run typecheck && npm test
npm run test:e2e   # Playwright; exige o compose no ar com LLM_MODE=fake
```

Na raiz: `make check` / `./scripts/check.ps1` passam a incluir o frontend.

## 5. Cenários de validação manual

| # | História | Passos | Resultado esperado |
|---|---|---|---|
| F1 | US1 | Abrir o chat pela 1ª vez | Diálogo pede o nome; campo de pergunta bloqueado |
| F2 | US1 | Informar "Maria" e perguntar "Como abro um chamado de suporte?" | Pergunta aparece na hora; "Atendimento respondendo…"; resposta com selo **Orquestrador** e próximos passos |
| F3 | US1 | Perguntar "Como vocês protegem as senhas dos usuários?" | Selo **Segurança · Especialista em Segurança da Informação**, visualmente distinto |
| F4 | US1 | Perguntar "Quanto custa licenciar o software de gestão?" | Selo **Comercial · Especialista Comercial** e lista de próximos passos |
| F5 | US1 | Perguntar "Quanto custa o plano com 2FA e como ele protege meus dados?" | Uma resposta com **dois** selos (Segurança e Comercial) |
| F6 | US2 | `docker compose stop especialista-comercial`; repetir F5 | Destaque "Resposta parcial" + aviso de indisponibilidade; indicador "Limitado" |
| F7 | US2 | Com o comercial parado, repetir F4 | Destaque de erro + aviso; o chat continua utilizável |
| F8 | US2 | `docker compose stop orquestrador`; enviar pergunta | "Não foi possível conectar…/indisponível" + "Tentar novamente"; indicador "Indisponível". Religar e reenviar: resposta normal sem redigitar |
| F9 | US2 | Colar texto com 2001 caracteres | Contador em erro; envio bloqueado |
| F10 | US2 | Enviar `<script>alert(1)</script>` como pergunta | Texto exibido literalmente; nenhum script executado |
| F11 | US3 | Abrir "Detalhes" de uma resposta; "Copiar resposta" | Categoria, código do atendimento e tempo; "Resposta copiada" |
| F12 | US3 | Trocar o nome para "Ana" e perguntar | Resposta trata por "Ana"; mensagens antigas inalteradas |
| F13 | US3 | "Nova conversa" → confirmar | Histórico limpo; nome mantido |
| F14 | US1 | Recarregar a página | Histórico vazio; nome lembrado |
| F15 | Acessibilidade | Usar só o teclado em F2–F13; repetir em 360 px de largura | Tudo operável, foco visível, sem rolagem horizontal |
| F16 | US5 | Subir o frontend com `ORQUESTRADOR_URL` apontando para outro endereço válido | Chat funciona sem rebuild da imagem |

Religue os serviços ao final: `docker compose start especialista-comercial orquestrador`.

## 6. Resultados da validação

_(preencher na implementação: data, ambiente, resultado de F1–F16, testes automatizados e verificação axe)_
