# Feature Specification: Frontend de Chat para o Atendimento Multiagentes

**Feature Branch**: `002-frontend-chat-atendimento`

**Created**: 2026-12-14

**Status**: Draft

**Input**: User description: "Crie uma especificação nova (002) para desenvolvimento frontend do sistema multiagentes. Deverá ser criado um projeto REACT com usabilidade parecida com um chat que permita fazer chamadas para o agente orquestrador. O frontend deverá integrar-se a API do agente orquestrador e exibir as respostas. Na exibição da resposta deverá mostrar o retorno obtido bem como qual agente respondeu a pergunta. Não implemente código nesta etapa."

## Visão Geral

O sistema de atendimento multiagentes da TechNova Soluções em TI (spec 001) hoje só pode ser usado pelo Swagger. Esta feature cria uma **interface web em formato de chat** para o usuário final conversar com o atendimento: ele informa seu nome, digita perguntas e recebe as respostas em balões de conversa, como em um aplicativo de mensagens.

Cada pergunta é enviada ao **Agente Orquestrador**, o único ponto de entrada do sistema. Cada resposta exibida mostra o **texto da resposta** e **qual agente respondeu**: o próprio orquestrador, o Especialista em Segurança da Informação, o Especialista Comercial ou mais de um deles. A tela também mostra os próximos passos sugeridos e os avisos quando algum especialista está indisponível.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Conversar com o atendimento e ver quem respondeu (Priority: P1)

Um usuário abre o chat, informa seu nome uma vez e digita uma pergunta (ex.: "Como abro um chamado de suporte?"). A pergunta aparece na conversa como mensagem do usuário, um indicador mostra que o atendimento está respondendo e, em seguida, surge a resposta. A resposta exibe o texto, a identificação do agente que respondeu (nome e tipo, com identificação visual distinta por agente) e os próximos passos sugeridos. O usuário pode continuar fazendo novas perguntas na mesma conversa.

**Why this priority**: é o propósito da feature. Sem enviar perguntas e ver a resposta com o agente responsável, não há produto. Sozinha, esta história já entrega um MVP utilizável no lugar do Swagger.

**Independent Test**: com os 3 agentes no ar, abrir o chat, informar um nome, enviar uma pergunta de suporte, uma de segurança e uma comercial, e verificar que cada resposta mostra o texto e o agente correto (orquestrador, especialista de segurança e especialista comercial).

**Acceptance Scenarios**:

1. **Given** o chat aberto pela primeira vez, **When** o usuário tenta enviar uma pergunta sem ter informado o nome, **Then** o chat pede o nome antes de permitir o envio.
2. **Given** o usuário identificado como "Maria", **When** ela envia "Como abro um chamado de suporte?", **Then** a pergunta aparece na conversa, um indicador de "respondendo" é exibido e, ao chegar a resposta, o balão mostra o texto da resposta e o agente "Orquestrador de Atendimento" como responsável.
3. **Given** o usuário identificado, **When** ele envia "Como vocês protegem as senhas dos usuários?", **Then** a resposta exibida identifica o "Especialista em Segurança da Informação" como agente responsável, de forma visualmente distinta do orquestrador.
4. **Given** o usuário identificado, **When** ele envia "Quanto custa licenciar o software de gestão?", **Then** a resposta identifica o "Especialista Comercial" e exibe a lista de próximos passos sugeridos.
5. **Given** uma pergunta que envolve segurança e comercial ao mesmo tempo, **When** a resposta chega, **Then** o balão exibe uma única resposta consolidada e identifica **todos** os agentes que contribuíram.
6. **Given** uma conversa com várias trocas, **When** chega uma nova resposta, **Then** a conversa rola automaticamente até a última mensagem e as mensagens anteriores continuam visíveis em ordem cronológica.

---

### User Story 2 - Entender respostas parciais, falhas e entradas inválidas (Priority: P2)

