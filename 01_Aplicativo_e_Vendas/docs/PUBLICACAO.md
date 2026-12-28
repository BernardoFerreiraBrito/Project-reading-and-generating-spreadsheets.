# Task automation project — Preparar a publicação

O arquivo de entrega é `Task_automation_project_GitHub.zip`. Ele contém a pasta `planilhas_estudo/`, cujo nome foi preservado para manter os caminhos do aplicativo. Os três modelos usam um marcador no lugar do caminho do Excel. O script cria a cópia com o caminho deste computador apenas em `local/`.

## Preparar uma versão

1. No VS Code, execute `scripts/verificar_paineis.py`. Ele usa dados fictícios em uma pasta temporária e mostra o resultado da conferência.
2. Execute `scripts/preparar_publicacao.py`. Abra a pasta `local/` e localize o novo ZIP pelo nome mostrado no terminal. Se já recebeu um ZIP preparado, pode ir direto à etapa seguinte.
3. Extraia o pacote em uma pasta separada. Abra **planilhas_estudo**. Confira se `README.md`, `.gitignore`, `.github/`, `modelos/`, `docs/`, `recursos/`, `app.py` e `scripts/` aparecem juntos na raiz.
4. Teste a instalação em uma segunda cópia seguindo o [README](../README.md). Confira os números do [guia dos painéis](power_bi/PAINEIS.md).

### Verificar o fluxo do aplicativo

- Execute **Selecionar → Conferir → Limpar → Exportar → Relatório** com um exemplo fictício. Exporte em uma pasta alternativa e clique em **Gerar projeto**. Abra o `.pbip` e clique em **Atualizar** no Power BI Desktop.
- Em Pessoas, confira a máscara parcial e gere outra versão com **Ocultar todo o CPF**. Confira a aba **Detalhes** depois de atualizar.
- Com a exportação no caminho padrão e o PBIX correspondente salvo em `relatorios_power_bi/`, confira também **Abrir painel salvo**.

## Revisar antes de enviar

- Confira o conteúdo dos arquivos de texto e das imagens. Não inclua informações reais de clientes, caminhos pessoais, senhas ou chaves.
- Em cada arquivo `expressions.tmdl` dos três modelos, confirme que a origem usa `__PLANILHA__`. Os projetos de `local/` têm o caminho real do Excel e ficam no computador.
- Os arquivos de dados, os PBIX, o ambiente Python e o cache do Power BI ficam de fora. O exemplo público é reproduzido pelos scripts Python.
- Revise o nome do projeto, sua descrição e os termos de uso que deseja oferecer. Nenhuma licença foi escolhida automaticamente.

## Publicar quando decidir

Abra no VS Code a pasta extraída que contém o README. Na área **Controle do Código-Fonte**, inicialize o repositório se necessário. Confira a lista de alterações, selecione os arquivos que deseja incluir e registre a primeira versão. Uma mensagem possível é **Adiciona limpeza de planilhas e três painéis do Power BI**.

Se optar por publicar no GitHub, selecione a conta, confira a visibilidade desejada e revise o conteúdo antes de confirmar o envio. Publique os arquivos extraídos, com o README na raiz. O script de preparação termina ao criar o ZIP local.

## Como manter a estrutura

Altere os modelos em `modelos/` somente se quiser que as mudanças entrem em versões futuras. Edições feitas em um PBIX local não voltam sozinhas para o modelo. O gerador cria uma pasta numerada para cada execução e preserva as anteriores. Se acrescentar novos tipos de arquivos públicos, confira a lista `INCLUIR` do script de preparação.
