# Task automation project — Painel de vendas

Use **Selecionar → Conferir → Limpar → Exportar → Relatório**. Na primeira vez, escolha **Gerar projeto** para criar um `.pbip` com os gráficos e as medidas de Vendas. O projeto lê o Excel recém-exportado, mesmo que você o tenha salvo em outra pasta. No Power BI Desktop, clique em **Atualizar** para carregar os dados.

## Como explorar

1. Em **Visão geral**, deixe **Mês da venda** em **Todos**.
2. Clique na barra verde de **Maria Almeida**. Os cartões devem mostrar 2 vendas, R$ 4.749,90 de faturamento e R$ 2.374,95 de ticket médio. Outras barras podem continuar aparecendo com cor mais fraca para permitir comparação.
3. Clique na mesma barra para remover a seleção. Escolha um mês na lista do canto superior direito. Selecione **Sem data** para conferir as vendas sem mês definido. O gráfico mensal ficará vazio nessa seleção.
4. Em **Detalhes**, use o filtro **Revisar**. Ele é independente do filtro de mês da outra página. **OK** significa que o ID, a data, a quantidade e o total foram preenchidos e convertidos. Uma célula vazia indica que o valor estava ausente ou que não foi possível convertê-lo.

## Como conferir os dados fictícios

| Indicador sem filtros | Resultado esperado |
| --- | ---: |
| Faturamento | R$ 6.058,60 |
| IDs de venda distintos e preenchidos | 7 |
| Ticket médio | R$ 865,51 |
| Janeiro de 2025 | R$ 3.679,70 |
| Fevereiro de 2025 | R$ 899,00 |
| Março de 2025 | R$ 1.329,90 |
| Valor sem data válida | R$ 150,00 |
| Linhas a revisar | 3 de 7 |

O gráfico mensal soma R$ 5.908,60. O pedido V-003 tem R$ 150,00 e uma data impossível. Ele entra no faturamento e fica fora dos meses. O V-006 está sem data válida e sem total. Ele conta entre as 7 vendas e não acrescenta receita. O V-007 está sem quantidade, mas tem total de R$ 79,90. O relatório usa o total informado na planilha.

Os nomes de vendedores têm espaços extras removidos. Assim, os dois registros de Maria Almeida aparecem juntos. O gráfico de estados conta vendas por UF. As barras mostram faturamento e omitem categorias sem nenhum total informado. A consulta de Vendas deixa o CPF fora do modelo.

## Como atualizar

1. No aplicativo, escolha a aba de vendas da planilha, confira as colunas, limpe e exporte para **dados/saida/dados_limpos.xlsx**. Preserve os cabeçalhos **ID venda**, **Data da venda**, **Produto**, **Vendedor**, **UF**, **Quantidade** e **Total**.
2. Com **Vendas** selecionado, clique em **5. Relatório**. Use **Abrir painel salvo** se o arquivo `relatorios_power_bi/Relatorio_Vendas.pbix` já existir e a exportação estiver no caminho padrão. Caso contrário, escolha **Gerar projeto**. No Power BI Desktop, use **Página Inicial > Atualizar**. Confira o rodapé da visão geral. Ele avisa quando faltam colunas na aba **Dados limpos**.
3. Para reapontar um PBIX existente depois de mover o arquivo Excel, use **Transformar dados > Configurações da fonte de dados > Alterar fonte** e selecione o novo arquivo. A aba deve se chamar **Dados limpos**.

## Como personalizar

**Gráficos e medidas** — Salve uma cópia do PBIX com outro nome. Selecione o gráfico e abra **Visualizações > Formatar visual**. Altere cores, rótulos e fontes. Para editar uma fórmula, expanda a tabela **Vendas** e clique na medida com o ícone de calculadora.

**Títulos e molduras** — Os títulos das seções, ícones e molduras fazem parte de dois fundos desenhados em Python. Os números, gráficos, filtros e a tabela são nativos do Power BI. Para gerar outro tema, abra **scripts/montar_vendas.py** no VS Code e edite `TITULO` e `CORES`. Por exemplo, troque o título para `Vendas da loja` e a cor menta para `#64ADFF`. Execute o arquivo pelo botão ▶. Essa personalização requer a biblioteca Pillow, incluída no arquivo de dependências. Se ela faltar, selecione um Python que tenha Pillow ou rode **scripts/instalar_dependencias.py** para instalar as dependências com acesso à internet.

Cada execução parte do modelo incluído no projeto e cria outra pasta. As edições manuais feitas no PBIX anterior continuam nele. O novo projeto não incorpora essas edições automaticamente.

## Como reproduzir a partir do GitHub

1. Extraia `Task_automation_project_GitHub.zip` em uma pasta curta do Windows e abra **planilhas_estudo** no VS Code. Use um ambiente Python com as dependências de **requirements.txt**.
2. Rode **scripts/gerar_dados_teste.py** e depois **app.py** pelo botão ▶. Selecione **dados/entrada/vendas_teste.xlsx**, aba **Vendas**. Limpe os dados e exporte como indicado acima.
3. Em **5. Relatório**, escolha **Gerar projeto**. Abra **Vendas.pbip** na pasta gerada dentro de `local/vN/`. A cópia contém o caminho da planilha deste computador. A pasta **modelos/vendas** é o molde do projeto e tem um marcador no lugar do caminho.
4. No Power BI Desktop, clique em **Atualizar**. Espere os dados carregarem. Pressione **F12**, escolha **Arquivo do Power BI (*.pbix)** e salve em **relatorios_power_bi/Relatorio_Vendas.pbix**. Se já houver um arquivo com alterações que deseja manter, salve a nova versão com outro nome.
5. Para uma nova exportação no mesmo caminho padrão, clique em **Relatório > Abrir painel salvo** e depois em **Atualizar** no Power BI Desktop.

O pacote de código exclui os arquivos PBIX, os dados de entrada e saída, o cache e os projetos locais. Mantenha essas exclusões ao publicar. A pasta **modelos/vendas/Vendas.Report** contém as definições de páginas e visuais em PBIR. A pasta **modelos/vendas/Vendas.SemanticModel** contém o modelo em TMDL. Para estudar as fórmulas, abra **definition/tables/Vendas.tmdl** nessa última pasta.

## Principais medidas DAX

As medidas já estão prontas. Se quiser recriá-las para estudar, use **Nova medida** uma vez para cada bloco.

```dax
Faturamento Total = SUM ( Vendas[Total] )
```

```dax
Quantidade de vendas =
COALESCE ( DISTINCTCOUNTNOBLANK ( Vendas[ID venda] ), 0 )
```

```dax
Ticket médio =
DIVIDE ( [Faturamento Total], [Quantidade de vendas] )
```

```dax
Faturamento mensal =
CALCULATE (
    [Faturamento Total],
    KEEPFILTERS ( NOT ISBLANK ( Vendas[Data da venda] ) )
)
```

**Para aprofundar** — A Microsoft documenta o [formato de projeto do Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview), a [estrutura de relatórios em PBIR](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) e a [linguagem TMDL](https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview).
