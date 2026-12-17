# Feature Specification: Atendimento Multiagentes com Orquestrador e Especialistas (A2A)

**Feature Branch**: `001-atendimento-multiagentes-a2a`

**Created**: 2026-12-11

**Status**: Draft

**Input**: User description: "O sistema deverá ser composto de 3 APIs onde cada API deverá ser uma aplicação Agente de IA conectada a API da OpenAI usando o modelo chatgpt-6-luna. O primeiro Agente é o orquestrador que deverá ser capaz de fazer atendimentos de suporte para uma empresa de TI e responder sobre duvidas gerais dos usuarios. O segundo Agente é um especialista em segurança da informação e deverá responder perguntas associadas a questões de segurança dos sistemas. O terceiro Agente é um especialista na área comercial da empresa que deverá responder perguntas associadas a clientes interessados em adquirir / contratar os softwares da empresa. O orquestrador deverá de comunicar com os demais agentes atraves do protocolo A2A e os demais agentes precisam gerar um Agent Card descrevendo suas habilidades para que o orquestrador, atraves do protocolo, possa acessa-los. Todos os sistemas deverão ser feitos em Python, usando Swagger e Docker para execução de containers. O Orquestrador deverá receber o nome do usuário, sua pergunta e retornar uma resposta estruturada. Não implemente código nesta estapa."

## Visão Geral

Uma empresa de TI precisa de um canal de atendimento automatizado baseado em agentes de IA. O usuário envia seu **nome** e sua **pergunta** a um único ponto de entrada — o **Agente Orquestrador** — e recebe uma **resposta estruturada**. O orquestrador responde diretamente dúvidas gerais e de suporte e, quando a pergunta pertence a um domínio especializado, delega-a ao **Agente Especialista em Segurança da Informação** ou ao **Agente Especialista Comercial**, que se apresentam por meio de um **Agent Card** descrevendo suas habilidades.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Atendimento de suporte e dúvidas gerais (Priority: P1)

Um usuário informa seu nome e faz uma pergunta de suporte ou dúvida geral (ex.: "Como redefino minha senha no portal?", "Qual o horário de atendimento?"). O orquestrador responde diretamente, de forma personalizada (tratando o usuário pelo nome), em uma resposta estruturada que indica quem respondeu e qual a categoria da pergunta.

**Why this priority**: É o ponto de entrada único do sistema e o fluxo mais frequente. Sozinho já entrega um canal de atendimento funcional (MVP), mesmo sem os especialistas.

**Independent Test**: Enviar nome + pergunta geral ao orquestrador com os especialistas desligados e verificar que uma resposta estruturada, coerente e personalizada é retornada.

**Acceptance Scenarios**:

1. **Given** o orquestrador disponível, **When** o usuário "Maria" envia "Como abro um chamado de suporte?", **Then** recebe uma resposta estruturada contendo seu nome, a resposta em linguagem natural, a categoria "suporte/geral" e a identificação do orquestrador como agente responsável.
2. **Given** o orquestrador disponível, **When** o usuário envia a requisição sem nome ou sem pergunta, **Then** recebe um erro de validação claro indicando o campo ausente, sem que nenhum agente de IA seja acionado.
3. **Given** o orquestrador disponível, **When** o usuário faz uma pergunta fora do escopo da empresa (ex.: receita culinária), **Then** recebe uma resposta educada informando que o atendimento cobre apenas assuntos da empresa de TI.

---

### User Story 2 - Pergunta de segurança da informação encaminhada ao especialista (Priority: P2)

Um usuário pergunta sobre segurança dos sistemas (ex.: "Os dados do sistema são criptografados?", "Recebi um e-mail suspeito em nome da empresa, o que faço?"). O orquestrador identifica o domínio de segurança, consulta o especialista em segurança e devolve ao usuário a resposta estruturada indicando que ela foi produzida pelo especialista em segurança.

**Why this priority**: Perguntas de segurança exigem respostas precisas e responsáveis; delegá-las a um especialista agrega qualidade e é o primeiro caso de colaboração entre agentes.

**Independent Test**: Enviar ao orquestrador uma pergunta claramente de segurança e verificar que a resposta estruturada aponta o especialista em segurança como responsável e trata do tema perguntado. O especialista também pode ser testado isoladamente pela sua própria interface.

**Acceptance Scenarios**:

1. **Given** orquestrador e especialista em segurança disponíveis, **When** o usuário pergunta "Como vocês protegem as senhas dos usuários?", **Then** a resposta estruturada indica categoria "segurança" e o especialista em segurança como agente responsável.
2. **Given** o especialista em segurança indisponível, **When** o usuário faz uma pergunta de segurança, **Then** o orquestrador retorna uma resposta estruturada informando que o especialista está temporariamente indisponível e orientando o usuário (ex.: tentar novamente mais tarde), sem falhar por completo.
3. **Given** o especialista em segurança disponível, **When** o usuário solicita instruções para invadir ou explorar sistemas, **Then** a solicitação é recusada de forma educada, com orientação defensiva quando cabível.

---

### User Story 3 - Pergunta comercial encaminhada ao especialista (Priority: P2)

Um potencial cliente pergunta sobre aquisição/contratação dos softwares da empresa (ex.: "Quais planos vocês oferecem para o ERP?", "Como contrato uma demonstração?"). O orquestrador identifica o domínio comercial, consulta o especialista comercial e devolve a resposta estruturada indicando que ela foi produzida pelo especialista comercial.

**Why this priority**: Gera valor de negócio direto (conversão de clientes) e completa o conjunto de domínios previstos.

**Independent Test**: Enviar ao orquestrador uma pergunta comercial e verificar que a resposta estruturada aponta o especialista comercial como responsável.

**Acceptance Scenarios**:

1. **Given** orquestrador e especialista comercial disponíveis, **When** o usuário "João" pergunta "Quanto custa licenciar o software de gestão?", **Then** a resposta estruturada indica categoria "comercial", o especialista comercial como responsável e uma orientação de próximo passo (ex.: contato com a equipe de vendas).
2. **Given** o especialista comercial indisponível, **When** o usuário faz uma pergunta comercial, **Then** o orquestrador retorna resposta estruturada informando a indisponibilidade temporária, sem falhar por completo.

---

### User Story 4 - Descoberta das habilidades dos especialistas via Agent Card (Priority: P3)

O orquestrador (ou um administrador/desenvolvedor) consulta o Agent Card de cada especialista para conhecer nome, descrição, habilidades e forma de acesso, e usa essas informações para decidir para quem encaminhar cada pergunta.

**Why this priority**: Viabiliza a delegação desacoplada (sem conhecimento fixo das capacidades), mas é infraestrutura de suporte às histórias 2 e 3.

**Independent Test**: Consultar o Agent Card publicado por cada especialista e verificar que ele descreve corretamente suas habilidades e endereço de acesso.

**Acceptance Scenarios**:

1. **Given** um especialista em execução, **When** seu Agent Card é consultado, **Then** ele retorna nome, descrição, versão, endereço de acesso e ao menos uma habilidade com descrição e exemplos de perguntas.
2. **Given** o orquestrador iniciando, **When** ele carrega os Agent Cards dos especialistas configurados, **Then** passa a encaminhar perguntas com base nas habilidades descritas; se um card não puder ser obtido, o orquestrador continua atendendo dúvidas gerais.

---

### User Story 5 - Documentação interativa e execução padronizada (Priority: P3)

Um desenvolvedor ou avaliador abre a documentação interativa de cada um dos 3 serviços, entende as operações disponíveis, testa-as pela própria documentação e sobe todo o ambiente com um único comando de execução em contêineres.

**Why this priority**: Facilita adoção, avaliação e manutenção, mas não altera o comportamento de atendimento.

**Independent Test**: Subir o ambiente com um único comando e acessar a documentação interativa de cada serviço, executando uma pergunta pelo orquestrador.

**Acceptance Scenarios**:

1. **Given** o ambiente parado, **When** o desenvolvedor executa o comando único de inicialização, **Then** os 3 serviços sobem e cada um responde à verificação de saúde.
2. **Given** os serviços em execução, **When** o desenvolvedor acessa a documentação interativa de cada serviço, **Then** vê as operações disponíveis com descrição, exemplos de entrada/saída e códigos de resposta.

---

### Edge Cases

- Pergunta que envolve mais de um domínio (ex.: "Quanto custa o plano com autenticação em dois fatores e como ela protege meus dados?"): o orquestrador pode consultar ambos os especialistas e consolidar uma única resposta, listando todos os agentes que contribuíram.
- Pergunta ambígua cuja categoria não é clara: o orquestrador responde como dúvida geral ou pede esclarecimento ao usuário.
- Provedor de IA indisponível, lento ou com limite de uso excedido: o usuário recebe resposta estruturada de erro amigável dentro do tempo limite, sem exposição de detalhes internos.
- Especialista demora além do tempo limite: o orquestrador encerra a espera e informa a indisponibilidade.
- Pergunta excessivamente longa ou nome inválido: rejeitada com erro de validação.
- Tentativa de manipulação das instruções do agente pelo conteúdo da pergunta (prompt injection): o agente mantém seu papel e não revela instruções internas nem credenciais.
- Usuário informa dados sensíveis (ex.: senhas) na pergunta: o sistema não os repete na resposta e não os registra em logs.
- Pergunta pertinente ao domínio, mas sem detalhe exato na base: o agente oferece orientação geral segura, distingue-a de fatos internos e não inventa política, preço ou capacidade da empresa.