O usuário recebe respostas claras mesmo quando algo não sai como esperado: um especialista está indisponível (resposta parcial ou com erro), o atendimento inteiro está fora do ar, a conexão caiu ou a pergunta é longa demais. Em nenhum caso a tela trava ou some a pergunta digitada.

**Why this priority**: o sistema de agentes já devolve os status `parcial` e `erro` com avisos, e o usuário precisa entender o que aconteceu para decidir se tenta de novo. Sem isso, falhas parecem respostas normais ou deixam a tela em estado indefinido.

**Independent Test**: com o especialista comercial parado, enviar uma pergunta comercial e uma pergunta mista e verificar a sinalização de erro e de resposta parcial; com o orquestrador parado, enviar uma pergunta e verificar a mensagem de indisponibilidade e a opção de tentar de novo.

**Acceptance Scenarios**:

1. **Given** o especialista comercial indisponível, **When** o usuário envia uma pergunta que envolve segurança e comercial, **Then** a resposta é exibida com uma sinalização visível de "resposta parcial" e o aviso de indisponibilidade retornado pelo atendimento.
2. **Given** o especialista comercial indisponível, **When** o usuário envia uma pergunta só comercial, **Then** a resposta é exibida com sinalização de erro e o aviso explicando que o especialista está indisponível.
3. **Given** o orquestrador fora do ar ou sem resposta dentro do tempo limite, **When** o usuário envia uma pergunta, **Then** o chat exibe uma mensagem amigável de indisponibilidade junto à pergunta e oferece uma ação para reenviá-la sem redigitar.
4. **Given** o usuário digitando, **When** a pergunta passa de 2000 caracteres, **Then** o chat mostra o limite atingido e impede o envio antes de chamar o atendimento.
5. **Given** o atendimento rejeitar a pergunta por dados inválidos, **When** a resposta de erro chega, **Then** o chat mostra a mensagem de validação em linguagem simples, sem detalhes técnicos internos.
6. **Given** uma pergunta aguardando resposta, **When** o usuário tenta enviar outra, **Then** o envio fica bloqueado até a resposta atual chegar ou falhar, evitando envios duplicados.

---

### User Story 3 - Gerenciar a conversa (Priority: P3)

O usuário pode iniciar uma nova conversa (limpando o histórico), trocar o nome informado, copiar o texto de uma resposta e consultar detalhes de cada atendimento (categoria da pergunta, identificador do atendimento e tempo de resposta), úteis para informar ao suporte em caso de problema.

**Why this priority**: melhora a experiência e o suporte operacional, mas o chat funciona sem isso.

**Independent Test**: fazer duas perguntas, abrir os detalhes de uma resposta e conferir categoria, identificador e tempo; copiar uma resposta; iniciar nova conversa e confirmar que o histórico foi limpo e o nome mantido; trocar o nome e conferir que as respostas seguintes usam o novo nome.

**Acceptance Scenarios**:

1. **Given** uma conversa com mensagens, **When** o usuário escolhe "Nova conversa" e confirma, **Then** o histórico é limpo e o nome informado é mantido.
2. **Given** o usuário identificado como "Maria", **When** ele troca o nome para "Ana", **Then** as próximas perguntas são enviadas com o nome "Ana" e as mensagens anteriores não são alteradas.
3. **Given** uma resposta na conversa, **When** o usuário abre os detalhes, **Then** são exibidos a(s) categoria(s) da pergunta, o identificador de correlação do atendimento e o tempo de resposta.
4. **Given** uma resposta na conversa, **When** o usuário aciona "copiar", **Then** o texto da resposta vai para a área de transferência e o chat confirma a cópia.

---

### User Story 4 - Ver a disponibilidade do atendimento (Priority: P3)

Ao abrir o chat e periodicamente, o usuário vê um indicador discreto da disponibilidade do atendimento: disponível, operando com limitações (algum especialista fora) ou indisponível.

**Why this priority**: evita frustração (o usuário sabe antes de perguntar que algo está fora), mas não é necessário para conversar.

