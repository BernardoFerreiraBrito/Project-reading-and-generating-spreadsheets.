# Task automation project

Abra o [guia da Fase 2](docs/FASE_2.md). Para testar o relatório local, use **Ctrl + E → Limpar → Relatório**. Depois de exportar, os projetos detalhados ficam em **Relatório → Power BI**.


**Fase 1** — execute `app.py` e experimente **Ctrl + E** para abrir o exemplo fictício. Use **F1** para ajustar tema, tamanho do texto e orientação por etapa. O [guia de acessibilidade](docs/FASE_1.md) explica o restante dos atalhos.

**Fase 4 em planejamento** — leia o [plano de segurança e privacidade](docs/PRIVACIDADE.md). O Excel ainda pode conter dados originais, campos desmarcados e valores registrados na aba de problemas.

Limpe planilhas Excel e arquivos CSV com Python e analise os resultados em três painéis interativos do Power BI Desktop. A janela em português roda no computador, sem servidor. Os exemplos usam apenas dados fictícios.

![Ilustração da tela inicial com as cinco etapas de trabalho](docs/interface.png)

## Perfis e lotes

Use **Perfis e lotes → Testar lote fictício** para conferir dois arquivos e uma mudança de nome de coluna. Para repetir uma limpeza, salve as escolhas e confirme a prévia antes de processar outra pasta. O [guia da Fase 3](docs/FASE_3.md) mostra como fazer o teste, onde ficam os perfis e o que revisar no Excel.

## O que dá para explorar

![Resumo dos exemplos de Vendas, Pessoas e Genérico](docs/paineis.svg)

| Painel | Visão geral | Detalhes |
| --- | --- | --- |
| Vendas | Faturamento mensal, vendas por estado, ticket médio, produtos e vendedores | Pedidos com data, quantidade ou total ausente |
| Pessoas | Validação e repetição de CPF, preenchimento de campos, cidades e estados | CPF protegido e pendências por cadastro |
| Genérico | Valores por mês, volume por categoria e qualidade dos registros | Linhas sem categoria, data válida ou valor numérico |

Os gráficos usam medidas DAX e consultas do Power Query. Cada relatório tem uma origem separada, por isso exportar Pessoas preserva a planilha usada em Vendas.

## Executar no Windows

Use Python 3.10 ou superior, VS Code com suporte a Python e Power BI Desktop para os relatórios. O aplicativo de limpeza também funciona sem abrir o Power BI.

1. Extraia `Task_automation_project_GitHub.zip` em um caminho curto e abra a pasta `planilhas_estudo` no VS Code. A pasta mantém o nome original para que os caminhos dos scripts continuem funcionando.
2. Escolha o interpretador Python. Abra `scripts/instalar_dependencias.py` e clique em **▶ Executar Arquivo do Python**. Essa instalação usa internet para baixar as bibliotecas de `requirements.txt`.
3. Execute `scripts/gerar_dados_teste.py` em uma cópia de estudo. Ele cria ou substitui as entradas fictícias de Vendas e Pessoas em `dados/entrada/`. Para o exemplo Genérico, execute `scripts/gerar_exemplos_paineis.py`. Esse segundo script cria o CSV de exemplo e as três planilhas de saída, preservando os arquivos existentes.
4. Execute `app.py` para abrir o **Task automation project**.

## Usar o aplicativo em cinco etapas

1. **Selecionar** — escolha um Excel ou CSV. Para o primeiro teste, abra `dados/entrada/vendas_teste.xlsx` e selecione a aba **Vendas**.
2. **Conferir** — na aba **Colunas**, marque os campos a tratar e ajuste os tipos ao lado dos nomes. Confira a prévia e o modelo de relatório sugerido. As colunas desmarcadas ficam fora da prévia e permanecem na cópia exportada.
3. **Limpar** — na aba **Limpeza**, escolha as correções. No exemplo de Pessoas, mantenha o tratamento de CPF marcado. Depois de limpar, o cartão **Ocorrências** mostra o total de problemas registrados antes do filtro de exportação. Uma linha pode ter mais de um problema.
4. **Exportar** — ordene, filtre ou reorganize as colunas e salve a cópia em Excel. Confira as abas **Dados limpos**, **Resumo** e **Linhas com problema**.
5. **Relatório** — clique em **Gerar projeto** para criar um `.pbip` ligado ao Excel recém-exportado. Ele fica em uma pasta numerada, como `local/v1/`. No Power BI Desktop, abra o projeto e clique em **Página Inicial > Atualizar**.

