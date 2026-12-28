# Task automation project — Exportar

Depois de limpar a planilha, organize uma cópia antes de salvá-la. O aplicativo recusa o arquivo de entrada como destino.

## Como organizar os dados

- **Ordenar** — escolha a coluna e a ordem crescente ou decrescente. Confira os tipos Data, Valor e Número antes de ordenar.
- **Filtrar** — procure um trecho ou um conteúdo exato em uma coluna.
- **Renomear e reordenar** — use nomes únicos e escolha a posição de cada coluna, começando em 1.

## Como abrir

1. No VS Code, abra `app.py`.
2. Clique em **Executar Arquivo do Python** (ícone de triângulo no canto superior direito do editor).
3. Na janela, clique em **1. Selecionar** e escolha arquivos de teste em `dados/entrada`.

## Como testar

Para verificar o estilo sem abrir uma planilha real, abra `scripts/verificar_exportacao_formatada.py` no VS Code e clique em **Executar Arquivo do Python**. O teste usa dados fictícios em uma pasta temporária e confere as cores, os filtros, os formatos e os painéis congelados.

### Juntar arquivos

1. Selecione dois arquivos de vendas ou dois arquivos de pessoas que tenham as mesmas colunas.
2. Clique em **Juntar arquivos compatíveis** no painel esquerdo.
3. Confira a mensagem com os nomes dos arquivos e o total de linhas.
4. Se os cabeçalhos não forem iguais ou estiverem em outra ordem, o arquivo aparece como ignorado.

### Limpar e exportar

1. Clique em **2. Conferir**, escolha as opções de limpeza e clique em **3. Limpar**.
2. Confira se o tipo de relatório corresponde à planilha e clique em **4. Exportar**.
3. Experimente ordenar uma coluna, filtrar uma categoria e mover outra coluna para uma posição diferente.
4. Clique em **Salvar arquivo novo**. O seletor começa na pasta `dados/saida/`. Cancelar a janela não cria um arquivo.
5. Abra o Excel criado e confira as três abas.

| Aba | O que conferir |
| --- | --- |
| Dados limpos | Tabela com os títulos na primeira linha, filtros e indicadores de validade. É a aba lida pelo Power BI. |
| Resumo | Arquivos de origem, contagens da limpeza e número de linhas exportadas. |
| Linhas com problema | Arquivo, linha, coluna, problema e valor original. Use essas referências para revisar até mesmo uma junção de arquivos. |

## Escolher a origem do relatório

O nome sugerido depende do tipo de relatório. Use `dados_limpos.xlsx` para Vendas, `pessoas_limpos.xlsx` para Pessoas ou `generico_limpos.xlsx` para Genérico. Preserve uma cópia das exportações anteriores que quiser manter.

Em **5. Relatório**, clique em **Gerar projeto** para usar o Excel que acabou de exportar, inclusive se escolheu outro nome ou pasta. Em Pessoas, marque **Ocultar todo o CPF** se quiser esconder todos os dígitos em vez de mostrar a máscara parcial.

Se o arquivo PBIX já estiver em `relatorios_power_bi/` com o nome esperado e você tiver exportado para o caminho padrão, use **Abrir painel salvo**. Nos dois casos, clique em **Página Inicial > Atualizar** no Power BI Desktop.

Veja o [guia dos três painéis](docs/power_bi/PAINEIS.md) para conferir os resultados e salvar o PBIX.
