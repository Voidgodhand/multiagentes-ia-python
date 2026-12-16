# Contrato de Interface (UI): Chat de Atendimento

Define a tela, os componentes, seus estados, os textos em pt-BR e os **nomes acessíveis** usados pelos testes (Testing Library e Playwright localizam elementos por papel e nome acessível; `data-testid` só onde não houver nome acessível estável).

## Layout da tela única

```text
┌──────────────────────────────────────────────────────────┐
│ CabecalhoChat                                            │
│  TechNova · Atendimento   [● Disponível]   Maria ✎  [Nova conversa] │
├──────────────────────────────────────────────────────────┤
│ ListaMensagens (role=log, aria-live=polite)              │
│                                   ┌───────────────────┐  │
│                                   │ Pergunta (usuário) │  │
│                                   └───────────────────┘  │
│ ┌─[🛡 Segurança] Especialista em Segurança da Informação─┐│
│ │ Texto da resposta…                                    ││
│ │ Próximos passos: • …                                  ││
│ │ 14:03 · [Copiar] [Detalhes ▾]                         ││
│ └───────────────────────────────────────────────────────┘│
│  Indicador "Atendimento respondendo…" (role=status)      │
├──────────────────────────────────────────────────────────┤
│ CampoPergunta  [ Digite sua pergunta…        ] 0/2000 [Enviar] │
└──────────────────────────────────────────────────────────┘
```

Em telas estreitas (< 600 px) o cabeçalho quebra em duas linhas e os balões ocupam até 92% da largura.

## Componentes

| Componente | Responsabilidade | Nome acessível / papel | Requisitos |
|---|---|---|---|
| `App` | compõe a tela; liga hooks e componentes | — | — |
| `CabecalhoChat` | título, disponibilidade, nome e ações | `banner` | FR-017, FR-018 |
| `IndicadorDisponibilidade` | ponto colorido + texto do estado | `status`, rótulo "Disponibilidade do atendimento" | FR-021 |
| `DialogoNome` | pede/edita o nome | `dialog` "Como podemos te chamar?"; campo "Seu nome"; botão "Começar"/"Salvar" | FR-001, FR-018 |
| `DialogoNovaConversa` | confirmação | `dialog` "Iniciar nova conversa?"; botões "Limpar conversa"/"Cancelar" | FR-017 |
| `ListaMensagens` | lista e rolagem automática | `log` "Conversa" | FR-006, FR-013 |
| `MensagemUsuario` | balão da pergunta + estado de envio | `article` "Sua pergunta" | FR-006, FR-014 |
| `MensagemResposta` | balão da resposta | `article` "Resposta de {nomes dos agentes}" | FR-007–FR-011, FR-019, FR-020 |
| `SeloAgente` | ícone + rótulo do tipo + nome do agente | texto visível, ex.: "Segurança · Especialista em Segurança da Informação" | FR-008, FR-009 |
| `ListaProximosPassos` | lista "Próximos passos" | `list` "Próximos passos" | FR-010 |
| `AvisosAtendimento` | destaque de status parcial/erro e avisos | `note` | FR-011 |
| `DetalhesAtendimento` | `<details>` com categorias, código de atendimento e tempo | `group` "Detalhes do atendimento" | FR-019 |
| `BotaoCopiar` | copia o texto da resposta | botão "Copiar resposta"; confirmação "Resposta copiada" em `status` | FR-020 |
| `TextoComLinks` | texto com quebras de linha e URLs clicáveis | — | FR-007, FR-012 |
| `IndicadorRespondendo` | animação + texto | `status` "Atendimento respondendo…" | FR-005 |
| `FalhaEnvio` | mensagem de falha + reenviar | texto da falha; botão "Tentar novamente" | FR-014–FR-016 |
| `CampoPergunta` | texto multilinha, contador, envio | campo "Sua pergunta"; botão "Enviar pergunta"; contador "{n} de 2000 caracteres" | FR-002, FR-003, FR-005 |

## Estados e comportamento

| Situação | Comportamento esperado |
|---|---|
| Primeiro acesso (sem nome salvo) | `DialogoNome` abre automaticamente; campo de pergunta desabilitado até salvar o nome |
| Nome inválido (vazio ou > 100) | botão "Começar" desabilitado; mensagem "Informe um nome de 1 a 100 caracteres." |
| Pergunta vazia ou só espaços | botão "Enviar pergunta" desabilitado; Enter não envia |
| Pergunta > 2000 | contador em destaque de erro; envio bloqueado; mensagem "Limite de 2000 caracteres atingido." |
| Enter / Shift+Enter | Enter envia; Shift+Enter quebra linha |
| Envio em andamento | balão do usuário com "Enviando…"; `IndicadorRespondendo` visível; botão e Enter bloqueados; campo continua editável |
| Resposta `sucesso` | balão padrão com selo(s), texto, próximos passos, horário, copiar, detalhes |
| Resposta `parcial` | destaque de alerta + "Resposta parcial" + avisos |
| Resposta `erro` (HTTP 200) | destaque de erro + "Não foi possível atender completamente" + avisos |
| Falha de envio | balão do usuário marcado "Não enviada" + mensagem de [data-model.md](../data-model.md) §2 + "Tentar novamente" (quando permitido) + código de atendimento |
| Após resposta ou falha | foco volta ao campo de pergunta; nova resposta anunciada no `log` |
| Nova conversa | confirmação; histórico limpo; requisição pendente cancelada; nome mantido |
| Disponibilidade | "Verificando…" (cinza), "Disponível" (verde), "Limitado: Comercial fora do ar" (âmbar), "Indisponível" (vermelho), sempre com texto |

## Textos fixos (pt-BR)

| Chave | Texto |
|---|---|
| título | "TechNova · Atendimento" |
| placeholder | "Digite sua pergunta…" |
| boas-vindas (lista vazia) | "Olá, {nome}! Pergunte sobre suporte, segurança da informação ou nossos produtos e planos." |
| respondendo | "Atendimento respondendo…" |
| copiar ok | "Resposta copiada" |
| detalhes | "Categoria", "Código do atendimento", "Tempo de resposta" ("{s} s") |

## Acessibilidade (critérios verificáveis)

- Navegação completa por Tab/Shift+Tab, com foco visível (contorno ≥ 2 px e contraste ≥ 3:1).
- Diálogos com foco preso, Esc fecha (exceto o diálogo de nome no primeiro acesso) e o foco volta ao elemento de origem.
- Novas respostas anunciadas uma vez (`aria-live="polite"` no `log`); o indicador "respondendo" também em `status`.
- Cores de texto e selos com contraste ≥ 4,5:1; estado nunca transmitido só por cor.
- Zero violações A/AA no axe em 360 px e 1920 px (SC-006).
- Respeita `prefers-reduced-motion` (sem animação do indicador e sem rolagem suave).