**Independent Test**: com tudo no ar o indicador mostra "disponível"; parando um especialista, passa a "limitado" e cita qual; parando o orquestrador, passa a "indisponível".

**Acceptance Scenarios**:

1. **Given** os 3 agentes disponíveis, **When** o chat é aberto, **Then** o indicador mostra o atendimento como disponível.
2. **Given** um especialista indisponível, **When** o indicador é atualizado, **Then** ele mostra "limitado" e identifica qual especialista está fora, e o chat continua permitindo perguntas.
3. **Given** o orquestrador indisponível, **When** o indicador é atualizado, **Then** ele mostra "indisponível", e o chat ainda permite tentar enviar (a falha é tratada como em US2).

---

### User Story 5 - Executar o chat junto com os agentes (Priority: P3)

Quem opera o sistema sobe o chat com o mesmo comando único que já sobe os 3 agentes e acessa o chat por um endereço local, com o endereço do orquestrador configurável sem alterar o código.

**Why this priority**: necessário para demonstração e uso, mas pode ser feito depois de o chat funcionar em ambiente de desenvolvimento.

**Independent Test**: em uma máquina limpa, seguir o README, subir o ambiente com o comando único e fazer uma pergunta pelo chat no endereço documentado.

**Acceptance Scenarios**:

1. **Given** o repositório e a configuração de ambiente preenchida, **When** o operador executa o comando único de inicialização, **Then** o chat e os 3 agentes ficam disponíveis e o chat está acessível no endereço documentado.
2. **Given** o orquestrador publicado em outro endereço, **When** o operador ajusta a configuração do endereço do orquestrador, **Then** o chat passa a usar o novo endereço sem alteração de código.

---

### Edge Cases

- **Resposta demorada**: perguntas delegadas a dois especialistas podem levar de 10 a 20 segundos. O indicador de "respondendo" permanece visível durante toda a espera; passado o tempo limite do chat, a pergunta é marcada como falha com opção de reenviar.
- **Pergunta só com espaços ou quebras de linha**: o envio é bloqueado no chat.
- **Nome com mais de 100 caracteres ou vazio**: o chat não aceita e explica o limite.
- **Texto longo e quebras de linha** na pergunta ou na resposta: são preservados e exibidos sem cortar o conteúdo nem quebrar o layout.
- **Conteúdo malicioso na resposta ou na pergunta** (ex.: trechos que parecem HTML ou script): é exibido como texto puro, nunca interpretado ou executado.
- **Links na resposta** (ex.: endereço do portal de suporte): são exibidos de forma legível; se forem clicáveis, abrem em nova aba.
- **Agente responsável desconhecido** pelo chat (ex.: novo especialista no futuro): é exibido com seu nome e uma identificação visual genérica, sem erro.
- **Resposta sem próximos passos ou sem avisos**: as respectivas seções simplesmente não aparecem.
- **Recarregar a página**: o histórico da conversa é perdido (ver Assumptions); o nome informado é lembrado no mesmo navegador.
- **Telas pequenas** (celular): a conversa e o campo de digitação continuam utilizáveis sem rolagem horizontal.

## Requirements *(mandatory)*

### Functional Requirements

**Identificação e envio**

- **FR-001**: O chat MUST solicitar o nome do usuário (1 a 100 caracteres, sem considerar espaços nas pontas) antes do primeiro envio e reutilizá-lo em todas as perguntas da conversa.
- **FR-002**: O usuário MUST poder digitar perguntas de até 2000 caracteres, com indicação do limite; perguntas vazias, só com espaços ou acima do limite MUST NOT ser enviadas.
- **FR-003**: O envio MUST poder ser feito por botão e pela tecla Enter; Shift+Enter MUST inserir quebra de linha.
- **FR-004**: Cada pergunta MUST ser enviada ao Agente Orquestrador com o nome do usuário e o texto da pergunta, usando o contrato público já existente do orquestrador (spec 001). O chat MUST NOT chamar os especialistas diretamente.
- **FR-005**: Enquanto uma pergunta aguarda resposta, o chat MUST exibir um indicador de "respondendo" e MUST bloquear novos envios.

