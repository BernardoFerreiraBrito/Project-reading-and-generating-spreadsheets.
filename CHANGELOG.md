# Histórico de versões

## 0.7.1 · Leitura, rótulos e salários

- O modelo geral 1.1.0 reconhece períodos e datas com hora. A memória da conta continua compatível.
- O diagnóstico identifica números contábeis, datas por extenso e medições inteiras com unidades.
- A cópia do Excel conserva horários e fusos em coluna adicional quando a data é padronizada.
- Remuneração, salário base, líquido, mensal e anual têm formatação monetária. A conferência reabre o arquivo e verifica a máscara. O salário médio mostra os centavos na tela, no HTML e no PDF.
- A limpeza preserva marcas com maiúsculas internas e siglas curtas em produtos. Os painéis distinguem m² de m2. A tabela do PDF quebra rótulos compridos em mais de uma linha.
- A compilação executa testes com gabarito de leitura, limpeza, exportação e relatórios.

## 0.7.0 · Modelo geral e preferências locais

- O modelo geral 1.0.0 acompanha o aplicativo. F6 e o diagnóstico mostram a versão ativa.
- São 640 perfis sintéticos e 217 de fontes públicas. Melhorias para números com agrupamento de milhar e colunas com símbolos de moeda parciais.
- A edição preserva os tipos ensinados na 0.6.6. O diagnóstico indica a origem das sugestões.
- A compilação testa duas instalações simuladas, a leitura offline e a recusa de pacotes incompletos.

## 0.6.6 · Diagnóstico de colunas e aprendizado local

- Leitura em blocos, reaproveitamento da numeração física e validação de campos de todas as linhas.
- Sugestão de tipos com exemplos fictícios e aprendizado opcional protegido pelo Windows.
- Escolha de colunas dispensáveis na cópia, cinco regras adicionais e alertas de valores atípicos.

## 0.6.5 · Correção direta e validação de CPF

- Aplicar tudo inicia a validação do lote e pede confirmação. Ver prévia é opcional.
- A central explica quando não há uma correção automática. É possível deixar campos ilegíveis em branco na cópia.
- A limpeza testa os zeros iniciais de CPFs de 9 ou 10 dígitos em qualquer modelo. CPFs repetidos deixam de gerar ocorrências na central e na aba de problemas.
- O teste da interface verifica o clique direto em 215 linhas, o cancelamento e a reversão.

## 0.6.4 · Correção em lote e carregamento leve

- A Central de inconsistências tem as abas Por linha e Corrigir em lote. A prévia valida as mudanças antes da confirmação e permite desfazer o conjunto.
- Regras para datas, números e substituições de valores iguais. O cálculo de totais vazios é opcional.
- A central reaproveita a lista de avisos e os controles. Ao avançar de página, só atualiza as 100 ocorrências visíveis.
- O carregamento mostra uma mensagem curta e mantém o bloqueio de ações simultâneas.

## 0.6.3 · Períodos, moedas e gráficos

- Filtros mensais, trimestrais e semestrais por ano, com aviso de meses sem registros.
- Leitura de lucro, códigos monetários, símbolos e datas internacionais. Filtro por moeda sem conversão cambial.
- Valores abreviados nos cartões e gráficos. F2 preserva a leitura completa. Escolha automática ou manual e gráficos no PDF.
- Avisos sobre pedidos em arquivos diferentes e valores fora do padrão. Retirada reversível de linhas somente no painel.

## 0.6.2 · Avisos durante a leitura e a geração de relatórios

- A prévia, a exportação e o painel mostram as linhas com alertas e o possível impacto dos dados na análise.
- A central de inconsistências permite filtrar por motivo e navegar em páginas de cem avisos. A edição ocorre na cópia de trabalho.
- A limpeza sinaliza possíveis subtotais e misturas de formatos. Cada filtro do painel recalcula as linhas afetadas.
- O carregamento mostra a operação em curso, inclusive ao calcular indicadores e salvar relatórios. O Excel traz orientações na aba Resumo.

## 0.6.1 · Conferência de dados e orientação na tela

- Indicador de carregamento, tempo decorrido, bloqueio de ações simultâneas e destaque da próxima etapa.
- Leitura de datas internacionais e números de série, identificação de cabeçalhos em inglês e tratamento de moedas.
- Conferência de totais, lacunas, prazos e taxas. Comparação com cadastro de referência pelo F11.
- Verificação do caminho completo de 16 exemplos em seis formatos e documentação dos limites da limpeza automática.

## 0.6.0 · Consultas e integração local

- F9 passa a reconhecer o contexto de uma pergunta anterior, comparar meses e detalhar indicadores por grupo.
- F11 oferece leitura por layout v1, exemplos fictícios e conferência de totais. Também há uma API Python e execução sem janela com retorno JSON.
- Crédito de BernardoFerreiraBrito em F6, no executável e na licença MIT do código original.
- A publicação automática inclui uma prova de origem do GitHub para o ZIP e o executável. A assinatura de editor Windows ainda depende de aprovação externa.

## 0.5.0 · Ferramentas e acessibilidade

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


## 0.4.0 · Proteção local · Em avaliação

- Criptografia do histórico SQLite com a conta do Windows. Gravações anteriores ficam pausadas até a migração confirmada em F8.
- Backup criptografado antes da migração. Verificação e restauração em **F8 → Segurança e cópias**.
- Criação opcional de cópias protegidas de documentos. O Excel e o HTML convencionais continuam legíveis.
- Pacotes separados para o código e os usuários do aplicativo portátil.

**Atualização importante.** Feche as versões anteriores e preserve seus arquivos de origem. Após migrar o histórico, use a mesma conta do Windows no mesmo computador e a edição 0.4.0 ou uma versão compatível. Não conte com o backup protegido para recuperar os dados após perder o perfil ou reinstalar o Windows.

## 0.3.0 · Novos painéis

- Estoque, Recursos Humanos, Comercial, Educação e Logística.
- Importação local de SQLite e PostgreSQL em F5. Sugestões locais em F9.

## 0.2.1 · Relatórios

- O resumo da limpeza saiu dos indicadores e do HTML. Continua na revisão e no Excel.

## 0.2.0 · Histórico

- Modos de salvamento, reabertura e exclusão de trabalhos em F8.
