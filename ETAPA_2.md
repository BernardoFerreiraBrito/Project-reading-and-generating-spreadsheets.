# Task automation project — Selecionar e conferir

Neste guia, pratique os dois primeiros passos de **Selecionar → Conferir → Limpar → Exportar → Relatório**.

## O que esta janela faz

- Seleciona um ou vários arquivos `.xlsx` e `.csv`.
- Permite alternar entre os arquivos selecionados.
- Mostra as abas de um arquivo Excel para você escolher.
- Detecta separador (`;` ou `,`) e codificação (`UTF-8` ou `Latin-1`) dos CSVs.
- Lê valores como texto para preservar CPFs e códigos com zero à esquerda.
- Permite marcar as colunas e mostra até 100 linhas na prévia.
- Preserva os arquivos originais.

## Preparar as bibliotecas pelo VS Code

1. Abra `scripts/instalar_dependencias.py` no VS Code.
2. Confira o interpretador selecionado. Se você criou o ambiente `.venv`,
   o caminho termina em `.venv\Scripts\python.exe`.
3. Clique no ícone **Executar Arquivo do Python** no alto à direita.
4. Aguarde a mensagem `Instalação concluída` na área de saída do VS Code.

Esse instalador chama o `pip` por meio do Python selecionado e lê as bibliotecas
de `requirements.txt`.

## Abrir e testar a janela

1. Execute `scripts/gerar_dados_teste.py` em uma cópia de estudo para criar as quatro entradas fictícias. O gerador substitui as entradas de mesmo nome. Depois, abra `app.py` no VS Code.
2. Clique em **Executar Arquivo do Python**.
3. Na janela, clique em **1. Selecionar** e escolha os quatro arquivos em
   `dados/entrada`.
4. Use o menu **Arquivo** para alternar entre eles. Nos arquivos Excel,
   escolha `Vendas` ou `Pessoas`. Experimente também a aba `Instruções`.
5. Desmarque uma coluna e clique em **2. Conferir**. A tabela deve mostrar só as
   colunas marcadas.
6. Abra os dois CSVs e confira no rodapé que um usa ponto e vírgula/Latin-1 e o
   outro vírgula/UTF-8.

## O que observar

- Os CSVs não devem aparecer como uma coluna única.
- A coluna CPF de `pessoas_virgula_utf8.csv` deve manter o CPF que começa com `00`.
- O valor `(vazio)` identifica células sem conteúdo.
- Se uma planilha der erro, a mensagem mostra o tipo do erro e uma pista para
  conferir o arquivo.

Se a janela abrir e esses passos funcionarem, a etapa 2 está validada. As
sugestões de tipo e as opções de limpeza estão descritas em [Limpar](ETAPA_3.md).