**Exibição da conversa e das respostas**

- **FR-006**: A conversa MUST exibir as mensagens em ordem cronológica, diferenciando visualmente as mensagens do usuário das respostas do atendimento, com horário de cada mensagem.
- **FR-007**: Cada resposta MUST exibir o texto da resposta retornado pelo orquestrador, preservando parágrafos e quebras de linha.
- **FR-008**: Cada resposta MUST identificar **qual agente respondeu**, exibindo o nome de cada agente responsável retornado pelo orquestrador e uma identificação visual (cor e/ou ícone) própria de cada tipo: orquestrador, especialista de segurança e especialista comercial.
- **FR-009**: Quando houver mais de um agente responsável, a resposta MUST listar todos eles.
- **FR-010**: Quando houver próximos passos na resposta, o chat MUST exibi-los como uma lista destacada abaixo do texto.
- **FR-011**: O chat MUST sinalizar visualmente o status do atendimento: sucesso (sem destaque), parcial (destaque de alerta) e erro (destaque de erro), e MUST exibir os avisos retornados.
- **FR-012**: Todo conteúdo recebido (resposta, nomes, avisos) MUST ser exibido como texto, nunca interpretado como código ou marcação executável.
- **FR-013**: A conversa MUST rolar automaticamente até a mensagem mais recente quando uma nova mensagem é adicionada.

**Falhas**

- **FR-014**: Se o orquestrador não responder em até 60 segundos, estiver inacessível ou retornar erro, o chat MUST exibir uma mensagem amigável junto à pergunta afetada e oferecer a ação de reenviar a mesma pergunta.
- **FR-015**: Erros de validação retornados pelo orquestrador MUST ser exibidos em linguagem simples, sem detalhes técnicos; o identificador de correlação, quando disponível, MAY ser exibido para suporte.
- **FR-016**: Nenhuma falha MUST deixar o chat em estado travado: após qualquer erro o usuário MUST poder enviar uma nova pergunta.

**Gestão da conversa e disponibilidade**

- **FR-017**: O usuário MUST poder iniciar uma nova conversa (com confirmação), limpando o histórico e mantendo o nome.
- **FR-018**: O usuário MUST poder alterar o nome informado; a alteração vale para as próximas perguntas.
- **FR-019**: Cada resposta MUST oferecer a visualização de detalhes: categoria(s) da pergunta, identificador de correlação e tempo de resposta informados pelo orquestrador.
- **FR-020**: Cada resposta MUST oferecer a ação de copiar seu texto, com confirmação visual.
- **FR-021**: O chat MUST exibir um indicador de disponibilidade do atendimento (disponível, limitado ou indisponível) com base no estado de saúde publicado pelo orquestrador, atualizado ao abrir o chat e a cada 30 segundos; no estado "limitado" MUST indicar qual especialista está indisponível.

**Usabilidade, acessibilidade e operação**

- **FR-022**: Toda a interface MUST estar em português do Brasil.
- **FR-023**: O chat MUST ser utilizável em telas a partir de 360 px de largura e em desktop, sem rolagem horizontal.
- **FR-024**: O chat MUST ser operável apenas pelo teclado, com foco visível, e as novas respostas MUST ser anunciadas a leitores de tela; contraste de cores MUST atender ao nível AA das diretrizes de acessibilidade web (WCAG 2.1).
- **FR-025**: O endereço do orquestrador MUST ser configurável sem alteração de código.
- **FR-026**: O chat MUST poder ser iniciado junto com os 3 agentes pelo mesmo comando único de execução já existente, e o README MUST documentar o endereço de acesso, a configuração e como testar.
- **FR-027**: O chat MUST alcançar o orquestrador pela mesma origem em que é servido (proxy reverso), sem exigir liberação de CORS nem alteração nos agentes da spec 001; o proxy MUST expor apenas os endpoints de atendimento e de saúde.

### Key Entities

