# Task automation project

**Criação e desenvolvimento · [BernardoFerreiraBrito](https://github.com/BernardoFerreiraBrito)**

Aplicativo local para conferir Excel, CSV, TSV, TXT, JSON e bancos locais, corrigir dados e entender os resultados em nove modelos de painel. A ideia é ajudar quem trabalha com cadastros, compras ou vendas a tomar decisões sem montar gráficos do zero.

![Ilustração de um exemplo de vendas, da seleção ao painel](docs/visao.svg)

[Primeiros passos](#primeira-experiência) · [Importar](#como-importar) · [Limpeza](#como-conferir-a-limpeza) · [Painéis](#modelos-e-conferência-dos-números) · [Integração](#integrar-com-outros-sistemas)

## Diagnóstico local de planilhas

1. Selecione um arquivo ou uma tabela. Em **Colunas**, confirme os campos que quer analisar e clique em **Analisar colunas · IA**.
2. Compare **Atual**, **Sugestão** e **Diagnóstico**. Escolha uma linha e altere o tipo pelo menu ou clique em **Usar tipos sugeridos**. A coluna **Ao limpar** mostra suas escolhas. Um número que representa matrícula, código ou conta deve ficar como Texto.
3. Uma coluna pode estar vazia, ser cópia exata de outra ou conter apenas um índice sequencial de exportação. Use **Retirar da cópia** só se ela for dispensável. É possível voltar e escolher **Manter na cópia**. A retirada vale para essa tabela e é verificada novamente na limpeza. Colunas constantes ou quase vazias podem ser úteis e ficam apenas sinalizadas.
4. Se aparecer **Limpezas sugeridas**, confira as contagens estimadas e marque as regras desejadas. Depois, use **Aplicar ajustes → Limpar**. Confira os alertas em **Conferir linhas** e salve um novo Excel.
5. **Ensinar este tipo** é opcional. O programa guarda até 100 combinações de frequências arredondadas e tipos escolhidos, protegidas pela conta do Windows. A memória vale também para outras planilhas com formatos parecidos. Use **Esquecer formatos** para apagá-la. Isso não altera os trabalhos salvos.

### Como o modelo aprende

**A parte comum** vem no ZIP para Windows. O modelo geral 1.1.0 compara os sete vizinhos mais próximos entre 3.252 perfis de doze classes. São 2.800 perfis sintéticos e 452 extraídos de sete bases públicas de estudo. O arquivo contém frequências de formatos e rótulos. As planilhas de origem ficam de fora. O modelo reconhece, por exemplo, medições escritas como 1.234,56 e 1,234.56 e pode sugerir Valor quando só parte dos preços mostra o símbolo da moeda.

**A parte pessoal** só aprende quando você confirma **Ensinar este tipo**. Abra o diagnóstico novamente para conferir a nova sugestão. O motivo distingue uma preferência sua de uma sugestão geral. Pessoas que usam a mesma conta no mesmo computador compartilham essa memória. A edição 0.7.1 lê as preferências salvas pela 0.6.6. As escolhas locais não são enviadas ao projeto nem usadas no treino comum.

**Como todos recebem as melhorias**. A manutenção revisa exemplos públicos e fictícios, testa uma nova base e a inclui em uma edição do aplicativo. Confira a versão em **F6**. A busca por versões é opcional e usa a internet. Abra a pasta da nova edição depois de atualizar. Se o recurso geral estiver danificado, o aplicativo indica o uso dos exemplos sintéticos de reserva. Reinstale o pacote completo para restaurar a base compartilhada.

**Limites do diagnóstico**. O modelo olha até 512 posições distribuídas pela coluna para reconhecer formatos. Os exemplos que você ensina têm prioridade em formatos muito semelhantes. A sugestão de tipo exige confirmação. As classes de e-mail, percentual, horário, sim/não e identificador mantêm o texto original. Formatos raros ou mistos podem escapar da amostra.

Com **Detectar formatos e valores atípicos** ligado, o programa confere os campos da tabela após a limpeza. Procura incompatibilidades com o padrão detectado e valores extremos em grupos de pelo menos 12 números. Usa quartis ou, em faixas constantes, a distância até a mediana. Separa moedas identificadas, séries e arquivos quando essas informações estão disponíveis. Uma ocorrência atípica pode ser legítima. Confira a origem antes de editar. A escolha de um tipo numérico pode deixar uma entrada inválida em branco na cópia e registrá-la como problema.

### Cinco regras opcionais

- **Remover caracteres invisíveis** elimina três marcas de largura zero, incluindo a marca de ordem dos bytes.
- **Ajustar espaços em números** trata casos como 25, 00 e o sinal de menos tipográfico em colunas numéricas.
- **Padronizar domínio de e-mail** conserva a parte anterior ao @.
- **Unificar grafias de categorias** usa a maioria absoluta entre variantes de caixa de uma mesma palavra em campos como Setor e Categoria. Em empate mantém os textos.
- **Esvaziar marcadores de erro** troca códigos de erro de planilha como #REF! e #DIV/0! por campos vazios na cópia. Pode afetar a remoção de linhas em branco ou repetidas. Confira os originais.

### Bases maiores

CSV, TSV e TXT são lidos em blocos de 16.384 registros. A prévia limita a exibição a 100 linhas. O processamento mantém a tabela final, a cópia e os avisos em memória. O tamanho viável depende de colunas, textos, quantidade de erros e memória livre. O histórico protegido tem limite próprio de 128 MB. Confira a mensagem de salvamento e o limite de linhas do Excel antes de exportar.

Para testar no VS Code, execute **scripts/verificar_aprendizado.py** e **scripts/verificar_hibrido.py** com o Python do projeto. O teste de 18 mil linhas coloca erros depois do primeiro bloco. O teste de memória usa uma pasta temporária.

## Quando aparecer um aviso

Na prévia, clique em **Conferir linhas**. A faixa indica quantas linhas precisam de atenção. Uma mesma linha pode ter vários avisos. Na central, filtre pelo motivo para ver o arquivo, a posição de origem, a coluna e a orientação. **Corrigir e validar** refaz a limpeza na cópia e remove os filtros da exportação. **Desfazer** recupera o valor anterior. O arquivo de entrada permanece intacto.

Se o valor de uma venda vier como “a confirmar”, a conversão para número pode deixá-lo em branco. Essa venda pode entrar na contagem e ficar fora da soma. Procure o valor correto na fonte antes de editar. Um subtotal junto dos itens, por outro lado, pode aumentar a soma indevidamente. Confira a área no Excel com F7.

Durante a exportação, consulte os avisos antes de filtrar. Depois de salvar, a prévia e os indicadores consideram o recorte escolhido. O Excel registra as orientações no **Resumo** e o detalhe na aba **Linhas com problema**, antes de filtrar. Os avisos internos de revisão ficam fora das cópias HTML e PDF.

A opção **Avisar sobre lacunas e inconsistências** também aponta uma possível mistura de formatos quando uma coluna de texto tem ao menos dez campos preenchidos e 90% ou mais parecem números. O programa mantém o texto para conferência. Essa regra é um indício, não mede a precisão da tabela. Quando uma informação parece válida, compare com um cadastro de referência usando F11.

## Correções em lote

1. Depois de **Limpar**, abra **Conferir linhas** ou **F11 → Central de inconsistências**. A central aberta pelo relatório ou pela exportação é de consulta. Para editar, volte à janela principal.
2. Filtre pelo motivo ou mantenha **Todos os motivos**. Clique em **Corrigir em lote**. A seleção inclui todas as páginas do filtro. Se você abriu a central depois de filtrar uma exportação, as sugestões respeitam as linhas selecionadas na abertura.
3. **Ajustes de formato** procura números com espaços indevidos, sinais de menos tipográficos e datas com separadores irregulares. Por exemplo, transforma “100, 35” em “100,35”. Uma data impossível continua em revisão. Para datas ambíguas, indique **Dia / mês** ou **Mês / dia** somente se a mesma ordem servir para todos os arquivos selecionados.
4. Em vendas com quantidade, preço unitário e total reconhecidos, a opção de calcular totais vazios começa desligada. Só marque se preço × quantidade representar o total sem nenhum outro ajuste. Totais preenchidos, inclusive os divergentes, ficam como estão. Revise valores com moedas diferentes separadamente.
5. Para trocar o mesmo erro repetido, marque um exemplo em **Por linha**, entre em **Corrigir em lote** e escolha **Substituir valores iguais**. Digite o valor verificado. O lote considera a mesma coluna, o mesmo motivo e o mesmo valor de origem. Campos em branco contam como iguais. Evite preencher dados pessoais em massa. CPFs e identificadores comuns exigem conferência individual.
6. Clique em **Aplicar tudo**. O programa valida o lote e pede confirmação. Para examinar primeiro até 20 exemplos, use **Ver prévia**. Se mudar uma opção, a próxima confirmação usará um novo cálculo. Confira a quantidade de células e os avisos restantes. Quando uma regra de limpeza remover linhas, a confirmação também informará quantas.
   - **Deixar em branco campos ilegíveis e marcadores de erro** é opcional. Depois de tentar corrigir números e datas, o aplicativo pode apagar da cópia os conteúdos que continuarem ilegíveis e marcadores de erro em texto. Essa opção não completa CPFs nem resolve datas ambíguas. Campos em branco podem gerar avisos de ausência. O valor desconhecido não vira zero.
   - Se não houver correção aplicável, o programa explica o motivo. Para digitar valores confirmados, volte à aba **Por linha**.
7. **Desfazer** recupera o lote inteiro. As últimas dez ações ficam disponíveis enquanto a central estiver aberta. Após corrigir ou desfazer, refaça os filtros e salve um novo Excel. A correção não regrava o arquivo de origem nem uma exportação anterior.

## Moedas e períodos

1. Em **Conferir**, verifique o tipo das colunas. **Data EUA** lê 03/04/2025 como 4 de março. **Data BR** e **Data Europa** leem 3 de abril. No automático, o programa busca datas que só admitem uma das duas ordens, por arquivo e padrão. Com um título em português e sem outra evidência, pressupõe dia primeiro. Com um título genérico em inglês, uma data ambígua fica para revisão. Ano primeiro, como 2025-04-03, evita essa dúvida.
2. Use títulos como **Lucro**, **Lucro líquido**, **Profit**, **Net Profit**, **Faturamento** ou **Revenue**. Informe a unidade no título, como **Lucro (EUR)**, no valor, como **US$ 1,234.56**, ou em uma coluna **Moeda** ou **Currency**. Prefira o código de três letras. Em uma fonte única, se só uma moeda aparece na coluna, o programa usa essa unidade nos números sem símbolo. Se a única sigla for USD, ele interpreta $ como USD nessa coluna. Selecione a coluna Moeda junto dos valores para declarar a unidade em cada linha. Símbolos como $ ou ¥ sozinhos podem representar países diferentes. A lista de códigos fica em [moedas.py](scripts/moedas.py).
3. Com **Converter valores** ativo, confira as colunas auxiliares de moeda. Uma célula vazia fica sem valor. Um conflito entre a sigla e o símbolo gera um aviso. Em **Relatório**, selecione **Moeda** para isolar uma unidade. Somar moedas diferentes exigiria uma taxa e uma data de câmbio. O aplicativo não realiza essa conversão. O cartão de lucro depende dos valores já informados pela empresa.
4. **Agrupar datas** começa em **Mensal**. **Trimestral** usa janeiro a março, abril a junho, julho a setembro e outubro a dezembro. **Semestral** usa janeiro a junho e julho a dezembro. Escolha o ano e o intervalo em **Período**. Meses sem registro geram um aviso de cobertura. Registros sem data válida ficam em **Sem data**. As séries do Banco Central preservam cada observação.
5. **Personalizar** permite escolher gráficos manualmente ou restaurar o modo automático. Linhas mostram evolução no tempo. Para categorias, experimente barras, colunas ou rosca. Com valores negativos ou todos iguais a zero, a rosca dá lugar às barras. Comparações de preços e séries do Banco Central têm apresentação própria.
6. **R$ 6 tri** significa R$ 6.000.000.000.000,00. A abreviação arredonda somente o que aparece na tela ou no cartão exportado. Use **F2** no painel ou desative **Abreviar valores grandes** antes da apresentação para ver o número completo.

### Quando o total parece exagerado

Com **Avisar sobre lacunas e inconsistências**, confira subtotais e pedidos em mais de um arquivo. O aplicativo também destaca valores absolutos a partir de um trilhão ou que atendam a três critérios simultâneos. O valor absoluto alcança 1.000, corresponde a pelo menos 100 vezes a mediana das magnitudes na mesma unidade e há cinco ou mais valores preenchidos diferentes de zero. A conferência do Banco Central separa as séries.

**Conferir linhas → Retirar do painel** retira a linha inteira deste painel e de suas exportações. **Reincluir** restaura as linhas retiradas. Essa escolha é temporária e preserva o Excel. Um lançamento grande pode ser legítimo. Compare com o documento do pedido antes de apresentar.

## Recursos de leitura e conferência

- Ao abrir ou juntar arquivos, acompanhe a etapa atual. Uma mensagem simples aparece nas tarefas demoradas. Os botões principais ficam bloqueados até a conclusão. No modo iniciante, o próximo botão recebe destaque. O alto contraste mantém a indicação sem pulsar.
- Em **Conferir**, revise as datas. Use **Data BR** ou **Data Europa** para dia/mês, **Data EUA** para mês/dia e **Data Excel** para números de série do calendário de 1900. Sem indicação suficiente, o modo automático pode deixar datas para revisão. Para manter horas, escolha **Texto**.
- Ao limpar, marque **Avisar sobre lacunas e inconsistências**. Veja no **F11** os campos sem informação, possíveis devoluções, códigos repetidos e diferenças entre quantidade × preço e total. Descontos e brindes podem explicar alguns alertas.
- Em **F11 → Comparar versões → Validar com referência**, selecione um cadastro correto, a aba e a chave. A referência deve ter um identificador único por registro. Confira valores diferentes, códigos ausentes e duplicatas. A comparação não edita os arquivos.
- Os modelos leem vários títulos em inglês. Confira a moeda antes de somar. O programa não consulta câmbio. Use a mesma unidade de tempo no prazo e na taxa de juros.

## O que experimentar nesta edição

1. **F9 · Assistente local**. Depois de limpar vendas com data e vendedor, pergunte “Quanto vendi em janeiro?” e, em seguida, “E por vendedor?”. Para comparar períodos, use “Compare janeiro e fevereiro”. Se houver vários anos, indique o ano. Pergunte “Como calculou?” para conferir a conta. Limpe a conversa para começar de novo.
2. **F11 → Integração com sistemas → Gerar exemplo fictício**. Escolha uma pasta privada. Em **Selecionar dados e layout**, abra primeiro movimentos.txt e depois layout.json. Confira duas linhas, a conta 00000007 e o saldo de R$ 1.234,55. O primeiro movimento vale R$ 1.234,56 e o segundo desconta um centavo.
3. **F6** mostra a edição e a autoria. Use a opção de atualização se quiser consultar o GitHub. A leitura, o assistente e a integração funcionam no computador.

O assistente reconhece frases curtas, usa exemplos fictícios e consulta os indicadores disponíveis. A comparação usa os valores exibidos no painel. Confira o período da resposta. A conversa é temporária e não aciona alterações nos dados. A interpretação tem limites de vocabulário e de filtros.

## Salários, valores e horários

1. Em **Conferir**, confira se a remuneração está como **Valor**. Ative a conversão de valores para gravar células numéricas no Excel. Informe a moeda no título, como Salário (USD), na célula ou em uma coluna Moeda.
2. Sem indicação de moeda, o programa usa R$ como padrão para salários. A planilha informa esse padrão no resumo. Revise a unidade antes de comparar salários. Não há conversão de câmbio.
3. O Excel em português do Brasil mostra quatro mil reais como **R$ 4.000,00**. Os separadores seguem a região do computador. Um texto salarial como 4.00000 precisa de confirmação. O valor original fica em **Linhas com problema** e a média desconsidera a pendência.
4. Se a célula já for numérica, o leitor recebe o número salvo. Não é possível reconstruir dígitos ou separadores que a origem já descartou.
5. O diagnóstico sugere manter períodos e instantes em texto. Se a coluna de data for padronizada, a cópia conserva os horários na coluna com sufixo _com_hora.

## Versão 0.7.1 para Windows x64

Use **F1** para alto contraste, letras maiores e a opção de lembrar ajustes neste computador. **F2** descreve a etapa, **F3** lê a linha da prévia e **F10** abre o menu de ações. O funcionamento com leitores de tela externos precisa de validação adicional.

## Ferramentas para o dia a dia

| Onde | Como usar |
|---|---|
| **F11 · Comparar versões** | Abra a base atual, escolha a anterior e selecione uma chave única, como matrícula. Confira registros incluídos, removidos e alterados. Salve as diferenças em Excel. |
| **F4 · Favoritar** | Salve um perfil e marque como favorito. Em F11, aplique e limpe com um clique quando os cabeçalhos e a aba forem compatíveis. |
| **F11 · Central de inconsistências** | Depois de limpar, corrija uma célula ou um lote na cópia. Confira o resultado antes de exportar. |
| **F1 · Daltonismo** | Use o tema claro ou escuro em azul e âmbar. Valores, legendas, avisos em texto e tabelas complementam as cores. |
| **Pessoas ou Recursos Humanos** | Abra Limpeza ou F11 para incluir campos autodeclarados. Use apenas as respostas da própria pessoa. |
| **F11 · Automação por pasta** | Ative um perfil em uma pasta privada. Acompanhe as novas cópias no próprio aplicativo. |
| **Relatório** | Personalize cartões, gráficos e cores. Salve em HTML ou PDF. |
| **F9 · Assistente local** | Pergunte “Quantas linhas?”, “Soma de Total” ou “Campos vazios”. As contas são feitas localmente por regras. |
| **F6 · Atualizações** | Se quiser, ative a busca e a instalação de novas versões do GitHub em pasta separada. A abertura continua manual. |

### Limites e privacidade

- A comparação usa texto nas colunas comuns. A ordem das linhas não importa. Espaços externos na chave são ignorados. Uma mudança de formato pode aparecer como alteração. A planilha de diferenças é legível e pode conter identificadores. As colunas autodeclaradas reconhecidas ficam fora dela.
- A central trabalha com os avisos da última limpeza. A edição afeta a cópia em memória. É possível desfazer enquanto a central estiver aberta. Depois de editar, refaça filtros e ordenação. A origem em disco permanece intacta.
- A automação considera os arquivos novos ou modificados na pasta escolhida, sem subpastas. A cada quatro segundos confere tamanho e data. Aguarda duas observações iguais. Só processa o formato esperado pelo perfil. Feche os arquivos antes de copiá-los. Evite bancos em uso e pastas sincronizadas. Um item sinalizado precisa de revisão manual ou de uma nova gravação para entrar na fila. O monitor encerra com a sessão.
- As escolhas de painel duram até fechar o aplicativo. O PDF organiza os grupos em gráficos e tabelas para impressão. Rótulos extensos podem ser abreviados. Use o Excel para consultar os registros completos. O assistente calcula com a seleção atual, antes dos filtros temporários do painel. Ele não executa comandos, SQL ou código digitado.
- F6 usa a API pública do repositório BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets. e exige a versão estável, nome e endereço esperados e o SHA-256 publicado pelo GitHub. Os arquivos ficam em %LOCALAPPDATA%\Task automation project\atualizacoes. O atualizador confere a integridade do ZIP. A verificação da prova de origem é separada. O EXE desta edição ainda não tem assinatura de editor para Windows. Fora dessa opção, não é preciso acessar o GitHub para tratar planilhas.

### Autodeclaração em Pessoas e RH

Nome social, pronomes e cor ou raça são campos independentes. Selecione apenas os necessários. O programa conserva o nome original em coluna separada, nunca presume a identidade de gênero e permite texto livre ou campo vazio. A opção de nome social permite identificar a pessoa durante a revisão do cadastro. Ninguém é classificado pelo nome, aparência ou endereço.

O [IBGE](https://educa.ibge.gov.br/jovens/materias-especiais/18319-cor-ou-raca.html) usa as categorias branca, preta, amarela, parda e indígena. Outras declarações, como “negra”, permanecem como foram escritas. A [Lei 14.553/2023](https://planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14553.htm) trata de registros trabalhistas específicos. Não presuma que todas as planilhas exigem esses dados.

Origem racial ou étnica é dado pessoal sensível segundo a [LGPD](https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm). Confira finalidade, base legal, acesso e retenção. F8 automático guarda a base inclusive campos desmarcados. As colunas reconhecidas ficam fora dos painéis, dos cálculos do assistente e da comparação. O lote pede revisão individual para essas bases. A exportação comum pergunta antes de incluir esses campos no Excel. Cabeçalhos incomuns e observações em texto livre exigem conferência manual.

### Verificação da Fase 5

No VS Code, execute scripts/verificar_fase5.py com Python 3.12 e as dependências do projeto. Os testes criam bases fictícias temporárias e simulam as respostas do GitHub. Experimente também a interface em Ctrl+E, mude o tema em F1, confira uma linha com F3, exporte uma cópia e abra o PDF. O suporte a leitores de tela e a adequação a diferentes tipos de daltonismo ainda precisam de avaliação com usuários.


## Fase 3 em avaliação

Para testar, use **Ctrl+E** na janela principal. Escolha um dos cinco exemplos e clique em **Limpar → Relatório**. Compare os indicadores com a tabela abaixo. Altere um mês e um grupo, limpe os filtros e salve o HTML. Os modelos usam os campos marcados. Se a sugestão não servir, escolha outro modelo no menu à esquerda.

| Modelo | O que cada linha representa | Resultado do exemplo sem filtros |
|---|---|---|
| Estoque | Uma posição por produto e depósito, com Estoque atual, Estoque mínimo e Custo unitário | 55 unidades, 2 posições abaixo do mínimo, 1 sem saldo, R$ 5.220,00 em estoque |
| Recursos Humanos | Um vínculo com Departamento, Cargo, Situação, Admissão e Salário | 6 vínculos, 4 ativos, 3 departamentos, salário médio de R$ 5.000,00 |
| Comercial | Uma oportunidade com Etapa, Valor da proposta, Vendedor, Canal e Data de abertura | 6 oportunidades, R$ 3.900,00 em aberto, R$ 7.000,00 ganhos, 66,67% de conversão |
| Educação | Uma avaliação com Turma, Disciplina, Nota final e Resultado | 6 avaliações, média 7,50 e 4 aprovações entre 5 decisões, ou 80% |
| Logística | Uma remessa com Entrega prevista, Entrega realizada, Frete e Transportadora | 6 remessas, 5 entregas realizadas, 3 no prazo, R$ 400,00 de frete |

O estoque usa o último inventário válido da seleção. Cada data deve representar um inventário completo. Sem data, use apenas uma posição por produto e depósito. O valor é o saldo multiplicado pelo custo unitário. Em RH, cada vínculo ocupa uma linha e a média salarial inclui todos os salários informados. Em Comercial, a conversão divide ganhos por ganhos mais perdas. Para analisar vendas efetivadas, selecione Vendas. Em Educação, use notas na mesma escala. A taxa é calculada sobre resultados informados de aprovado e reprovado. A logística compara somente pares válidos de datas, contando a entrega no dia previsto como pontual. Uma coluna ausente pode deixar um indicador indisponível.

### F5 · Importar SQL

1. Em **SQL**, escolha SQLite para abrir um arquivo local ou PostgreSQL para consultar um servidor na própria máquina. O aplicativo não instala nem inicia um serviço.
2. Para PostgreSQL, a versão Windows procura a biblioteca oficial libpq.dll em Arquivos de Programas/PostgreSQL/versão/bin. Use uma instalação x64 com o serviço local ativo e uma conta com leitura na tabela desejada. Preencha banco, porta, usuário e senha. Não informe endereços de rede. A conexão é fixa em 127.0.0.1 e a porta sugerida é 5432.
3. Escolha **Listar tabelas**, selecione uma tabela comum e, se desejar, uma coluna para o filtro de igualdade. Digite o valor como aparece no banco. A comparação é textual e exata. Para ver tudo, deixe **Todas as linhas**.
4. Use **Conferir até 20 linhas** e **Importar todas as linhas da seleção**. A importação faz uma nova leitura. Alterações entre as duas consultas podem mudar os resultados. A posição da linha é a ordem recebida, que pode variar. Preserve a chave de cada registro.
5. O programa abre os dados em memória, sem CSV intermediário. A conexão é fechada a cada consulta. O aplicativo não guarda a senha no histórico. O modo automático em F8 armazena os dados importados. Se a tabela for grande, selecione um grupo antes de importar. O PostgreSQL tem limite de 15 segundos por consulta.

O seletor trabalha com uma tabela por vez. Não recebe comandos SQL livres nem permite editar o banco. Para testar SQLite sem um banco pessoal, use o gerador scripts/gerar_exemplos_importacao.py e procure exemplo.sqlite3 na pasta indicada. Também é possível continuar usando **Selecionar** para SQLite.

### F9 · Assistente local

Pressione **F9** para conversar com a planilha. As perguntas usam regras locais e cálculos programados. O assistente compartilha o modelo de formatos de **Analisar colunas · IA**. Ele mostra as sugestões para você escolher. Use **Aplicar opções marcadas** e depois **Limpar**.

Depois de limpar, **F9** também apresenta uma interpretação dos indicadores da base do relatório, antes dos filtros interativos. Essa leitura usa toda a base do painel e considera o recorte exportado quando houver. O recurso não completa dados ausentes e não garante a validade de cada linha.

Para conferir esta etapa no VS Code, execute **scripts/verificar_fase3.py**. Os testes incluem uma tabela SQLite fictícia, a interface, os exemplos, o histórico e o HTML. Não exigem PostgreSQL nem credenciais.

### Onde ficam os dados

Por padrão, o histórico fica **desativado**. As tabelas são tratadas em memória. Você pode exportar um Excel ou HTML sem ativar o histórico. Os arquivos SQLite escolhidos como fonte continuam sendo abertos só para leitura.

### Histórico local com F8

1. Experimente com **Ctrl+E** e escolha um exemplo fictício de vendas. Clique em **Limpar**.
2. Pressione **F8**, escolha **Manual**, clique em **Aplicar modo** e leia a confirmação. Dê um nome e use **Salvar cópia**.
3. Feche e abra novamente o programa. Em **F8**, selecione o trabalho e use **Reabrir**. Você pode revisar a limpeza, exportar ou abrir o relatório sem localizar a planilha original.
4. **Excluir cópia** pede confirmação. Remove também os registros de limpeza e painel dessa cópia. A prévia aberta, os arquivos de origem e os resultados exportados continuam onde estavam.

| Modo | Quando o programa grava |
|---|---|
| Desativado | Não grava novos trabalhos. Os anteriores podem ser reabertos ou excluídos. |
| Manual | Somente ao usar **Salvar cópia**. Cada gravação cria um trabalho separado. |
| Automático | Ao ativar com uma tabela aberta e em cada importação, inclusive exemplos e trocas de tabela. A limpeza, a exportação e o painel atualizam o trabalho da sessão. O processamento de pastas em lote (F4) fica fora do histórico. |

O modo escolhido vale para as próximas execuções na mesma conta do Windows. Ao reabrir, a cópia anterior é preservada. No modo automático, uma nova limpeza, exportação ou alteração do painel pode gerar outra cópia. Se havia um recorte exportado, ele é usado no relatório e na próxima exportação. Para voltar à base toda, clique em **Limpar**.

**O que é guardado** inclui o conteúdo da tabela importada, inclusive colunas desmarcadas, CPFs e valores anteriores à limpeza. O histórico também pode incluir as linhas tratadas, as exportadas, nomes de arquivos, opções, ocorrências, filtros e indicadores do painel. Para atualizar os dados depois de uma mudança no arquivo de origem, importe-o novamente.

### Proteção do histórico e recuperação

O banco fica em %LOCALAPPDATA%\Task automation project\banco\task_automation.db. Use **F8 → Local do banco** para conferir o caminho. O salvamento inicial vem desativado. A edição 0.7.1 cria o histórico protegido com a conta do Windows. Use o aplicativo para consultar o banco.

**Ao atualizar da versão 0.3.0 ou anterior**, feche as edições antigas e abra a versão nova. Se o banco já estava protegido, o F8 exibe o estado. Se aparecer **Proteger histórico**, o programa pausa novas gravações até você confirmar. A migração verifica o banco, cria uma cópia criptografada Antes_da_migracao com extensão .tapbak, abre e compara a cópia com o original e substitui o banco. O modo anterior é preservado. As versões antigas não abrem o histórico convertido.

**Em F8 → Segurança e cópias** estão as seguintes ações.

| Ação | Resultado |
|---|---|
| Criar backup protegido | Grava um .tapbak novo com todos os trabalhos e a configuração de salvamento. |
| Verificar backup sem restaurar | Confere a abertura, a estrutura e a quantidade de trabalhos sem substituir o histórico. |
| Restaurar histórico | Substitui todo o histórico após a confirmação. Havendo um banco protegido, guarda uma cópia anterior na pasta do banco. Confira o modo de salvamento restaurado. |
| Proteger cópia de arquivo | Cria uma cópia .tap de XLSX, CSV, TSV, TXT, JSON ou HTML. O original continua legível. |
| Recuperar documento protegido | Cria um documento legível com a extensão original. Escolha um nome novo e uma pasta privada. |

A proteção é vinculada à conta do Windows. Use a mesma conta neste computador. Uma sessão aberta pode acessar os dados. Trocar de conta ou reinstalar o Windows pode impedir a recuperação, inclusive dos backups. Guarde suas fontes de forma adequada. O histórico inteiro é processado em memória e regravado nas alterações. A edição suporta até 128 MB por banco ou arquivo protegido. Para bases maiores prefira o modo Manual e uma seleção menor de dados.

Para testar, crie uma cópia manual de um exemplo fictício. Use **Criar backup protegido** e depois **Verificar backup sem restaurar**. Compare a contagem antes de fazer qualquer restauração. Para testes automatizados, execute scripts/verificar_seguranca.py no VS Code com Python 3.12 no Windows. Ele usa bancos temporários.

### Como uma função em Python pode ler a última tabela tratada

Em um arquivo Python na mesma pasta de app.py, use a classe de scripts/banco_local.py. Ela abre a conexão somente pelo tempo necessário e entrega os dados como tabelas do pandas.

~~~python
from scripts.banco_local import BancoLocal

banco = BancoLocal()
# A lista está ordenada da atualização mais recente para a mais antiga.
for item in banco.listar():
    if item["etapa"] in ("Limpo", "Exportado"):
        trabalho = banco.carregar(item["id"])
        tabela = trabalho["dados_tratados"]
        print("Quantidade de linhas tratadas", len(tabela))
        break
else:
    print("Ainda não há uma limpeza salva.")
~~~

Para validar em um ambiente com as dependências instaladas, abra scripts/verificar_historico.py no VS Code e clique em **Executar arquivo Python**. O teste usa arquivos fictícios e uma pasta temporária.

### Outras pastas locais

- O novo destino sugerido para Excel é a pasta **Task automation project/Exportacoes** dentro da pasta do usuário. A pasta é criada ao usar Exportar. Você pode escolher outro destino.
- Se usou uma versão antiga, procure também **Aplicativo/dados/saida** na pasta extraída. Não há transferência automática de arquivos.
- No Windows os perfis ficam em **%LOCALAPPDATA%/Task automation project/perfis**. As preferências opcionais ficam em **acessibilidade.json** na pasta superior. São configurações particulares, separadas do código.

### Escolher uma área no Excel

Pressione **Ctrl+E**, escolha **Excel com duas tabelas** e confira as áreas propostas. A3:D5 contém duas vendas com total de R$ 19,50. A9:D11 contém dois cadastros. Use uma área por vez. Pressione **F7** para trocar. Para informar outro intervalo, digite os endereços inicial e final, clique em **Ver prévia** e depois em **Usar esta área**. Inclua os nomes das colunas e deixe os totais e notas de fora. Confira sempre as sugestões, pois a separação automática pode falhar.

A prévia dessa janela mostra até quatro registros e 50 colunas. A importação usa a área completa escolhida. Os nomes duplicados ganham sufixos. A aba de problemas conserva a linha original. Em lotes, o aplicativo sinaliza os casos que exigem confirmação. Abra cada um individualmente para escolher a área.

## Outros exemplos

1. Extraia o ZIP inteiro e abra **Task automation project.exe**. Pressione **Ctrl+E** e escolha **Comparar TXT e TSV**.
2. No menu **Arquivo**, abra **loja.txt**. A prévia deve mostrar quatro linhas. Clique em **Limpar**. Uma linha vazia e uma duplicada devem sair.
3. Clique em **Exportar** e escolha um novo nome. Confira os códigos 001 e 002 na aba **Dados limpos**. No **Relatório**, confira duas vendas, R$ 19,50 de faturamento e R$ 9,75 de ticket médio. O cálculo usa 3 unidades de R$ 2,50 e 4 de R$ 3,00.
4. Repita em **loja.tsv**. Os arquivos representam a mesma loja e devem produzir os mesmos resultados. Teste cada um separadamente.

## Primeira experiência

No Windows, extraia todo o ZIP portátil para uma pasta sua e abra **Task automation project.exe**. Mantenha a pasta Aplicativo junto do executável. A edição portátil não precisa de instalação adicional para abrir os painéis.

1. Clique em **Experimentar com dados fictícios** ou pressione **Ctrl+E**. Escolha um exemplo ou use **Comparar Excel, CSV, JSON e SQLite**. As quatro cópias têm a mesma base de vendas. Alterne entre elas pelo menu Arquivo. Não é preciso juntá-las.
2. Confira o modelo sugerido e as colunas na prévia. Para dados próprios, use **Selecionar**, escolha a aba ou tabela e clique em **Conferir**.
3. Clique em **Limpar** e depois em **Relatório**. O painel usa as colunas marcadas. Você pode trocar o modelo na janela principal.
4. Use **Agrupar por** para escolher o campo e **Filtrar grupo** para escolher o valor. No Financeiro, escolha o mês inicial em **De** e o final em **Até**. Sem mês inicial entram todos os meses. **Limpar filtros** restaura a visão inicial.
5. Desmarque **Gráficos** para priorizar tabelas. Os gráficos resumem até cinco grupos ou oito meses recentes. As tabelas mantêm os resultados completos. F2 ajuda na leitura e Esc fecha o painel.
6. **Salvar HTML** grava os indicadores, gráficos, filtros e avisos da seleção. O resumo da limpeza fica disponível em **Antes e depois** e na aba **Resumo** do Excel. Abra a cópia no navegador, mesmo sem internet. Para mudar os filtros, volte ao aplicativo. Para um PDF use Ctrl+P no navegador.

**Exportar** é opcional. Se você salvar primeiro a planilha, o painel respeita o filtro da exportação. A revisão da limpeza permanece completa. Ao editar o arquivo de origem depois de abri-lo, selecione-o novamente e refaça a limpeza.

## Como importar

| Formato local | O que escolher em Aba ou tabela |
|---|---|
| Excel (.xlsx) | A aba e, quando necessário, uma área retangular com os cabeçalhos na primeira linha da área. Fórmulas precisam de um resultado já salvo pelo editor. |
| CSV (.csv), TSV (.tsv) e TXT (.txt) | Uma tabela por arquivo. Aceita tabulação, barra vertical, vírgula ou ponto e vírgula. Use UTF-8 ou Latin-1. |
| JSON (.json) | Uma lista de registros ou um objeto com listas nomeadas, como Vendas e Pessoas. Campos internos usam um ponto no nome. |
| SQLite (.sqlite, .sqlite3, .db) | Uma tabela comum em um banco local existente. O programa abre o banco em modo de leitura. |

Para testar, clique em **Experimentar com dados fictícios** e escolha **Comparar Excel, CSV, JSON e SQLite**. Cada formato contém 9 linhas de vendas antes da limpeza e 7 depois. No Excel, JSON e SQLite há ainda a opção Pessoas, com 8 linhas antes e 6 depois. Mudar de arquivo ou tabela reinicia a prévia e exige uma nova limpeza. O programa lembra a tabela escolhida para cada arquivo na seleção atual.

No texto delimitado, a primeira linha precisa ter os nomes das colunas. Use **Separador** para corrigir a divisão e confira a prévia antes de limpar. Se duas divisões parecerem possíveis, a janela mostra os cabeçalhos e aguarda sua escolha. No lote, confira esses arquivos separadamente. A escolha manual só vale para aquele arquivo na seleção atual. Frases sem colunas e textos de largura fixa ficam fora desse leitor. Use aspas duplas quando um valor incluir o próprio separador ou uma quebra de linha.

Use **Juntar arquivos compatíveis** quando os nomes das colunas coincidirem. A ordem pode mudar. Se houver várias tabelas e nenhuma tiver o nome escolhido, selecione a desejada em cada fonte antes de juntar. No lote, o perfil pode exigir uma aba ou tabela pelo nome. Sem essa regra, o lote lê a primeira tabela de cada arquivo. Confira o nome na amostra. CSV, TXT e TSV têm uma única tabela por arquivo.

A prévia mostra até 100 linhas. A limpeza considera todas as linhas da tabela aberta. O JSON é carregado inteiro para conferir a estrutura. Um objeto isolado vira uma linha, listas dentro de um registro exigem separar tabelas antes da leitura e metadados da raiz ficam em uma tabela separada. SQLite não exige servidor. O leitor não executa arquivos .sql nem conecta a serviços externos. Views, tabelas virtuais e campos binários ficam fora deste leitor. Use uma cópia consistente do banco. Arquivos auxiliares de coordenação podem ser criados pelo SQLite. A coluna linha nas ocorrências de JSON e SQLite representa a posição do registro na leitura, começando em 1.

## Como conferir a limpeza

Antes de concluir a exportação individual ou de cada planilha do lote, o programa reabre o Excel temporário. Compara as três tabelas com os dados preparados para gravação. Se houver diferença, interrompe essa exportação e preserva a cópia anterior. Isso verifica a gravação. Ainda é preciso conferir se os tipos e as regras escolhidos fazem sentido para sua planilha.

- CNPJ, CPF e CEP com máscara numérica explícita no Excel mantêm os zeros indicados por ela. Use Texto para códigos longos. A conversão de números com mais de 15 algarismos significativos é interrompida para evitar perda de precisão. Usar Texto preserva os dígitos disponíveis na origem, sem recuperar os já perdidos antes da importação.
- A coluna **linha** na aba de problemas aponta para a primeira linha física de cada registro de texto, inclusive após observações com várias linhas. O Excel guarda as quebras de linha no formato padrão de uma única quebra por linha.

- **Antes e depois** permite conferir células e linhas removidas. As caixas da limpeza controlam quais regras são aplicadas. Os exemplos validam casos conhecidos, não qualquer regra de negócio.
- Por padrão, as datas inválidas ficam sinalizadas e visíveis. Datas brasileiras e ISO válidas são exibidas em dia/mês/ano. A exportação grava as datas de calendário válidas a partir de 1900 como datas do Excel. A coluna Data não preserva horários. Escolha Texto se precisar deles.
- Sem símbolo monetário, um único ponto representa a parte decimal, como em 1.234. No padrão brasileiro com símbolo, R$ 1.234 representa mil duzentos e trinta e quatro. Confira números ambíguos antes de exportar. Códigos e documentos devem ficar como texto.
- Com **Validar CPFs e recuperar zeros iniciais**, uma sequência com 9 ou 10 dígitos recebe zeros à esquerda apenas se os dois dígitos verificadores já presentes conferirem. A contagem aparece no resumo. Um CPF com 11 dígitos incorretos continua inválido. O cálculo não comprova a identidade do titular.
- O mesmo CPF pode aparecer em várias vendas. A repetição, sozinha, não gera pendência nem elimina uma linha. A coluna auxiliar de repetição no Excel e o indicador no painel de Pessoas são informativos. Ao abrir um trabalho antigo, use **Limpar** para recalcular os zeros com a nova regra.

### Revisão opcional de RH

Para cadastros com matrícula e cargo, departamento, salário ou data de admissão, abra **Limpeza**, marque **Revisão de RH por matrícula** e leia a confirmação. Mantenha as demais regras ativas para testar o conjunto completo. O perfil é opcional e usa convenções brasileiras. Confira a adequação antes de usar em outro conjunto de dados.

Com a revisão, o aplicativo organiza e-mails e telefones brasileiros, UF e categorias conhecidas. TI e RH podem ser expandidos para os nomes dos departamentos. Se uma coluna tiver uma única grafia acentuada para uma categoria, essa grafia pode ser usada nas outras ocorrências. A validação de CPF usa a mesma regra de recuperação de zeros das demais planilhas.

E-mails com estrutura inválida e, de acordo com as caixas selecionadas, CPFs inválidos, datas impossíveis, nascimentos futuros ou acima de 120 anos e salários não positivos ficam em branco na cópia com o original na aba de problemas. A opção de duplicatas consolida registros equivalentes por matrícula depois da padronização. Registros conflitantes permanecem para conferência.

## Modelos e conferência dos números

- **Pessoas** mostra cadastros, qualidade do CPF e preenchimento. Com Departamento, Cargo, Situação e Data de admissão também é possível analisar equipes. Uma linha representa um cadastro. Um CPF válido também pode ser repetido. O exemplo tem seis cadastros, quatro válidos, dois inválidos e dois marcados como repetidos.
- **Financeiro** compara cotações ou calcula juros de acordo com os campos disponíveis. As regras estão abaixo.
- **Vendas** usa o Total por linha, contando IDs distintos preenchidos. Sem ID, cada linha vale uma venda. Sem Total, usa Quantidade (também Qtd, Qtde ou Quant) multiplicada pelo Valor unitário, com arredondamento por linha. Se houver ID em branco, o valor da linha entra no faturamento e o painel avisa que a contagem usa só IDs preenchidos. O exemplo tem R$ 6.058,60 em sete vendas, uma sem valor. O ticket é R$ 865,51. R$ 150,00 estão no grupo Sem data. O painel detalha produtos, vendedores, localidades e canais quando presentes.
- **Genérico** ajuda a conferir outros arquivos. Nos CSVs de séries SGS reconhecidos, cada série fica separada e segue sua própria escala. Os resultados refletem apenas o arquivo importado.

## Como o Financeiro escolhe o cálculo

| O que conferir | Cabeçalhos de exemplo | Como ler |
|---|---|---|
| Compra parcelada | Produto, Fornecedor, Preço à vista, Total a prazo | A diferença é o total a prazo menos o preço à vista. |
| Parcelas iguais | Preço à vista, Entrada, Parcelas, Valor da parcela | Sem total informado, soma a entrada e todas as parcelas. Sem a coluna Entrada, considera zero. |
| Reajuste por item | Preço anterior, Preço atual | Divide a diferença pelo valor anterior positivo e multiplica por 100. |
| Preços ao longo do tempo | Data, Produto, Fornecedor, Unidade, Preço unitário | Compara a primeira e a última data válida no intervalo para cada combinação. Inclua a unidade se houver embalagens diferentes. |
| Juros informados ou simulados | Capital, Taxa, Períodos, Regime | Aceita Simples ou Composto. Use 2% na célula, 2 na coluna Taxa (%) ou 0,02 em Taxa decimal. A taxa e os períodos devem ter a mesma unidade de tempo. |
| Fluxo de caixa | Entradas e Saídas ou Natureza e Valor | Em Natureza use Receita ou Despesa. O painel calcula entradas menos saídas. |

Em uma proposta de R$ 1.000 à vista, R$ 100 de entrada mais dez parcelas de R$ 110 resultam em R$ 1.200. O acréscimo total é de R$ 200, equivalente a 20%. O painel não atribui a variação a juros mensais, inflação ou uma causa específica. Confira tarifas, quantidades e condições comerciais. Os exemplos de juros supõem capital único, sem amortizações ou pagamentos intermediários. Use taxas e períodos não negativos, com até 12 mil períodos inteiros.

Na simulação, juros simples multiplicam capital, taxa e prazo. Nos compostos, o montante é o capital multiplicado por (1 + taxa) elevado ao prazo. O cálculo arredonda os juros a centavos por operação. O valor de juros informado tem prioridade sobre o calculado por diferença entre montante e capital. Dados ausentes ficam sem cálculo. Colunas de preços comparáveis têm prioridade sobre simulações. Separe tipos de operação em abas distintas.

## Dados e compartilhamento

O processamento acontece no computador. Os relatórios usam a seleção em memória. A planilha de trabalho pode incluir CPF e valores originais das pendências. A cópia sem CPF e o HTML também podem conter nomes de pessoas ou grupos identificáveis. Confira antes de compartilhar. A proteção do histórico não se estende automaticamente às exportações e arquivos originais.

## Estudar no VS Code

Abra a pasta Aplicativo, selecione o interpretador Python 3.12, execute scripts/instalar_dependencias.py se necessário e depois app.py pelo botão de executar Python. A instalação de bibliotecas pode exigir internet. O aplicativo e os exemplos funcionam localmente.

- scripts/leitura.py coordena os leitores delimitados.py, leitor_json.py e leitor_sqlite.py. scripts/motor.py trata os campos e scripts/cadastros_rh.py contém a revisão opcional de RH.
- scripts/cenarios.py escolhe o modelo. scripts/indicadores.py calcula as métricas. scripts/compras.py compara preços e scripts/financeiro.py trata os juros e movimentos.
- scripts/modelos.py reúne as cores e desenhos. scripts/painel_local.py monta a janela. scripts/relatorio_html.py salva o relatório.
- Para reproduzir a comparação, execute scripts/gerar_exemplos_importacao.py. Os arquivos ficam em uma nova pasta de dados/entrada. Execute scripts/verificar_importacao.py para validar a janela e o lote e scripts/verificar_fidelidade.py para comparar valores esperados com o Excel reaberto.
- Execute scripts/verificar_delimitados.py para testar aspas, linhas e acentos. scripts/verificar_conferencia.py compara os seis formatos e simula uma divergência em um Excel temporário. scripts/conferencia.py contém a verificação usada na exportação.
- Execute scripts/verificar_blocos.py e scripts/verificar_distribuicao.py para testar as áreas e a atualização. Execute scripts/verificar_cenarios.py para testar cálculos e scripts/verificar_painel_local.py para testar a janela com dados fictícios.
- scripts/preparar_publicacao.py gera um ZIP do código a partir de uma lista de arquivos. Revise-o antes de publicar. O executável, as planilhas e os relatórios individuais ficam fora do código para publicação.

Veja [o plano de importações e validação](docs/EVOLUCAO.md).


## Integrar com outros sistemas

Um sistema pode exportar um arquivo, chamar o aplicativo como processo local e ler a resposta JSON em UTF-8. Não precisa abrir uma janela, expor uma porta ou gravar no histórico. Para testar, coloque este script na pasta do exemplo de F11 e ajuste o caminho do executável. Escolha um nome de saída novo em cada execução.

~~~python
from pathlib import Path
import json
import subprocess

pasta = Path(__file__).resolve().parent
programa = pasta.parent / "Task automation project.exe"  # Ajuste para sua instalação.
saida = pasta / "conferencia.json"
# A lista de argumentos também funciona quando há espaços no caminho.
processo = subprocess.run([
    str(programa), "--integrar", str(pasta / "movimentos.txt"),
    "--layout", str(pasta / "layout.json"), "--saida", str(saida),
    "--somente-validar"
])
if processo.returncode == 4:
    raise RuntimeError("Escolha outro caminho de saída, com permissão de escrita.")
if not saida.exists():
    raise RuntimeError("Confira os argumentos e a instalação.")
retorno = json.loads(saida.read_text(encoding="utf-8"))
if processo.returncode != 0 or retorno.get("status") != "ok":
    raise RuntimeError(retorno.get("mensagem", "Revise os alertas antes de prosseguir."))
print(retorno["entrada"], retorno["totais_centavos"])  # 2 e 123455 centavos
~~~

Remova **--somente-validar** apenas se precisar de registros. A saída é legível e pode conter dados pessoais. Use uma pasta de acesso restrito e descarte o arquivo ao final da tarefa. O modo de validação ainda traz cabeçalhos, totais e alertas. Mantenha essas informações protegidas. Pela janela F11, vale a configuração de histórico do F8 e as regras selecionadas na interface.

| Código do processo | Como tratar |
|---|---|
| 0 | A operação passou pelos controles configurados. Confira se o layout corresponde ao sistema de origem. |
| 2 | Erro de dados, layout ou argumentos. Argumentos inválidos podem deixar a saída ausente. |
| 3 | A limpeza encontrou alertas. Revise as linhas e colunas indicadas. |
| 4 | Falha ao gravar ou caminho já ocupado. Nunca use um retorno anterior. |

### Chamar de outro projeto Python

Com a pasta Aplicativo no caminho de módulos e as dependências instaladas, use um caminho de arquivo ou um DataFrame. O resultado fica em memória.

~~~python
from scripts.integracao import processar, ErroIntegracao

layout = {
    "versao": 1, "separador": ";", "renomear": {"COD": "Conta"},
    "chave": ["Conta"], "obrigatorias": ["Total"],
    "tipos": {"Conta": "Texto", "Total": "Valor"},
    "regras": {"tirar_espacos": True, "converter_valores": True}
}
try:
    resultado = processar("extrato.csv", layout, somente_validar=True)
    print(resultado["status"], resultado["entrada"], resultado["saida"])
except ErroIntegracao as erro:
    print(erro)
~~~

### Layout JSON v1

- Para Excel, texto delimitado, JSON ou SQLite use o leitor do aplicativo. Informe **aba** para escolher uma aba ou tabela e **separador** apenas em textos delimitados. Sem regras, a API lê e valida. Com regras, informe **tipos** para todas as colunas que deseja tratar. Veja as opções em **scripts/perfis.py**.
- **renomear** é aplicado antes dos controles. **obrigatorias** exige valores preenchidos e **chave** exige uma combinação única e preenchida. **linhas_esperadas** confere a contagem. Os controles também rodam após a limpeza.
- Para arquivos posicionais use o layout gerado pelo F11. Cada item de **campos** tem **nome**, **largura** em bytes e **formato** opcional entre texto, aaaammdd, ddmmaaaa e centavos. Uma linha por registro, sem cabeçalho. Há suporte a cp1252, latin-1, ascii e utf-8. Campos de texto preservam zeros à esquerda. Campos em centavos recebem inteiros com sinal opcional e retornam texto decimal exato. **totais_centavos** confere a soma inteira antes da entrega.
- O retorno v1 contém status, entrada, saída (chave **saida**), colunas, totais_centavos, alertas e, se solicitado, registros. Em caso de erro de leitura, consulte **mensagem**.
- Este exemplo não realiza pagamentos, não acessa contas e não certifica compatibilidade com CNAB ou qualquer banco. Defina e teste o layout de cada origem com dados fictícios. Arquivos com vários tipos de registro, cabeçalhos e rodapés precisam de um adaptador próprio.

O código original usa a licença MIT. O arquivo LICENSE acompanha a edição portátil.
