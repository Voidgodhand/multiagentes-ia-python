<!--
Sync Impact Report
==================
Version change: 1.0.0 → 1.1.0 (MINOR, 2026-12-14)
Motivo: feature 002 (frontend de chat em React), cliente externo não previsto na 1.0.0.
Seções adicionadas:
  - Clientes (Frontend): stack, regras de consumo do orquestrador, exibição segura de
    conteúdo de LLM e quality gates do frontend.
Seções modificadas:
  - Fluxo de Desenvolvimento e Quality Gates: quality gates passam a incluir o frontend.
Princípios I–VII: inalterados (o frontend não é agente; a regra dos 3 agentes se mantém).
Templates dependentes: não modificados.
Follow-up TODOs: nenhum.

Histórico anterior
------------------
Version change: (template, sem versão) → 1.0.0
Princípios definidos (primeira ratificação):
  - I. Arquitetura Orquestrador + Especialistas
  - II. API REST com Contrato OpenAPI/Swagger
  - III. Comunicação Inter-Agentes via Protocolo A2A
  - IV. Integração com OpenAI (gpt-6-luna)
  - V. Testes de Contrato e Integração
  - VI. Observabilidade e Rastreabilidade
  - VII. Segurança, Configuração e Simplicidade
Seções adicionadas:
  - Restrições Técnicas e Stack
  - Fluxo de Desenvolvimento e Quality Gates
  - Governança
Seções removidas: nenhuma
Templates dependentes: não modificados nesta etapa (leem a constituição em tempo de execução).
Follow-up TODOs: nenhum. Os domínios dos 2 agentes especialistas serão definidos na
especificação da feature (/speckit-specify).
-->

# Constituição do Projeto Multiagentes IA Python

## Core Principles

### I. Arquitetura Orquestrador + Especialistas

- O sistema MUST ser composto por exatamente **3 agentes**: **1 agente orquestrador** e
  **2 agentes especialistas**. Adicionar ou remover agentes exige emenda a esta constituição.
- O **orquestrador** é o único ponto de entrada para clientes externos. Ele MUST receber a
  solicitação, decidir qual(is) especialista(s) acionar, delegar as tarefas e consolidar a
  resposta final.
- Cada **especialista** MUST ter um domínio de responsabilidade único, explícito e não
  sobreposto ao do outro especialista.
- Especialistas MUST NOT chamar uns aos outros diretamente; toda coordenação passa pelo
  orquestrador.
- Cada agente MUST ser um serviço independente (processo próprio, porta própria, dependências
  próprias), implantável e testável isoladamente.

**Racional**: separação clara de responsabilidades torna o fluxo previsível, depurável e
permite evoluir cada especialista sem impactar os demais.

### II. API REST com Contrato OpenAPI/Swagger

- Todos os agentes MUST ser implementados em **Python** e expor suas funcionalidades por meio
  de **API REST** sobre HTTP com payloads JSON.
- Cada agente MUST publicar sua especificação **OpenAPI 3.x** e disponibilizar a interface
  **Swagger UI** (ex.: `/docs`) e o documento bruto (ex.: `/openapi.json`).
- Todo endpoint MUST ter modelos de request/response tipados e validados (schemas), com
  descrições, exemplos e códigos de status documentados.
- Cada agente MUST expor um endpoint de saúde (ex.: `GET /health`).
- Erros MUST seguir um formato JSON padronizado e consistente entre os 3 agentes.
- Endpoints públicos MUST ser versionados (ex.: prefixo `/api/v1`).

**Racional**: o contrato OpenAPI é a fonte de verdade da interface, habilita documentação
viva, testes de contrato e integração com clientes sem ambiguidade.

### III. Comunicação Inter-Agentes via Protocolo A2A

- Toda comunicação entre agentes MUST usar o protocolo **A2A (Agent2Agent)**. Chamadas
  ad hoc fora do protocolo entre agentes são proibidas.
- Cada agente MUST publicar seu **Agent Card** no caminho well-known definido pela versão
  adotada da especificação A2A, descrevendo nome, descrição, URL, versão, capacidades e
  skills.
- O orquestrador MUST descobrir os especialistas por meio de seus Agent Cards (URLs
  configuráveis), e não por conhecimento hardcoded de suas capacidades.
