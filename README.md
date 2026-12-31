# Task automation project

**Criação e desenvolvimento · [BernardoFerreiraBrito](https://github.com/BernardoFerreiraBrito)**

Um aplicativo para Windows que ajuda a entender e organizar planilhas e explorar dados de diferentes áreas. Você escolhe uma tabela, confere os tipos, limpa uma cópia e visualiza os resultados no próprio programa.

**Versão 0.6.0 · Windows x64 · Processamento local**

## Como começar

Procure **Task-automation-project-0.6.0-Windows-x64.zip** em [Releases](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./releases). Extraia o ZIP inteiro em uma pasta nova e abra **Task automation project.exe**. A edição portátil já inclui o Python.

Para testar sem arquivos pessoais, pressione **Ctrl+E** e escolha **Excel com duas tabelas**. Selecione **A3:D5**, clique em **Usar esta área**, **Limpar** e **Relatório**. As duas vendas somam R$ 19,50. O total geral da planilha fica fora da soma.

## O que experimentar nesta edição

1. **F9 · Assistente local**. Depois de limpar vendas com data e vendedor, pergunte “Quanto vendi em janeiro?” e, em seguida, “E por vendedor?”. Para comparar períodos, use “Compare janeiro e fevereiro”. Se houver vários anos, indique o ano. Pergunte “Como calculou?” para conferir a conta. Limpe a conversa para começar de novo.
2. **F11 → Integração com sistemas → Gerar exemplo fictício**. Escolha uma pasta privada. Em **Selecionar dados e layout**, abra primeiro movimentos.txt e depois layout.json. Confira duas linhas, a conta 00000007 e o saldo de R$ 1.234,55. O primeiro movimento vale R$ 1.234,56 e o segundo desconta um centavo.
3. **F6** mostra a edição e a autoria. Use a opção de atualização se quiser consultar o GitHub. A leitura, o assistente e a integração funcionam no computador.

O assistente reconhece frases curtas, usa exemplos fictícios e consulta os indicadores disponíveis. A comparação usa os valores exibidos no painel. Confira o período da resposta. A conversa é temporária e não aciona alterações nos dados. A interpretação tem limites de vocabulário e de filtros.

Veja o [guia da integração e exemplos em Python](Aplicativo/README.md#integrar-com-outros-sistemas) e [como conferir a origem da edição](SECURITY.md#origem-do-download). O Windows pode exibir um aviso ao abrir o executável.

## Autoria e licença

O código original de BernardoFerreiraBrito usa a [licença MIT](LICENSE). Mantenha os avisos de autoria e permissão nas cópias ou partes substanciais. As dependências mantêm suas próprias licenças.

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

## Recursos

| Etapa | O que você pode fazer |
|---|---|
| Selecionar | Ler Excel .xlsx, CSV, TXT delimitado, TSV, JSON e tabelas locais de SQLite e PostgreSQL. |
| Conferir | Selecionar uma tabela, ver uma amostra e confirmar tipos de coluna. |
| Limpar | Remover duplicatas e linhas vazias, tratar datas, CPFs e números. |
| Exportar | Salvar uma cópia em Excel com resumo e ocorrências. O app confere os dados gravados. |
| Relatório | Escolher entre nove modelos de painel e salvar uma cópia em HTML ou PDF. |

Experimente com **Ctrl+E** os modelos Estoque, Recursos Humanos, Comercial, Educação e Logística. Os modelos Pessoas, Vendas, Financeiro e Genérico continuam disponíveis. Use **F5** para importar uma tabela SQL local em modo de leitura e **F9** para revisar sugestões de tipos e regras. O assistente usa um classificador local treinado com exemplos fictícios.

Use **F1** para ajustar contraste, letras e instruções. **F6** compara a versão de um ZIP baixado por você. **F7** permite escolher uma área no Excel. **F8** abre o histórico local. **F10** abre o menu de ações.

O **histórico local** vem desativado. Em **F8**, escolha **Manual** para salvar cópias quando quiser ou **Automático** para registrar cada tabela aberta. Clique em **Aplicar modo** e leia o aviso. É possível reabrir o trabalho sem o arquivo de origem. A edição 0.6.0 protege o histórico com a conta do Windows. Use **F8 → Segurança e cópias** para criar e verificar um backup criptografado. Preserve a mesma conta e o computador. As exportações comuns continuam legíveis. Ele pode incluir CPFs e colunas desmarcadas. Desativar o salvamento preserva as cópias existentes. Use **Excluir cópia** para removê-las.

Veja o [guia do aplicativo](Aplicativo/README.md) para conhecer o armazenamento e os testes. Confira os tipos e limites antes da limpeza. O suporte a leitores de tela externos ainda precisa de avaliação.

**Atualizando uma edição antiga?** Feche-a antes de migrar. A edição 0.6.0 guarda uma cópia criptografada antes da conversão. Versões anteriores não conseguem abrir o histórico protegido.

## Código e participação

- [Notas de atualização](CHANGELOG.md)
- [Segurança e privacidade](SECURITY.md)
- [Como publicar uma versão](PUBLICACAO.md)

- [Guia do aplicativo e testes](Aplicativo/README.md)
- [Plano de evolução](Aplicativo/docs/EVOLUCAO.md)
- [Como contribuir](CONTRIBUTING.md)

Use exemplos fictícios ao relatar problemas. Mantenha relatórios, planilhas de clientes e bancos de dados fora do repositório.