## Requirements *(mandatory)*

### Functional Requirements

**Orquestrador**

- **FR-001**: O orquestrador MUST ser o único ponto de entrada para usuários, recebendo o **nome do usuário** e a **pergunta**.
- **FR-002**: O orquestrador MUST validar a entrada: nome e pergunta obrigatórios, não vazios, nome com até 100 caracteres e pergunta com até 2.000 caracteres; entradas inválidas MUST retornar erro de validação sem acionar a IA.
- **FR-003**: O orquestrador MUST classificar cada pergunta em uma das categorias: **suporte/geral**, **segurança**, **comercial** (ou combinação de categorias, ou fora de escopo).
- **FR-004**: O orquestrador MUST responder diretamente dúvidas gerais de suporte técnico e operação de sistemas, incluindo temas gerais de TI pertinentes ao suporte.
- **FR-005**: O orquestrador MUST delegar perguntas de segurança ao especialista em segurança e perguntas comerciais ao especialista comercial, usando o protocolo de comunicação entre agentes A2A.
- **FR-006**: O orquestrador MUST decidir o encaminhamento com base nas habilidades descritas nos Agent Cards dos especialistas, cujos endereços são configuráveis.
- **FR-007**: O orquestrador MUST retornar uma **resposta estruturada** contendo, no mínimo: identificador do atendimento, nome do usuário, pergunta original, categoria identificada, agente(s) responsável(is) pela resposta, texto da resposta, status do atendimento (sucesso, parcial ou erro) e data/hora.
- **FR-008**: O orquestrador MUST personalizar a resposta tratando o usuário pelo nome informado.
- **FR-009**: O orquestrador MUST continuar operando quando um especialista estiver indisponível, retornando resposta estruturada que informe a indisponibilidade (status parcial ou erro) dentro de um tempo limite definido.
- **FR-010**: Para perguntas de múltiplos domínios, o orquestrador MUST consolidar as contribuições dos especialistas em uma única resposta.
- **FR-011**: Para perguntas fora do escopo da empresa, o orquestrador MUST responder educadamente que o atendimento não cobre o tema.

**Especialistas**

- **FR-012**: O especialista em segurança MUST responder dúvidas gerais sobre segurança da informação e segurança de sistemas, além das políticas conhecidas da empresa (proteção de dados, senhas, autenticação, boas práticas, incidentes e privacidade), recusando pedidos de natureza ofensiva/maliciosa.
- **FR-013**: O especialista comercial MUST ajudar pessoas interessadas em comprar ou contratar os softwares da empresa, esclarecendo produtos, critérios de escolha, planos, modalidades, demonstrações e próximos passos com vendas.
- **FR-014**: Cada especialista MUST publicar um **Agent Card** acessível pelo protocolo A2A, contendo nome, descrição, versão, endereço de acesso, capacidades e lista de habilidades com descrição e exemplos.
- **FR-015**: Cada especialista MUST atender apenas ao seu próprio domínio; perguntas fora do domínio MUST ser sinalizadas como tal ao orquestrador.
- **FR-016**: Especialistas MUST NOT se comunicar diretamente entre si; toda coordenação passa pelo orquestrador.

**Comum aos 3 agentes**

