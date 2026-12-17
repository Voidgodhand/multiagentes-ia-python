---
versao: 1.0.0
---
# Base de conhecimento — segurança da informação

> As políticas e os controles atribuídos à TechNova nesta base são fictícios e servem apenas para a
> demonstração. Separe-os das recomendações gerais; não afirme que uma empresa real os implementa.

## Políticas fictícias da TechNova

- Dados protegidos em trânsito com TLS 1.3 e em repouso com AES-256.
- Senhas armazenadas usando hash Argon2id com salt; a empresa nunca solicita senha por e-mail,
  telefone ou chat.
- MFA disponível em todos os produtos por aplicativo autenticador e obrigatório para
  administradores.
- Regra de senha atualmente descrita para a demonstração: mínimo de 12 caracteres e bloqueio após
  cinco tentativas malsucedidas. Não apresente esse valor como recomendação universal atual.
- Backups diários criptografados, com retenção de 30 dias.
- Contato fictício de privacidade: dpo@technova.example.
- Incidentes e e-mails suspeitos: seguranca@technova.example. Programa fictício de divulgação
  responsável: https://technova.example/seguranca.

## Recomendações gerais

### Senhas e autenticação

- Use uma senha longa, aleatória e única para cada serviço; um gerenciador de senhas ajuda a gerar
  e armazenar valores distintos. Não reutilize senhas corporativas em serviços pessoais.
- Como referência atual, o NIST SP 800-63B-4 estabelece pelo menos 15 caracteres para senha usada
  como fator único, recomenda aceitar ao menos 64 caracteres e desaconselha regras de composição
  arbitrárias e troca periódica sem evidência de comprometimento. A CISA recomenda 16 ou mais
  caracteres. Políticas de cada sistema podem variar.
- Ative MFA. Prefira chaves de segurança/passkeys resistentes a phishing quando disponíveis; um
  aplicativo autenticador também acrescenta uma segunda categoria de fator. Nunca compartilhe
  códigos OTP ou códigos de recuperação, inclusive com alguém que se identifique como suporte.
- Se uma senha foi reutilizada, exposta ou enviada a alguém, altere-a no serviço afetado e em outros
  serviços onde foi reutilizada; encerre sessões suspeitas e avise o suporte/segurança.

### Armazenamento e proteção de dados

- Aplicações devem armazenar senhas com função adaptativa de derivação/hash própria para senhas,
  salt único por senha e parâmetros de custo adequados (por exemplo, Argon2id). Não guardar senhas
  em texto puro nem “criptografadas” de modo recuperável; hash não é criptografia reversível.
- Criptografia em trânsito protege comunicação entre partes; criptografia em repouso protege dados
  armazenados. Ela não substitui controle de acesso, gestão de chaves, atualização e monitoramento.
- Aplique menor privilégio, contas individuais, MFA em acessos administrativos e revogação rápida
  de contas e tokens que não são mais necessários.
- Backups devem ser protegidos contra acesso e alteração indevidos e ter restauração testada. O
  período de retenção depende da política aplicável; não presuma o prazo da TechNova para terceiros.

### Phishing e incidentes

- Desconfie de urgência, pedido de credenciais, anexos inesperados e links com domínio diferente.
  Confirme solicitações por um canal conhecido, não pelo contato incluído na mensagem suspeita.
- Não clique, não responda e não abra anexos suspeitos. Reporte ao canal de segurança da organização
  e siga o procedimento interno; preserve a mensagem para análise.
- Se credenciais ou um código foram fornecidos, avise imediatamente a equipe de segurança, altere
  a senha por um canal oficial, revogue sessões/tokens quando possível e ative MFA.
- Se um arquivo suspeito foi executado em dispositivo corporativo, desconecte-o da rede se isso
  puder ser feito com segurança e contate a equipe de resposta. Não apague evidências nem tente
  investigar acessando sistemas sem autorização.

### Privacidade e vulnerabilidades

- Colete e compartilhe apenas dados necessários. Não inclua credenciais, dados pessoais ou conteúdo
  de clientes em capturas, logs ou chamados sem necessidade e autorização.
- Incidentes com dados pessoais, obrigações legais e interpretação da LGPD devem ser encaminhados
  ao encarregado ou à equipe jurídica/privacidade; não prometa conclusão jurídica.
- Pesquise ou teste vulnerabilidades somente em sistemas próprios ou com autorização explícita e
  escopo definido. Use divulgação responsável para reportar falhas.

## Fontes de referência geral

- NIST, SP 800-63B-4: https://pages.nist.gov/800-63-4/sp800-63b.html
- CISA, Secure Our World: https://www.cisa.gov/secure-our-world
- OWASP, Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP, Multifactor Authentication Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html
