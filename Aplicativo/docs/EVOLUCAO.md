# Evolução e acessibilidade

## Ferramentas para o dia a dia

| Onde | Como usar |
|---|---|
| **F11 · Comparar versões** | Abra a base atual, escolha a anterior e selecione uma chave única, como matrícula. Confira registros incluídos, removidos e alterados. Salve as diferenças em Excel. |
| **F4 · Favoritar** | Salve um perfil e marque como favorito. Em F11, aplique e limpe com um clique quando os cabeçalhos e a aba forem compatíveis. |
| **F11 · Central de inconsistências** | Depois de limpar, selecione uma ocorrência e corrija a célula na cópia. Confira o resultado antes de exportar. |
| **F1 · Daltonismo** | Use o tema claro ou escuro em azul e âmbar. Valores, legendas, avisos em texto e tabelas complementam as cores. |
| **Pessoas ou Recursos Humanos** | Abra Limpeza ou F11 para incluir campos autodeclarados. Use apenas as respostas da própria pessoa. |
| **F11 · Automação por pasta** | Ative um perfil em uma pasta privada. Acompanhe as novas cópias no próprio aplicativo. |
| **Relatório** | Personalize cartões, gráficos e cores. Salve em HTML ou PDF. |
| **F9 · Assistente local** | Pergunte “Quantas linhas?”, “Soma de Total” ou “Campos vazios”. As contas são feitas localmente por regras. |
| **F6 · Atualizações** | Se quiser, ative a busca e a instalação de novas versões do GitHub em pasta separada. A abertura continua manual. |

## Próximas validações

1. Testar leitura dos gráficos sem cor, zoom a 130%, foco e navegação por teclado com usuários.
2. Avaliar a leitura das tabelas com Narrador e NVDA.
3. Medir tempo e memória com bases grandes e testar recuperação após indisponibilidade de pastas.
4. Avaliar assinatura de código antes de ampliar a distribuição.

## Registro das fases anteriores

# Plano de evolução do Task automation project

## O que pode ser testado agora

O fluxo atual lê XLSX, CSV, TSV e TXT delimitado com cabeçalho na primeira linha, JSON com registros e tabelas comuns de bancos SQLite locais. Para uma aba, a leitura entrega uma tabela de texto ao motor de limpeza. O lote confere a estrutura antes de processar. Os dados limpos passam pelo reconhecimento de cenário. O painel e o HTML recebem os mesmos totais. A revisão guarda as linhas removidas e os avisos da origem.

A versão de teste inclui TSV, TXT e seleção de áreas no Excel. A aprovação dessa versão fica para depois da conferência pelo usuário. Os exemplos devem produzir os mesmos dados limpos independentemente do formato. A validação comparou também dados de cadastro por matrícula e vendas pelo ID.

## Etapas de leitura após a aprovação

| Ordem | Experimento | Arquivos de teste fictícios | Critério de aceitação |
|---|---|---|---|
| 1 | Texto delimitado em avaliação | TSV, TXT com barra vertical, vírgula entre aspas, acentos e zeros iniciais | Conferir separador, colunas e quantidade de registros. Se houver dúvida, mostrar prévia e permitir escolher. |
| 2 | Planilhas menos regulares em avaliação | Cabeçalho deslocado, duas abas compatíveis, rodapé com totais, linhas em branco e colunas repetidas | Sugerir início e fim da tabela e aguardar confirmação. Registrar arquivo, aba e linha. Evitar somar rodapé. |
| 3 | Outras origens locais | ODS, XLS antigo e XLSM somente para leitura, um formato por rodada | Medir dependências, datas, fórmulas e tempo de abertura. Nunca executar macros. Informar limites antes de carregar. |
| 4 | Dicionário de campos | Fornecedor com nome diferente, código do pedido, taxas sem unidade e períodos mistos | Sugerir correspondência e permitir correção. Persistir apenas regras confirmadas no perfil. |
| 5 | Bases maiores | CSV com muitas linhas e tabelas relacionadas | Prévia limitada, contagem integral, conferência de chaves, memória e tempo. Consultas somente de leitura. |

## Como aprovar cada mudança

1. Criar o arquivo sintético com Python e registrar totais e casos problemáticos esperados.
2. Testar o leitor isolado. Registrar o que foi lido, ignorado e o motivo. Comparar a prévia com as linhas reais e verificar se a origem permaneceu idêntica.
3. Testar a seleção, a limpeza, os filtros, a exportação e o painel com o mesmo arquivo. Repetir os testes anteriores, inclusive séries SGS de unidades diferentes.
4. Entregar separadamente para avaliação. Anotar arquivo de teste, resultado esperado, resultado obtido, avisos e decisão. Só integrar o formato depois de confirmado. Se falhar, manter o leitor anterior.

