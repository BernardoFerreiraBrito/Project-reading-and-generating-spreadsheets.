# Task automation project — Limpar

## Sugestão e correção dos tipos

Depois de selecionar uma planilha, o programa analisa os nomes das colunas e
sugere tipos como Nome, CPF, Data, Valor, Produto, Vendedor, Cidade e Estado.
Na aba **Colunas**, à esquerda, ajuste o tipo no menu ao lado de cada nome.
Essa escolha controla quais transformações específicas serão aplicadas.

## Opções de limpeza

Na aba **Limpeza**, as caixas começam marcadas. Desative as ações que quiser antes de clicar em **3. Limpar**.

- Remove linhas totalmente vazias e cópias idênticas.
- Retira espaços externos nas colunas marcadas para tratamento.
- Padroniza nomes, produtos, vendedores e cidades. As siglas dos estados ficam em maiúsculas.
- Formata CPFs como texto e cria colunas `_valido` e `_repetido`.
- Padroniza datas válidas para `dd/mm/aaaa` e cria a coluna `_valida`.
- Converte valores brasileiros, por exemplo `R$ 1.234,56`, em número e cria
  `_valido`.

Datas ou valores que não puderem ser interpretados ficam registrados como
problemas. CPF inválido e CPF repetido também ficam marcados. O quadro de prévia
mostra as colunas de situação que forem criadas.

## Como testar

1. Abra `app.py` no VS Code e clique em **Executar Arquivo do Python**.
2. Selecione `vendas_teste.xlsx` e deixe a aba `Vendas` ativa.
3. Em **2. Conferir**, verifique se `Data da venda` recebeu o tipo Data, `CPF cliente` recebeu CPF e `Valor unitário` e `Total` receberam Valor.
4. Desmarque `Remover linhas duplicadas` e clique em **3. Limpar**. A prévia
   deve manter a cópia repetida e mostrar os indicadores de CPF, data e valor. Ative a remoção de duplicadas novamente antes do próximo teste.
5. Selecione `pessoas_teste.xlsx`, aba `Pessoas`, e clique em **3. Limpar**.
   Confira os CPFs com zero inicial, inválido e repetido.
6. Selecione os arquivos CSV e repita a conferência. A detecção de separador e
   codificação da etapa 2 continua ativa.

O aplicativo não salva por cima dos arquivos de entrada. Nesta etapa, a tabela
limpa e a lista de problemas ficam na memória do programa. Siga para [Exportar](ETAPA_4.md) para criar o novo arquivo e acessar **5. Relatório**.