- **FR-017**: Cada um dos 3 agentes MUST ser um serviço independente que utiliza um modelo de linguagem da OpenAI para gerar respostas, com o modelo definido por configuração.
- **FR-018**: Cada agente MUST disponibilizar documentação interativa de suas operações (Swagger), com descrições, exemplos e códigos de resposta.
- **FR-019**: Cada agente MUST oferecer uma verificação de saúde.
- **FR-020**: Os 3 agentes MUST poder ser executados em contêineres, com todo o ambiente iniciado por um único comando documentado.
- **FR-021**: Erros MUST ser retornados em formato padronizado e consistente entre os 3 agentes, sem expor detalhes internos, credenciais ou instruções de sistema.
- **FR-022**: Cada agente MUST registrar logs estruturados com identificador de correlação propagado do orquestrador aos especialistas, sem registrar credenciais nem dados sensíveis do usuário.
- **FR-023**: Credenciais de acesso ao provedor de IA MUST ser fornecidas por configuração externa e nunca expostas em respostas ou logs.
- **FR-024**: Os agentes MUST tratar o conteúdo enviado pelo usuário como não confiável, mantendo seu papel diante de tentativas de manipulação de instruções.
- **FR-025**: Cada agente MUST carregar na inicialização sua própria base de conhecimento versionada em Markdown, usá-la para responder perguntas dentro do seu domínio e tentar oferecer orientação útil quando ela não trouxer o detalhe exato. Fatos específicos da empresa que não constem da base MUST NOT ser inventados; perguntas fora do domínio MUST continuar sendo sinalizadas como tal.

### Key Entities

- **Solicitação de Atendimento**: entrada do usuário — nome do usuário e pergunta.
- **Resposta Estruturada**: saída do orquestrador — identificador do atendimento, nome do usuário, pergunta, categoria, agente(s) responsável(is), texto da resposta, status (sucesso/parcial/erro), data/hora e, opcionalmente, sugestões de próximos passos.
- **Agente**: serviço de IA com papel definido (orquestrador, especialista em segurança, especialista comercial), endereço e estado de disponibilidade.
- **Agent Card**: descrição pública de um especialista — nome, descrição, versão, endereço, capacidades e habilidades.
- **Habilidade (Skill)**: capacidade declarada no Agent Card — identificador, nome, descrição, tags e exemplos de perguntas atendidas.
- **Tarefa Delegada**: solicitação do orquestrador a um especialista — identificador, pergunta encaminhada, contexto do usuário, estado (enviada, em processamento, concluída, falhou) e resultado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 95% das perguntas gerais recebem resposta estruturada completa em até 10 segundos.
- **SC-002**: 95% das perguntas delegadas a um especialista recebem resposta estruturada em até 20 segundos.
- **SC-003**: Em um conjunto de teste com ao menos 30 perguntas rotuladas (10 por categoria), pelo menos 90% são encaminhadas ao agente correto.
- **SC-004**: 100% das respostas do orquestrador seguem o formato estruturado definido, inclusive em cenários de erro ou indisponibilidade.
- **SC-005**: Com um especialista desligado, 100% das perguntas continuam recebendo resposta estruturada (atendida ou informando indisponibilidade) — nenhuma requisição fica sem resposta.
- **SC-006**: Um novo desenvolvedor consegue subir os 3 serviços e realizar a primeira pergunta pela documentação interativa em até 15 minutos seguindo o README.
- **SC-007**: 100% dos especialistas publicam Agent Card com ao menos uma habilidade descrita e exemplos.
- **SC-008**: Nenhuma credencial ou instrução interna de sistema aparece em respostas ou logs em testes de tentativa de manipulação.

## Assumptions

- **Modelo de IA**: a descrição cita "chatgpt-6-luna" e a constituição do projeto define `gpt-6-luna`; assume-se que se referem ao mesmo modelo, cujo identificador será configurável (padrão conforme a constituição: `gpt-6-luna`).
- **Restrições técnicas impostas pelo solicitante** (detalhadas no plano técnico): Python, documentação Swagger/OpenAPI, execução em contêineres Docker, comunicação entre agentes via protocolo A2A com Agent Cards e integração com a API da OpenAI.
- O atendimento é **sem estado** entre perguntas nesta versão: cada pergunta é tratada isoladamente; histórico de conversa e memória entre sessões estão fora do escopo.
- Não há autenticação de usuários finais nesta versão; o nome informado é usado apenas para personalização e rastreio do atendimento. Exposição pública na internet está fora do escopo (uso em ambiente controlado/local).
- Cada agente mantém uma base de conhecimento local, versionada em Markdown e carregada nas instruções do LLM na inicialização. Os dados específicos da TechNova são fictícios; conexão externa com bases/RAG, CRM, catálogo de preços reais ou sistema de chamados permanece fora do escopo.
- Idioma principal das interações: português do Brasil.
- Interface gráfica para usuário final está fora do escopo; a interação ocorre pela API e por sua documentação interativa.
- Requer acesso à internet e uma chave válida da API da OpenAI para operação real; testes automatizados usam simulações do provedor de IA.
- Tempos limite de referência: 20 segundos para a resposta de um especialista ao orquestrador; ajustáveis por configuração.
