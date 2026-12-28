# Task automation project — Montagem manual no Power BI

Na Fase A, você pratica a montagem dos relatórios de Vendas, Pessoas e Genérico no Power BI Desktop. Use os exemplos fictícios e salve uma cópia dos PBIX que quiser preservar antes de começar.

Para usar o modelo pronto, siga **Selecionar → Conferir → Limpar → Exportar → Relatório** e clique em **Gerar projeto**. O arquivo `.pbip` em `local/vN/` usa o Excel recém-exportado, mesmo em outra pasta. Veja o [guia dos painéis](PAINEIS.md).

## 1. Preparar a origem

1. No aplicativo, exporte para **dados/saida/**. Use **dados_limpos.xlsx** em Vendas, **pessoas_limpos.xlsx** em Pessoas e **generico_limpos.xlsx** no Genérico. Para usar os modelos prontos, siga o [guia dos painéis](PAINEIS.md).
2. No Power BI Desktop, escolha **Obter dados > Pasta de trabalho do Excel** e selecione esse arquivo.
3. No Navegador, marque somente **Dados limpos** e escolha **Transformar Dados**.
4. Renomeie a consulta para **Dados_Origem**.

O caminho completo depende do seu computador. Para alterá-lo depois, use **Transformar dados > Configurações da fonte de dados > Alterar fonte**.

## 2. Evitar falha quando faltar uma coluna

Medidas DAX quebram se uma coluna referenciada não existir na tabela. Esta função do Power Query acrescenta colunas ausentes vazias e produz uma mensagem para mostrar em um cartão.

1. No Editor do Power Query, escolha **Nova Fonte > Consulta Nula**.
2. Abra **Editor Avançado**, cole o código e renomeie a consulta para **fxGarantirColunas**.

~~~powerquery
(Origem as table, Esperadas as list) as table =>
let
    // Compara os campos pedidos com os cabeçalhos recebidos.
    Ausentes = List.Difference(Esperadas, Table.ColumnNames(Origem)),

    // Acrescenta um campo vazio quando ele não está na origem.
    Completa = List.Accumulate(
        Esperadas,
        Origem,
        (TabelaAtual as table, Nome as text) as table =>
            if Table.HasColumns(TabelaAtual, Nome) then
                TabelaAtual
            else
                Table.AddColumn(TabelaAtual, Nome, each null)
    ),

    // A mensagem aparece em um cartão do relatório.
    Mensagem =
        if List.IsEmpty(Ausentes) then
            "OK: todos os campos esperados estão disponíveis."
        else
            "Atenção: campos ausentes — " & Text.Combine(Ausentes, ", "),
    ComAviso = Table.AddColumn(Completa, "Aviso de campos", each Mensagem, type text)
in
    ComAviso
~~~

3. Para cada relatório abaixo, crie uma **Referência** de Dados_Origem, renomeie a consulta e cole o código indicado no Editor Avançado.
4. Crie uma medida chamada **Aviso de campos** na tabela do relatório e mostre-a em um cartão.

## 3. Modelo Vendas

Crie uma referência de **Dados_Origem**, chame-a **Vendas** e cole o código abaixo no Editor Avançado.

~~~powerquery
let
    Fonte = fxGarantirColunas(
        Dados_Origem,
        {
            "ID venda", "Data da venda", "Produto", "Vendedor",
            "Quantidade", "Total", "Data da venda_valida"
        }
    ),
    Tipos = Table.TransformColumns(
        Fonte,
        {
            {
                "Data da venda",
                each try Date.From(_) otherwise try Date.FromText(Text.From(_), [Culture = "pt-BR"]) otherwise null,
                type date
            },
            {"Quantidade", each try Number.From(_) otherwise null, type number},
            {"Total", each try Number.From(_) otherwise null, type number},
            {"Data da venda_valida", each try Logical.From(_) otherwise null, type logical}
        }
    )
in
    Tipos
~~~

Escolha **Fechar e Aplicar**. Na Exibição de Relatório, selecione Vendas e escolha **Nova medida** uma vez para cada expressão DAX.

~~~DAX
Faturamento total =
SUM ( Vendas[Total] )

Quantidade de vendas =
COUNTROWS (
    FILTER (
        VALUES ( Vendas[ID venda] ),
        NOT ISBLANK ( Vendas[ID venda] )
    )
)

Ticket médio =
DIVIDE ( [Faturamento total], [Quantidade de vendas], 0 )

Quantidade de itens =
SUM ( Vendas[Quantidade] )

Datas inválidas =
CALCULATE (
    COUNTROWS ( Vendas ),
    Vendas[Data da venda_valida] = FALSE ()
)

Aviso de campos =
SELECTEDVALUE (
    Vendas[Aviso de campos],
    "Sem linhas para validar os campos."
)
~~~

### Montar a página

- Crie cartões de faturamento total, quantidade de vendas, ticket médio e datas inválidas.
- Insira um gráfico de linhas com a data da venda no eixo e o faturamento total em valores. Use a hierarquia de data para mostrar mês e ano.
- Para comparar o faturamento por produto e por vendedor, use dois gráficos de barras.
- Se quiser, insira filtros para cidade e UF.
- Adicione um cartão de texto com o aviso de campos.

Salve como **Relatorio_Vendas.pbix** na pasta `relatorios_power_bi/`. Os arquivos PBIX ficam fora do Git.

## 4. Modelo Pessoas

Na limpeza, marque o tratamento de CPF. A exportação então terá **CPF_valido** e **CPF_repetido**.

Crie uma referência de **Dados_Origem**, chame-a **Pessoas** e cole o código abaixo no Editor Avançado.

~~~powerquery
let
    Fonte = fxGarantirColunas(
        Dados_Origem,
        {
            "ID pessoa", "Nome", "CPF", "Data de cadastro",
            "Cidade", "Estado", "Email", "CPF_valido", "CPF_repetido"
        }
    ),
    Tipos = Table.TransformColumns(
        Fonte,
        {
            {"CPF", each if _ = null then null else Text.From(_), type text},
            {"CPF_valido", each try Logical.From(_) otherwise null, type logical},
            {"CPF_repetido", each try Logical.From(_) otherwise null, type logical}
        }
    )
in
    Tipos
~~~

Use **Nova medida** para cada expressão na tabela Pessoas.

~~~DAX
Total de cadastros =
COUNTROWS ( Pessoas )

Cadastros com CPF válido =
CALCULATE (
    COUNTROWS ( Pessoas ),
    Pessoas[CPF_valido] = TRUE ()
)

Cadastros com CPF inválido =
CALCULATE (
    COUNTROWS ( Pessoas ),
    Pessoas[CPF_valido] = FALSE ()
)

Cadastros com CPF repetido =
CALCULATE (
    COUNTROWS ( Pessoas ),
    Pessoas[CPF_repetido] = TRUE ()
)

Campos vazios =
    COUNTBLANK ( Pessoas[Nome] )
    + COUNTBLANK ( Pessoas[CPF] )
    + COUNTBLANK ( Pessoas[Cidade] )
    + COUNTBLANK ( Pessoas[Estado] )
    + COUNTBLANK ( Pessoas[Email] )

Aviso de campos =
SELECTEDVALUE (
    Pessoas[Aviso de campos],
    "Sem linhas para validar os campos."
)
~~~

Para contar os CPFs válidos distintos, crie mais uma medida.

~~~DAX
CPFs válidos distintos =
CALCULATE (
    DISTINCTCOUNT ( Pessoas[CPF] ),
    Pessoas[CPF_valido] = TRUE ()
)
~~~

Use cartões para os indicadores de CPF, total de cadastros e campos vazios. Adicione barras por cidade e estado e um cartão para aviso de campos.

### Mascarar o CPF nos visuais

Na tabela Pessoas, escolha **Nova coluna** e insira a fórmula abaixo.

~~~DAX
CPF mascarado =
VAR CPFTexto = COALESCE ( Pessoas[CPF], "" )
VAR Digitos =
    SUBSTITUTE (
        SUBSTITUTE (
            SUBSTITUTE ( CPFTexto, ".", "" ),
            "-", ""
        ),
        " ", ""
    )
RETURN
    IF (
        LEN ( Digitos ) = 11,
        "***." & MID ( Digitos, 4, 3 ) & "." & MID ( Digitos, 7, 3 ) & "-**",
        BLANK ()
    )
~~~

Use **CPF mascarado** nos visuais. Neste exercício manual, a coluna CPF original continua no modelo local. Use somente os dados fictícios. No modelo pronto, a opção **Ocultar todo o CPF** fica na janela **Relatório** e se aplica ao novo projeto gerado pelo aplicativo.

Salve como **Relatorio_Pessoas.pbix** na pasta `relatorios_power_bi/`.

## 5. Modelo Genérico

O modelo usa os nomes padrão **Categoria**, **Data** e **Valor**. No Power Query, mapeie as colunas da planilha que correspondem a esses campos. Por exemplo, no arquivo de vendas de teste, Produto vira Categoria, Data da venda vira Data e Total vira Valor.

Crie uma referência de **Dados_Origem**, chame-a **Dados** e cole o código abaixo no Editor Avançado.

~~~powerquery
let
    // Ajuste os nomes à esquerda de acordo com esta planilha.
    Mapeada = Table.RenameColumns(
        Dados_Origem,
        {
            {"Produto", "Categoria"},
            {"Data da venda", "Data"},
            {"Total", "Valor"}
        },
        MissingField.Ignore
    ),
    Fonte = fxGarantirColunas(Mapeada, {"Categoria", "Data", "Valor"}),
    Tipos = Table.TransformColumns(
        Fonte,
        {
            {"Categoria", each if _ = null then null else Text.From(_), type text},
            {
                "Data",
                each try Date.From(_) otherwise try Date.FromText(Text.From(_), [Culture = "pt-BR"]) otherwise null,
                type date
            },
            {"Valor", each try Number.From(_) otherwise null, type number}
        }
    )
in
    Tipos
~~~

Para outra planilha, altere os nomes à esquerda em Table.RenameColumns. Se ela já tiver os três nomes padrão, remova os pares de renomeação. O cartão lista qualquer campo que continuar faltando.

~~~DAX
Total de linhas =
COUNTROWS ( Dados )

Valor total =
SUM ( Dados[Valor] )

Campos vazios =
    COUNTBLANK ( Dados[Categoria] )
    + COUNTBLANK ( Dados[Data] )
    + COUNTBLANK ( Dados[Valor] )

Células avaliadas =
[Total de linhas] * 3

Completude =
DIVIDE ( [Células avaliadas] - [Campos vazios], [Células avaliadas], 0 )

Aviso de campos =
SELECTEDVALUE (
    Dados[Aviso de campos],
    "Sem linhas para validar os campos."
)
~~~

Formate completude como porcentagem. Use cartões para linhas, valor total, campos vazios e completude. Adicione barras por categoria, uma linha por data e um cartão para aviso de campos.

Salve como **Relatorio_Generico.pbix** na pasta `relatorios_power_bi/`.

## 6. Atualizar depois

1. Exporte a planilha tratada para a origem do painel escolhido em **dados/saida/**. Confira os [nomes esperados](PAINEIS.md).
2. Clique em **Relatório > Abrir painel salvo**. Essa opção usa o PBIX correspondente quando ele existe e a exportação foi feita no caminho padrão.
3. Escolha **Página Inicial > Atualizar**.
4. Leia o cartão de aviso e confira se os gráficos têm valores.

A função acrescenta campos vazios para que uma coluna ausente não interrompa a atualização. A mensagem lista os nomes ausentes. Um aviso OK confirma a presença dos cabeçalhos esperados. Confira também os tipos e os valores.

## 7. Separador DAX

Dependendo das configurações regionais, os argumentos podem usar vírgula ou ponto e vírgula. Se uma fórmula apontar erro de sintaxe, troque os separadores entre argumentos. Preserve as vírgulas dentro de textos entre aspas.

## Referências Microsoft

- [Criar medidas no Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/desktop-tutorial-create-measures)
- [Primeiros passos com o Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-getting-started)
- [Noções básicas de DAX no Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-quickstart-learn-dax-basics)
- [Modelo dimensional e relatório no Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-dimensional-model-report)