**Exportou em outra pasta?** Use **Gerar projeto**. A nova cópia usa o caminho escolhido na exportação. Em Pessoas, o CPF aparece mascarado por padrão. Marque **Ocultar todo o CPF** antes de gerar para esconder também os seis dígitos centrais.

## Reutilizar o painel salvo

Use os nomes e caminhos abaixo se quiser atualizar o mesmo painel a cada exportação. Com o projeto aberto e atualizado no Power BI, pressione **F12**, escolha **Arquivo do Power BI (*.pbix)** e salve o relatório na pasta indicada.

| Tipo | Origem em `dados/saida/` | Arquivo em `relatorios_power_bi/` |
| --- | --- | --- |
| Vendas | `dados_limpos.xlsx` | `Relatorio_Vendas.pbix` |
| Pessoas | `pessoas_limpos.xlsx` | `Relatorio_Pessoas.pbix` |
| Genérico | `generico_limpos.xlsx` | `Relatorio_Generico.pbix` |

Quando o PBIX existir e você tiver exportado para o caminho padrão do painel, use **Relatório > Abrir painel salvo**. No Power BI Desktop, clique em **Atualizar**. Se o modelo avisar que faltam colunas, revise os cabeçalhos no Excel.

Para montar os três projetos de exemplo de uma só vez, execute `scripts/gerar_exemplos_paineis.py` e depois `scripts/montar_paineis.py`. Abra os projetos em `local/vN/`, onde N é o número da versão. O [guia dos painéis](docs/power_bi/PAINEIS.md) mostra a sequência completa.

## Estudar e conferir

- [Guia dos três painéis, exemplos, DAX e proteção do CPF](docs/power_bi/PAINEIS.md)
- [Personalização do relatório de Vendas](docs/power_bi/PAINEL_VENDAS.md)
- [Montagem manual no Power BI](docs/power_bi/FASE_A.md)
- [Seleção e prévia](ETAPA_2.md) · [Limpeza](ETAPA_3.md) · [Organização e exportação](ETAPA_4.md)

Execute `scripts/verificar_paineis.py` para conferir os indicadores dos exemplos, a interpretação de datas, a preservação das bases e as duas opções de proteção do CPF. Use `scripts/verificar_interface.py` para testar os cinco passos com dados fictícios. Os testes usam pastas temporárias e simulam a abertura do Power BI. Para a conferência visual, abra os projetos no Power BI Desktop.

## Personalizar a interface

As cores, o tamanho dos textos e os estilos dos controles ficam em `scripts/visual.py`. Os ícones estão em `recursos/`. Para redesenhá-los, ajuste as cores em `scripts/desenhar_icones.py` e execute o arquivo com Pillow instalado. Abra o aplicativo de novo para ver o resultado.

## Organização do código

| Pasta | Conteúdo |
| --- | --- |
| `scripts/` | Geradores, testes e preparação do pacote de publicação |
| `recursos/` | Ícones e ilustração de abertura do aplicativo |
| `modelos/` | Projetos editáveis com páginas PBIR, modelo TMDL e tema de cada painel |
| `docs/` | Guias de uso e publicação |
| `dados/` | Entradas e saídas locais excluídas do Git |
| `local/` | Cópias geradas com os caminhos do computador e pacotes locais |
| `relatorios_power_bi/` | Arquivos PBIX usados pelo aplicativo, excluídos do Git |

## Compartilhar o projeto

Use apenas exemplos fictícios. O script `scripts/preparar_publicacao.py` prepara uma cópia para revisão local. Os arquivos PBIX contêm dados importados e ficam fora do pacote, assim como Excel, CSV, caches e caminhos de trabalho.

Consulte [Como preparar a publicação](docs/PUBLICACAO.md) e [Como contribuir](CONTRIBUTING.md).