- **Conversa**: sequência de mensagens de uma sessão do usuário no navegador. Possui o nome do usuário em uso e a lista ordenada de mensagens. Existe apenas no navegador.
- **Mensagem do usuário**: pergunta enviada. Atributos: texto, horário de envio, estado do envio (enviando, respondida, falhou).
- **Mensagem de resposta**: resultado de um atendimento, ligado a uma mensagem do usuário. Atributos: texto da resposta, agentes responsáveis, próximos passos, status (sucesso, parcial, erro), avisos, categorias, identificador de correlação, tempo de resposta e horário de recebimento. Corresponde à resposta estruturada do orquestrador (spec 001, `RespostaAtendimento`).
- **Agente responsável**: agente que contribuiu para a resposta. Atributos: identificador, nome e tipo (orquestrador, especialista de segurança, especialista comercial), que determina a identificação visual.
- **Disponibilidade do atendimento**: estado geral (disponível, limitado, indisponível) e lista de especialistas com seu estado, derivada do estado de saúde do orquestrador.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário que abre o chat pela primeira vez consegue informar o nome, enviar uma pergunta e ler a resposta em menos de 1 minuto, sem instruções.
- **SC-002**: Em 100% das respostas exibidas, o agente responsável mostrado é o mesmo informado pelo orquestrador; em teste com 5 usuários, todos identificam corretamente qual agente respondeu em 3 de 3 perguntas (suporte, segurança, comercial).
- **SC-003**: A pergunta enviada aparece na conversa e o indicador de "respondendo" surge em menos de 0,5 segundo após o envio.
- **SC-004**: O tempo adicionado pelo chat ao tempo de resposta do orquestrador é inferior a 1 segundo em 95% das perguntas.
- **SC-005**: Em 100% dos cenários de falha testados (especialista fora, orquestrador fora, tempo limite, pergunta inválida), o usuário vê uma mensagem compreensível e consegue enviar uma nova pergunta sem recarregar a página.
- **SC-006**: O chat é totalmente utilizável em larguras de tela de 360 px a 1920 px e operável só pelo teclado, sem violações de acessibilidade de nível A ou AA em verificação automatizada.
- **SC-007**: Um operador consegue subir o chat e os 3 agentes com um único comando e fazer a primeira pergunta pelo chat em menos de 10 minutos seguindo apenas o README.

## Assumptions

- **Tecnologia definida pelo solicitante**: o frontend será um projeto **React**. Os demais detalhes técnicos ficam para o plano.
- **Sem alteração nos agentes**: o chat consome o contrato existente do orquestrador (atendimento e saúde, spec 001). Como o orquestrador não aceita chamadas de outra origem no navegador, o chat o alcança pela mesma origem, por um proxy reverso (FR-027); nenhum código dos agentes muda.
- **Cada pergunta é independente**: o orquestrador não guarda contexto entre perguntas, então o histórico serve só para o usuário reler a conversa; os agentes não "lembram" das perguntas anteriores.
- **Histórico só na sessão**: o histórico vive apenas enquanto a página está aberta e é perdido ao recarregar. O nome do usuário é lembrado no mesmo navegador. Não há armazenamento de conversas no servidor.
- **Sem autenticação**: como na spec 001, não há login; o nome é apenas informativo para personalizar a resposta.
- **Resposta não incremental**: o orquestrador devolve a resposta completa de uma vez (sem streaming); o chat mostra o indicador de espera até ela chegar.
- **Uso local/demonstração**: o público-alvo é o usuário final da TechNova em ambiente de demonstração; publicação em internet, CDN e domínio próprio estão fora do escopo.
- **Constituição**: o chat não é um agente (não altera a regra de "exatamente 3 agentes"), mas a constituição atual só trata de serviços Python. O plano deve verificar se é necessária uma emenda (ex.: seção de stack do frontend e seus quality gates).
- **Fora do escopo**: upload de arquivos, voz, múltiplas conversas salvas, avaliação das respostas (curtir/não curtir), tema escuro e internacionalização.