## Fase 3 · Modelos, SQL e assistente local

A versão 0.3.0 reúne a etapa anterior de importação e histórico e os novos painéis. O código é próprio. A pesquisa pública serviu de referência para escolher indicadores. Todos os exemplos foram criados com Python e dados fictícios. Não é necessário usar Power BI.

- Para estoque, consultei o [painel de visibilidade de inventário](https://learn.microsoft.com/pt-br/dynamics365/supply-chain/inventory/inventory-visibility-dashboard).
- Para equipes e oportunidades, consultei os exemplos de [Recursos Humanos](https://learn.microsoft.com/pt-br/power-bi/create-reports/sample-human-resources) e [análise de oportunidades](https://learn.microsoft.com/en-us/power-bi/create-reports/sample-opportunity-analysis).
- Para o painel escolar, consultei os [indicadores de escolas de Fortaleza](https://observatorio.fortaleza.ce.gov.br/dados/painel/escolas_educacao_basica/). O exemplo local calcula aprovação entre os avaliados conforme o guia deste projeto.
- Para entregas e finanças, consultei os [relatórios de pedidos](https://learn.microsoft.com/en-us/dynamics365/intelligent-order-management/insights-reports) e o [exemplo financeiro da Microsoft](https://learn.microsoft.com/pt-br/power-bi/create-reports/sample-financial-download).
- O conector usa a biblioteca [libpq para conexões](https://www.postgresql.org/docs/18/libpq-connect.html) e [consultas com parâmetros](https://www.postgresql.org/docs/18/libpq-exec.html).

Os arquivos setores.py e exemplos_setores.py contêm os indicadores e o material de teste. O módulo assistente.py mantém o classificador separado da limpeza. A importação SQL usa sql_local.py e postgres_local.py. O PostgreSQL é opcional. O histórico individual continua em SQLite.

## Fase 4 · Proteção local em avaliação

O histórico da edição 0.4.0 usa a DPAPI do Windows, com confirmação para migrar bancos anteriores. A verificação de uma cópia .tapbak não altera o histórico. Arquivos comuns podem ser protegidos em uma cópia .tap separada. Use o guia do aplicativo para entender o limite de tamanho, a dependência do perfil e as etapas de recuperação.

## Sugestões para a rotina diária

As ideias abaixo são propostas. A ordem considera a frequência de uso e o risco de alterar os dados errados.

| Prioridade | Situação cotidiana | Melhoria proposta | Como validar |
|---|---|---|---|
| 1 | Recebo a mesma planilha toda semana. | Favoritar um perfil e criar a ação Repetir rotina. Mostrar primeiro arquivos, colunas novas, regras e destino. | Uma coluna nova ou ausente exige revisão. O arquivo anterior é preservado. |
| 2 | Preciso descobrir o que mudou desde ontem. | Comparar duas cópias por ID e separar inclusões, alterações e exclusões. | Conferir com chaves repetidas e ausentes antes de conciliar totais. |
| 3 | Tenho muitas pendências para resolver. | Filtrar erros por tipo e pular diretamente à linha de origem. | Medir se diminui o tempo entre o aviso e a correção. |
| 4 | Várias bases acumulam dados antigos. | Mostrar espaço usado, idade e lembretes de revisão de backups. | Nenhum descarte automático. Exigir confirmação para cada exclusão. |
| 5 | Importações longas travam a janela. | Mostrar progresso e permitir cancelamento da operação. | Um cancelamento não deixa exportações incompletas nem substitui o histórico anterior. |
| 6 | Trabalho principalmente pelo teclado. | Testar fluxos completos com Narrador e NVDA, foco visível e telas menores. | Abrir, revisar, exportar e recuperar um trabalho sem usar o mouse. |


## Verificação da leitura

No VS Code, abra scripts/verificar_cenarios.py e clique em Executar arquivo Python. O teste usa uma pasta temporária, cria 16 casos em XLSX, CSV, JSON, SQLite, TSV e TXT, confere os valores lidos, calcula os painéis e reabre o Excel. Os resultados esperados foram escritos à mão. Outros testes cobrem a seleção de áreas, a interface, o histórico e as séries SGS.

Na versão 0.6.1, a conferência externa usou os exemplos de [varejo](https://github.com/anil-turan/retail-sales-excel-analysis), [pedidos](https://github.com/NojoudCodes/Dirty-Data-Practice-Customer-Orders), [cafeteria](https://github.com/shaadyalii/Dirty-Cafe-Sales-Dataset), [vendas brasileiras](https://github.com/ZiniDiegoR/Automacao-Limpeza-Dados-Python) e três [cadastros de supermercado](https://github.com/mlip-cmu/data-quality/tree/main/inventory-data). Os arquivos de terceiros ficam fora do repositório.

Os sete arquivos tinham 13.926 linhas após os cabeçalhos. Foram retiradas dez linhas vazias, 36 duplicatas e um cabeçalho repetido. As 13.879 linhas restantes foram conferidas na exportação. Em 34 linhas divergentes nos cadastros, 26 não geraram alertas pela limpeza comum. Com a referência correta, o comparador encontrou as 34. Ter uma grafia plausível ou um valor positivo não garante que a informação esteja correta.

As séries 433, 4390, 7836 e 7870 do [Banco Central](https://dadosabertos.bcb.gov.br/) também foram confrontadas em CSV e JSON, de janeiro a dezembro de 2024. A conferência usa o código da série e a data de cada observação. O painel mantém escalas distintas e não soma indicadores diferentes.

## Plano de melhorias da central

| Prioridade | Entrega | Como conferir |
|---|---|---|
| 1 · Implementada em 0.6.5 | Aplicar o lote pelo botão principal, explicar os itens sem solução e recuperar zeros do CPF | Testar mais de 100 avisos, cancelar, confirmar e desfazer. Um CPF válido repetido deve continuar nas duas linhas sem pendência. Um CPF inválido deve continuar sinalizado. |
| 2 · Proposta | Aproveitar a comparação com um cadastro de referência para sugerir correções por ID | Misturar a ordem dos registros, usar chaves ausentes ou duplicadas e comparar moedas distintas. Só oferecer mudanças quando o vínculo e a unidade estiverem claros. Mostrar origem e destino antes da confirmação. |
| 3 · Proposta | Guardar regras de correção recorrentes em perfis e registrar as mudanças aprovadas | Reabrir a rotina em uma cópia com colunas reordenadas. Se a estrutura mudar, solicitar nova revisão. Guardar contagens e regras sem expor documentos pessoais no histórico ou nos relatórios. |

Para testar a versão atual no VS Code, execute os arquivos **verificar_fase5.py**, **verificar_interface.py** e **verificar_fidelidade.py** na pasta scripts. Os testes usam dados fictícios.

## Como evoluir o modelo geral

A edição 1.1.0 usa sete vizinhos. Os doze componentes do perfil registram a proporção de datas, números, decimais, CPFs com máscara, e-mails, percentuais, respostas binárias, horários, códigos, valores monetários, períodos e datas com hora. A sugestão passa por verificações adicionais de formato. As escolhas locais podem orientar sugestões futuras e permanecem separadas do treino comum.

| Base de estudo | Colunas permitidas | Perfis |
|---|---|---|
| [Cafeteria](https://github.com/shaadyalii/Dirty-Cafe-Sales-Dataset) | Data, preço, total e meio de pagamento | 200 |
| [Pedidos brasileiros](https://github.com/ZiniDiegoR/Automacao-Limpeza-Dados-Python) | Data, preço unitário e categoria | 12 |
| [Produtos de supermercado](https://github.com/mlip-cmu/data-quality/tree/main/inventory-data) | Peso, dimensões e categoria | 5 |
| [Gás natural](https://github.com/datasets/natural-gas/blob/main/data/monthly.csv) | Mês e preço | 4 |
| [Clima de Seattle](https://github.com/vega/vega-datasets/blob/main/data/seattle-weather.csv) | Data, precipitação, temperaturas, vento e condição | 48 |
| [Cotações de ações](https://github.com/vega/vega-datasets/blob/main/data/stocks.csv) | Símbolo, data e preço | 9 |
| [Câmbio](https://github.com/datasets/exchange-rates/blob/main/data/monthly.csv) | Data e taxa | 174 |

Os perfis públicos representam blocos de 30 a 200 linhas. As frequências são arredondadas e agrupadas com seus pesos. Nenhuma linha bruta segue no pacote. Os dados dos usuários não participam. A contagem de perfis não é uma medida de acurácia.

1. No VS Code, execute scripts/treinar_modelo.py sem argumentos. Ele reproduz a parte sintética, usa os perfis públicos agregados e confere o recurso da edição.
2. Para refazer a extração com as fontes revisadas, use os argumentos --fontes dirty_cafe_sales.csv br.csv products.csv gas.csv seattle.csv vendas.csv cambio.csv --destino candidato.json com os caminhos locais corretos. O script compara cada SHA-256 com FONTES e exige um destino novo. Não aceita arquivos arbitrários.
3. Ao incluir uma nova fonte, revise primeiro a permissão de uso, as colunas e os rótulos. Atualize FONTES, a versão do modelo e os testes. Compare os resultados em exemplos independentes antes de promover o candidato. Mantenha a ordem e o significado dos componentes ou versione também a memória local.
4. Depois de revisar o JSON, atualize recursos/modelo-geral.json e RESUMO em scripts/modelo_geral.py. Execute scripts/verificar_hibrido.py e os testes de leitura. Atualize scripts/versao.py para distribuir a nova edição.
5. Os testes de compilação usam pastas temporárias. O teste de duas instalações usa a mesma conta do Windows com dois caminhos isolados. Para verificar o comportamento entre contas reais, use perfis distintos do Windows.

## Como testamos a versão 0.7.1

O treino comum usa 2.800 perfis sintéticos e 452 públicos. Cada perfil representa uma coluna ou parte dela. A avaliação usa arquivos diferentes do treino. Datas por extenso, números negativos entre parênteses e moedas parciais estão entre os testes. A comparação mede o conjunto de regras e modelo. Duas classes foram acrescentadas desde a edição anterior.

| Verificação | 0.7.0 | 0.7.1 |
| --- | --- | --- |
| Formatos de colunas fictícias | 276 de 360 | 359 de 360 |
| Formatos nas oito bases reservadas | 27 de 35 | 32 de 35 |
| Divergências na leitura e conversão de 22.279 células | 0 | 0 |

Uma coluna fictícia com moeda parcial ficou como texto. Nas públicas, passageiros, tamanho do grupo e cilindros ficaram como texto porque inteiros sozinhos também podem ser códigos. Em **Conferir**, selecione **Número** quando forem contagens. Os testes medem formatos, não o significado comercial de cada coluna.

Foram 6.262 linhas públicas. O teste conferiu ordem, quantidade e conteúdo, sem remover linhas nem padronizar nomes. Duas observações atípicas foram sinalizadas para revisão. O Excel reaberto manteve as 11.260 posições das colunas de texto, período e resposta binária, inclusive vazios. Na verificação adicional com cinco sementes diferentes, houve 1.797 acertos em 1.800 colunas fictícias. As três dúvidas eram valores monetários.

### Como repetir

- Execute scripts/verificar_treino.py no VS Code. Os testes criam arquivos em uma pasta temporária. O mesmo exemplo passa por Excel, CSV, JSON e SQLite. Há seis erros planejados em cada cópia e outro teste com erros fora da amostra de 512 registros. Os testes de salários reabrem o Excel, conferem a moeda, os valores e o cartão no HTML.
- Execute scripts/avaliar_formatos.py sem argumentos para o teste sintético. A função medir aceita uma semente. As adicionais foram 4802, 9902, 10379, 28814 e 51009.
- Para o teste público, forneça como argumento uma pasta com os CSV abaixo. O programa compara os arquivos com as assinaturas SHA-256 registradas no avaliador. Se o fornecedor atualizar o arquivo, confira a revisão antes de repetir. Os nomes são atalhos locais de teste.

- tempo.csv · [Temperatura global](https://github.com/datasets/global-temp/blob/main/data/monthly.csv)
- petroleo.csv · [Petróleo Brent](https://github.com/datasets/oil-prices/blob/main/data/brent-monthly.csv)
- voos.csv · [Passageiros](https://github.com/mwaskom/seaborn-data/blob/master/flights.csv)
- restaurante.csv · [Restaurante](https://github.com/mwaskom/seaborn-data/blob/master/tips.csv)
- pinguins.csv · [Medições de pinguins](https://github.com/mwaskom/seaborn-data/blob/master/penguins.csv)
- programas.csv · [Dow Jones](https://github.com/mwaskom/seaborn-data/blob/master/dowjones.csv)
- carros.csv · [Automóveis](https://github.com/mwaskom/seaborn-data/blob/master/mpg.csv)
- varejo.csv · [S&P 500](https://github.com/vega/vega-datasets/blob/main/data/sp500.csv)