- As mensagens MUST seguir o modelo do A2A (JSON-RPC 2.0 sobre HTTP, objetos `Task`,
  `Message`, `Part` e `Artifact`) e respeitar o ciclo de vida de estados da tarefa
  (ex.: `submitted`, `working`, `completed`, `failed`).
- A versão da especificação A2A adotada MUST ser registrada no plano técnico e aplicada de
  forma idêntica nos 3 agentes.
- Falhas de comunicação MUST ter timeout definido e ser tratadas pelo orquestrador com
  resposta de erro clara ao cliente; nenhuma falha de especialista pode derrubar o
  orquestrador.

**Racional**: um protocolo padrão e aberto garante interoperabilidade, descoberta de
capacidades e permite substituir ou adicionar agentes futuramente sem reescrever integrações.

### IV. Integração com OpenAI (gpt-6-luna)

- Os agentes que utilizam LLM MUST integrar-se à **OpenAI** através do SDK oficial em Python,
  utilizando o modelo **`gpt-6-luna`** como padrão.
- O nome do modelo MUST ser configurável por variável de ambiente (padrão `gpt-6-luna`);
  MUST NOT haver nome de modelo hardcoded espalhado pelo código.
- A chave de API MUST ser lida exclusivamente de variável de ambiente/segredo
  (ex.: `OPENAI_API_KEY`) e MUST NOT ser versionada, logada ou retornada em respostas.
- Toda chamada à OpenAI MUST ter timeout, política de retry com backoff para erros
  transitórios e tratamento explícito de erros (rate limit, autenticação, indisponibilidade).
- Prompts de sistema de cada agente MUST ser mantidos de forma centralizada e versionada
  (não embutidos de forma dispersa na lógica).
- O acesso à OpenAI MUST ser encapsulado em uma camada/cliente própria em cada agente,
  permitindo substituição por mock em testes.

**Racional**: centralizar e parametrizar a integração reduz custo de manutenção, protege
credenciais e torna os agentes testáveis sem depender da API real.

### V. Testes de Contrato e Integração

- Cada agente MUST possuir testes unitários para sua lógica de negócio e testes de contrato
  para seus endpoints REST e para seu Agent Card/mensagens A2A.
- O fluxo ponta a ponta (cliente → orquestrador → especialistas → resposta consolidada) MUST
  ter testes de integração.
- Testes automatizados MUST NOT depender da API real da OpenAI; MUST usar mocks/stubs da camada
  de integração. Testes com a API real, se existirem, MUST ser opcionais e marcados.
- Mudanças em contratos (OpenAPI ou A2A) MUST ser acompanhadas da atualização dos testes de
  contrato correspondentes.
- A suíte de testes MUST passar antes de qualquer merge.

**Racional**: em sistemas distribuídos, a maioria das falhas ocorre nas fronteiras; testes de
contrato e integração as detectam cedo e de forma determinística.

### VI. Observabilidade e Rastreabilidade

- Todos os agentes MUST emitir logs estruturados (JSON) com nível, timestamp, nome do agente
  e identificadores de correlação.
- Um identificador de correlação (e o `taskId`/`contextId` do A2A) MUST ser propagado do
  orquestrador para os especialistas e aparecer nos logs de todos os envolvidos.
- Chamadas à OpenAI MUST registrar modelo, latência, uso de tokens e status, sem registrar
  segredos e minimizando o registro de dados sensíveis do usuário.
- Erros MUST ser registrados com contexto suficiente para diagnóstico.

**Racional**: sem rastreabilidade entre agentes é impossível entender por que uma resposta
consolidada foi produzida ou onde uma falha ocorreu.

### VII. Segurança, Configuração e Simplicidade

- Toda configuração (URLs dos agentes, portas, modelo, chaves, timeouts) MUST vir de variáveis
  de ambiente, com um arquivo de exemplo (ex.: `.env.example`) sem valores secretos.
- Entradas externas MUST ser validadas; o orquestrador MUST aplicar limites de tamanho de
  requisição e tratar conteúdo do usuário como não confiável (mitigação de prompt injection).
- Saídas de LLM MUST ser tratadas como dados, nunca executadas como código ou comandos.
- Aplicar YAGNI: nenhuma abstração, dependência ou componente de infraestrutura MUST ser
  introduzido sem necessidade justificada no plano técnico.

**Racional**: segurança e simplicidade reduzem superfície de ataque e custo cognitivo em um
projeto com múltiplos serviços.

## Restrições Técnicas e Stack

