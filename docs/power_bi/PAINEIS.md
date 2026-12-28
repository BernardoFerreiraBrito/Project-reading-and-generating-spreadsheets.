# Task automation project — Vendas, Pessoas e Genérico

Cada painel tem duas páginas. **Visão geral** mostra os indicadores e os gráficos. **Detalhes** permite localizar as linhas que precisam de revisão.

Se você acabou de extrair `Task_automation_project_GitHub.zip`, veja também [Primeira configuração](#primeira-configuração).

## Usar a janela Relatório

Siga as cinco etapas no aplicativo.

1. **Selecionar** — escolha um arquivo Excel ou CSV. No Excel, selecione a aba de dados.
2. **Conferir** — revise a prévia, os tipos das colunas e o relatório sugerido. Escolha **Vendas**, **Pessoas** ou **Genérico**.
3. **Limpar** — marque as opções desejadas. Mantenha o tratamento de CPF ativo em Pessoas e a conversão de valores para as colunas numéricas do tipo Valor.
4. **Exportar** — salve o Excel com os dados tratados. Você pode mudar o nome ou a pasta se preferir gerar um projeto separado.
5. **Relatório** — escolha entre **Gerar projeto** e **Abrir painel salvo**.

### Gerar projeto

Esta opção cria uma cópia editável em `local/vN/`, onde N representa o número da versão. O projeto `.pbip` usa o caminho do Excel que você acabou de exportar. Por exemplo, se você exportou como `cadastros_janeiro.xlsx` em outra pasta, o projeto vai ler essa planilha.

Em Pessoas, o CPF aparece mascarado por padrão. Antes de gerar, você pode marcar **Ocultar todo o CPF** para esconder também os dígitos do meio. Essa escolha vale para o novo projeto. Um PBIX anterior continua com a configuração usada quando foi salvo.

Abra o projeto gerado no Power BI Desktop e clique em **Página Inicial > Atualizar**. Se quiser reutilizá-lo com o botão **Abrir painel salvo**, gere o projeto a partir da exportação padrão e salve o PBIX conforme a tabela abaixo.

### Abrir painel salvo

Use esta opção quando a exportação atual estiver no caminho padrão e já existir o PBIX correspondente. Clique em **Atualizar** no Power BI Desktop para ler os dados novos. Se o Excel estiver em outro caminho, use **Gerar projeto**.

| Painel | Exportação padrão em `dados/saida/` | Painel salvo em `relatorios_power_bi/` |
| --- | --- | --- |
| Vendas | `dados_limpos.xlsx` | `Relatorio_Vendas.pbix` |
| Pessoas | `pessoas_limpos.xlsx` | `Relatorio_Pessoas.pbix` |
| Genérico | `generico_limpos.xlsx` | `Relatorio_Generico.pbix` |

O painel lê a aba **Dados limpos** do Excel exportado, mesmo quando a entrada foi um CSV. As abas **Resumo** e **Linhas com problema** ajudam a investigar os erros no Excel.

## Primeira configuração

O pacote para GitHub contém o código e os modelos. Você gera os dados fictícios e salva os relatórios no seu computador. Use o Windows com Power BI Desktop e Python instalado.

### 1. Preparar os exemplos no VS Code

Abra a pasta `planilhas_estudo` no VS Code. Selecione o interpretador Python do projeto. Para executar um arquivo, abra o script e clique no botão ▶ **Executar Arquivo do Python**.

1. Se ainda não instalou as bibliotecas, execute `scripts/instalar_dependencias.py`. O download das dependências requer internet.
2. Execute `scripts/gerar_exemplos_paineis.py`. Ele cria o CSV `dados/entrada/generico_teste.csv` e prepara as três planilhas de saída com dados fictícios. Se os arquivos já existirem, o script os preserva.
3. Para praticar a limpeza manual, execute também `scripts/gerar_dados_teste.py` em uma cópia de estudo. Esse script recria as entradas de Vendas e Pessoas. Abra `app.py`, escolha `dados/entrada/vendas_teste.xlsx` e selecione a aba **Vendas**. Mantenha as opções de limpeza marcadas e exporte para `dados/saida/dados_limpos.xlsx`. Preserve uma cópia de qualquer exportação que queira manter.

### 2. Gerar os três relatórios de uma vez

Para preparar os três modelos sem passar pela interface, execute `scripts/montar_paineis.py` com as três planilhas nos caminhos padrão. A pasta gerada aparece no terminal do VS Code. Em `local/vN/`, a letra N representa o número da versão, por exemplo `local/v1/`. O arquivo `.pbip` abre um projeto editável. O arquivo `.pbix` reúne um relatório pronto para o botão **5. Relatório**.

| Projeto dentro da nova pasta | Salvar como |
| --- | --- |
| `vendas/Vendas.pbip` | `relatorios_power_bi/Relatorio_Vendas.pbix` |
| `pessoas/Pessoas.pbip` | `relatorios_power_bi/Relatorio_Pessoas.pbix` |
| `generico/Generico.pbip` | `relatorios_power_bi/Relatorio_Generico.pbix` |

Para cada linha da tabela, abra o projeto no Power BI Desktop, clique em **Atualizar** e confira os dados. Pressione **F12**, escolha o tipo **Arquivo do Power BI (*.pbix)** e salve com o nome indicado. Preserve edições manuais anteriores salvando uma cópia antes de substituir um relatório.

Nas próximas exportações para esses caminhos, escolha **Relatório > Abrir painel salvo** e atualize o relatório no Power BI. Para testar outro layout sem substituir as edições manuais, gere um novo projeto.

## Conferir os resultados dos exemplos

Antes de comparar os números, selecione **Todos** nos filtros e desfaça as seleções nos gráficos. Clique novamente em uma barra ou fatia selecionada para limpar o destaque.

### Vendas

O painel deve mostrar **7 vendas**, **R$ 6.058,60** de faturamento e **R$ 865,51** de ticket médio. A venda sem valor participa da contagem dos pedidos. O gráfico mensal deixa de fora R$ 150,00 de uma venda sem data válida.

Para testar os filtros e estudar as medidas DAX, veja o [guia de Vendas](PAINEL_VENDAS.md).

### Pessoas

| Indicador | Resultado sem filtros |
| --- | ---: |
| Cadastros | 6 |
| Cadastros com CPF válido | 4 |
| Cadastros com CPF inválido | 2 |
| Cadastros com CPF repetido | 2 |
| Campos vazios | 3 |
| Cadastros sem data válida | 2 |
| Linhas a revisar | 5 |

**Por que há dois repetidos?** P-001 e P-005 têm o mesmo CPF fictício. Um único documento aparece em duas linhas. As duas entram na contagem de repetidos e também têm CPF válido. A validade verifica os dígitos do documento. A repetição compara os cadastros.

Os três vazios são o nome e o e-mail de P-005 e a cidade de P-006. O painel avalia o preenchimento de nome, CPF, cidade, estado e e-mail. A data tem um indicador próprio. Um CPF preenchido pode ser inválido.

**Experimente** selecionar SP no filtro de estado. Devem aparecer três cadastros com CPF válido, dois deles com o mesmo CPF. Na aba **Detalhes**, use o filtro de situação **Revisar** para ver as pendências de cada linha.

**Proteção do CPF.** Por padrão, o modelo Pessoas exibe um CPF de 11 dígitos como `***.456.789-**`. Documentos incompletos ficam ocultos. Para ocultar todos os dígitos, marque **Ocultar todo o CPF** antes de clicar em **Gerar projeto**. Se estiver gerando os três painéis pelo script, defina `OCULTAR_CPF = True` em `scripts/montar_paineis.py` antes de executá-lo. Essa opção altera o relatório. O Excel de origem continua com os dados fictícios usados na limpeza.

### Genérico

| Indicador | Resultado sem filtros |
| --- | ---: |
| Total de linhas | 30 |
| Soma dos valores | 15.848,40 |
| Linhas completas | 25 de 30, ou 83,3% |
| Linhas a revisar | 5 |
| Sem data válida | 2 |
| Sem valor | 2 |
| Sem categoria | 1 |

Uma linha completa tem categoria, data válida e valor numérico. Uma linha com mais de uma pendência entra uma única vez em **Linhas a revisar**. Nos exemplos, as cinco pendências estão em linhas diferentes.

Em Vendas, o painel usa reais. No Genérico, **Valor** pode representar dinheiro, horas, peso ou outra grandeza. O painel exibe números sem símbolo de moeda. Use uma única unidade por vez para que a soma faça sentido.

**Experimente** selecionar **Sem data** no filtro de mês. As duas linhas somam 600,10. O gráfico mensal não tem um mês para essas linhas e fica vazio. Volte a **Todos** e confira a soma dos seis meses, que é 15.248,30. A diferença entre essa soma e o total corresponde aos 600,10 sem data válida.

## Conferir nomes de colunas

O modelo busca os nomes abaixo. Em Pessoas e Genérico, a consulta também reconhece algumas variações, inclusive diferenças de maiúsculas e sublinhados.

| Painel | Colunas principais | Exemplos de variações aceitas |
| --- | --- | --- |
| Vendas | ID venda, Data da venda, Produto, Vendedor, UF, Quantidade, Total | Use os nomes indicados para o exemplo de Vendas. |
| Pessoas | ID pessoa, Nome, CPF, Data de cadastro, Cidade, Estado, Email, CPF_valido, CPF_repetido | ID cliente, Nome completo, Documento, Município, UF, E-mail |
| Genérico | Categoria, Data, Valor | Grupo, Data do lançamento, Total |

Se houver **Valor** e **Total** no Genérico, a consulta dá preferência a **Valor**. Confira os cabeçalhos ao organizar a exportação. Se faltar uma coluna, leia o aviso no rodapé da visão geral. Em Pessoas, a mensagem **Sem validação** indica que o CPF foi informado, mas falta o resultado da validação. Confira o tipo da coluna e marque o tratamento de CPF antes de exportar novamente.

## Estudar as medidas DAX

As medidas já estão nos projetos. Para estudar uma delas, expanda a tabela no painel **Dados** e clique no nome da medida. Se estiver praticando em um modelo separado, use **Nova medida** para cada bloco, na ordem indicada. As colunas de situação e validação são preparadas pelo Power Query.

### Pessoas

```dax
Cadastros = COUNTROWS ( Pessoas )
```

```dax
CPF válido =
COALESCE ( COUNTROWS ( FILTER ( Pessoas, Pessoas[Validação] = "Válido" ) ), 0 )
```

```dax
CPF inválido =
COALESCE ( COUNTROWS ( FILTER ( Pessoas, Pessoas[Validação] = "Inválido" ) ), 0 )
```

```dax
CPF repetido =
COALESCE ( COUNTROWS ( FILTER ( Pessoas, Pessoas[Repetido] = "Sim" ) ), 0 )
```

```dax
Campos vazios = COALESCE ( SUM ( Pessoas[Vazios] ), 0 )
```

`FILTER` seleciona as linhas que atendem à condição. `COUNTROWS` conta as linhas selecionadas. `COALESCE` mostra zero quando não há resultado.

### Genérico

```dax
Total de linhas = COUNTROWS ( Dados )
```

```dax
Soma dos valores = SUM ( Dados[Valor] )
```

```dax
Linhas a revisar =
COALESCE ( COUNTROWS ( FILTER ( Dados, Dados[Situação] = "Revisar" ) ), 0 )
```

```dax
Linhas completas =
DIVIDE ( [Total de linhas] - [Linhas a revisar], [Total de linhas] )
```

```dax
Valor mensal =
CALCULATE ( [Soma dos valores], KEEPFILTERS ( NOT ISBLANK ( Dados[Data] ) ) )
```

Formate **Linhas completas** como porcentagem com uma casa decimal. `DIVIDE` evita erro de divisão por zero. Em **Valor mensal**, `KEEPFILTERS` mantém a seleção atual e acrescenta a exigência de uma data preenchida.

## Resolver problemas comuns

- **Os dados continuam antigos.** Confira o nome do arquivo, a pasta de saída e a aba **Dados limpos**. Clique em **Atualizar**. Se você mudou a pasta, abra **Transformar dados > Configurações da fonte de dados > Alterar fonte** e escolha o Excel correto.
- **A opção Abrir painel salvo não está disponível.** Confira se exportou no caminho padrão. Confira o tipo de arquivo escolhido em **F12** e compare o nome com a tabela da primeira configuração. Apenas trocar a extensão de um arquivo não o converte.
- **Os resultados diferem dos exemplos.** Remova os filtros, confira se os exemplos foram alterados e leia o resumo da limpeza. O gerador de exemplos dos painéis preserva arquivos existentes.

Para publicar o código no GitHub, mantenha fora do repositório as planilhas, os relatórios `.pbix`, a pasta `local/` e o cache `.pbi/`. Os modelos e os scripts permitem que cada pessoa crie os exemplos no próprio computador.
