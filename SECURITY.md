# Segurança e privacidade

A edição 0.5.0 é para Windows x64. O programa protege o arquivo de histórico e as cópias protegidas pelo usuário. O mecanismo é a [DPAPI do Windows](https://learn.microsoft.com/pt-br/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata), no escopo do usuário. A chave não é distribuída junto com o aplicativo.

## O que precisa de atenção

- Os dados são abertos na memória do processo. Quem tem acesso à sessão do usuário pode ler os dados. Separe as contas do Windows e bloqueie a sessão ao se ausentar.
- Guarde o perfil, as origens e as cópias conforme sua política de proteção. Uma conta diferente, a perda do perfil ou a reinstalação do sistema podem impedir a recuperação. Teste a restauração antes de depender de um backup.
- As exportações comuns, documentos de origem, arquivos antigos, preferências e perfis de limpeza não são criptografados automaticamente por este recurso. Perfis podem revelar cabeçalhos. O programa não realiza apagamento seguro de versões anteriores.
- Excluir um trabalho não remove cópias antigas, arquivos exportados nem arquivos de origem. Revise quem precisa ter acesso e por quanto tempo.
- O programa não oferece certificação de conformidade com a LGPD. Consulte as [orientações da ANPD sobre segurança da informação](https://www.gov.br/anpd/pt-br/centrais-de-conteudo/materiais-educativos-e-publicacoes/guia-vf.pdf) ao planejar o uso com dados pessoais.

## Comunicar um problema

Use o canal privado de segurança do repositório, se habilitado. Caso contrário, peça um canal privado ao mantenedor sem divulgar detalhes sensíveis. Informe a versão em F6, a versão do Windows e um caso reproduzível com dados inventados. Não inclua informações reais, prints de clientes, senhas, arquivos .db, .tap ou .tapbak.


### Limites e privacidade

- A comparação usa texto nas colunas comuns. A ordem das linhas não importa. Espaços externos na chave são ignorados. Uma mudança de formato pode aparecer como alteração. A planilha de diferenças é legível e pode conter identificadores. As colunas autodeclaradas reconhecidas ficam fora dela.
- A central trabalha com os avisos da última limpeza. A edição afeta a cópia em memória. É possível desfazer enquanto a central estiver aberta. Depois de editar, refaça filtros e ordenação. A origem em disco permanece intacta.
- A automação considera os arquivos novos ou modificados na pasta escolhida, sem subpastas. A cada quatro segundos confere tamanho e data. Aguarda duas observações iguais. Só processa o formato esperado pelo perfil. Feche os arquivos antes de copiá-los. Evite bancos em uso e pastas sincronizadas. Um item sinalizado precisa de revisão manual ou de uma nova gravação para entrar na fila. O monitor encerra com a sessão.
- As escolhas de painel duram até fechar o aplicativo. O PDF organiza os grupos em barras e tabelas para impressão. Rótulos extensos podem ser abreviados. Use o Excel para consultar os registros completos. O assistente calcula com a seleção atual, antes dos filtros temporários do painel. Ele não executa comandos, SQL ou código digitado.
- F6 usa a API pública do repositório BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets. e exige a versão estável, nome e endereço esperados e o SHA-256 publicado pelo GitHub. Os arquivos ficam em %LOCALAPPDATA%\Task automation project\atualizacoes. Essa verificação não comprova autoria. Não há assinatura digital. Fora dessa opção, não é preciso acessar o GitHub para tratar planilhas.

### Autodeclaração em Pessoas e RH

Nome social, pronomes e cor ou raça são campos independentes. Selecione apenas os necessários. O programa conserva o nome original em coluna separada, nunca presume a identidade de gênero e permite texto livre ou campo vazio. A opção de nome social permite identificar a pessoa durante a revisão do cadastro. Ninguém é classificado pelo nome, aparência ou endereço.

O [IBGE](https://educa.ibge.gov.br/jovens/materias-especiais/18319-cor-ou-raca.html) usa as categorias branca, preta, amarela, parda e indígena. Outras declarações, como “negra”, permanecem como foram escritas. A [Lei 14.553/2023](https://planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14553.htm) trata de registros trabalhistas específicos. Não presuma que todas as planilhas exigem esses dados.

Origem racial ou étnica é dado pessoal sensível segundo a [LGPD](https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm). Confira finalidade, base legal, acesso e retenção. F8 automático guarda a base inclusive campos desmarcados. As colunas reconhecidas ficam fora dos painéis, dos cálculos do assistente e da comparação. O lote pede revisão individual para essas bases. A exportação comum pergunta antes de incluir esses campos no Excel. Cabeçalhos incomuns e observações em texto livre exigem conferência manual.

### Verificação da Fase 5

No VS Code, execute scripts/verificar_fase5.py com Python 3.12 e as dependências do projeto. Os testes criam bases fictícias temporárias e simulam as respostas do GitHub. Experimente também a interface em Ctrl+E, mude o tema em F1, confira uma linha com F3, exporte uma cópia e abra o PDF. O suporte a leitores de tela e a adequação a diferentes tipos de daltonismo ainda precisam de avaliação com usuários.