- **Linguagem**: Python 3.12 ou superior em todos os agentes.
- **Framework web**: framework Python com geração nativa de OpenAPI/Swagger (FastAPI é o
  padrão recomendado); o mesmo framework MUST ser usado nos 3 agentes.
- **Validação de dados**: modelos tipados (ex.: Pydantic) para schemas REST e A2A.
- **Protocolo inter-agentes**: A2A (Agent2Agent), preferencialmente via SDK oficial em Python.
- **LLM**: OpenAI, modelo `gpt-6-luna`, via SDK oficial `openai`.
- **Testes**: pytest, com cliente HTTP de teste e mocks da camada OpenAI.
- **Gestão de dependências**: arquivo de dependências declarado por projeto/agente, com
  versões fixadas.
- **Estrutura**: cada agente em seu próprio diretório/pacote; código compartilhado (ex.:
  modelos comuns, logging) apenas em um pacote comum explícito.
- **Execução local**: os 3 agentes MUST poder ser iniciados localmente com instruções
  documentadas (ex.: scripts ou Docker Compose).
- **Qualidade de código**: type hints obrigatórios, formatação e lint automatizados
  (ex.: ruff).

## Clientes (Frontend)

- Interfaces de usuário são **clientes** do sistema, não agentes: não contam na regra dos
  3 agentes e não participam do protocolo A2A.
- **Stack**: React + TypeScript (modo `strict`), empacotado com Vite; dependências fixadas
  em lockfile (`package-lock.json`).
- Um frontend MUST consumir **apenas** a API pública do orquestrador; MUST NOT chamar
  especialistas, endpoints A2A ou a OpenAI. O acesso ao orquestrador SHOULD ocorrer pela
  mesma origem (proxy reverso), evitando liberações de CORS.
- Conteúdo vindo de LLM ou da API MUST ser exibido **apenas como texto** (proibido
  `dangerouslySetInnerHTML` ou equivalente) e validado contra o contrato em tempo de execução.
- Nenhum segredo (ex.: `OPENAI_API_KEY`) MUST chegar ao frontend, ao seu bundle ou ao seu
  container.
- Testes do frontend MUST NOT chamar a OpenAI real; a API do orquestrador é simulada (ex.: MSW)
  e o E2E usa o modo de LLM simulado.
- Interfaces MUST atender WCAG 2.1 nível AA.

## Fluxo de Desenvolvimento e Quality Gates

- Todo trabalho segue o fluxo Spec Kit: **constituição → especificação → plano → tarefas →
  implementação**. Nenhum código é escrito sem especificação e plano aprovados.
- Cada plano técnico MUST conter uma verificação explícita de conformidade com esta
  constituição (Constitution Check) e justificar qualquer desvio.
- **Quality gates** obrigatórios antes de merge:
  1. Lint e formatação sem erros.
  2. Todos os testes (unitários, contrato, integração) passando.
  3. Swagger/OpenAPI de cada agente acessível e atualizado.
  4. Agent Cards válidos e coerentes com as skills implementadas.
  5. Nenhum segredo no repositório.
  6. Frontend (quando existir): ESLint, Prettier, `tsc --noEmit` e testes sem erros, e
     verificação de acessibilidade (axe) sem violações de nível A/AA.
- Documentação (README com arquitetura, como executar e como testar) MUST ser atualizada
  junto com mudanças de comportamento.

## Governance

- Esta constituição prevalece sobre quaisquer outras práticas, convenções ou preferências do
  projeto. Em caso de conflito, a constituição vence.
- **Emendas** MUST ser feitas via `/speckit-constitution`, documentadas com Sync Impact Report,
  justificativa e, quando aplicável, plano de migração para artefatos já existentes.
- **Versionamento semântico** da constituição:
  - MAJOR: remoção ou redefinição incompatível de princípios (ex.: alterar o número de agentes
    ou o protocolo de comunicação).
  - MINOR: novo princípio/seção ou expansão material de orientações.
  - PATCH: esclarecimentos, redação e correções não semânticas.
- **Conformidade**: toda revisão de especificação, plano, tarefas e código MUST verificar
  aderência a estes princípios. `/speckit-analyze` MUST ser usado para checar consistência
  entre artefatos antes da implementação.
- Complexidade adicional MUST ser justificada por escrito no plano técnico.

**Version**: 1.1.0 | **Ratified**: 2026-12-09 | **Last Amended**: 2026-12-14
