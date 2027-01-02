<div align="center">

<img src="Aplicativo/recursos/marca.png" width="72" alt="">

# Task automation project

**Da planilha ao painel, direto no seu computador.**

[![Edição Windows](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./actions/workflows/windows.yml/badge.svg)](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./actions/workflows/windows.yml)
[![Versão](https://img.shields.io/badge/Windows_x64-v0.7.1-17365e?labelColor=10192e)](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./actions/workflows/windows.yml)
[![Licença](https://img.shields.io/badge/licença-MIT-584099?labelColor=10192e)](LICENSE)

**[↓ Última versão estável para Windows x64](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./releases/latest)**　 · 　[Novidades](CHANGELOG.md)　 · 　[Manual](Aplicativo/README.md)　 · 　[Contribuir](CONTRIBUTING.md)

</div>

Você recebe arquivos de vários lugares, precisa fechar os números do mês e quer saber de onde veio uma diferença. O **Task automation project** permite reunir tabelas, revisar os dados e montar um painel no Windows. O arquivo original fica intacto.

<img src="Aplicativo/docs/visao.svg" width="100%" alt="Exemplo ilustrativo. Selecione a tabela, confira as colunas, limpe e exporte uma cópia. Duas vendas somam R$ 19,50 no relatório.">

<div align="center">

[Primeiro uso](#primeiro-uso)　 · 　[Painéis](#painéis)　 · 　[Conferência](#conferência)　 · 　[Atalhos](#atalhos)　 · 　[Privacidade](#privacidade)

</div>

## O que mudou na leitura

O modelo reconheceu **359 de 360** colunas fictícias e **32 de 35** colunas nas oito bases públicas reservadas. Os casos em dúvida permaneceram como texto. Confira [como os testes foram feitos e quais são os limites](Aplicativo/docs/EVOLUCAO.md#como-testamos-a-versão-071).

Em **Recursos Humanos**, o salário médio mantém a moeda e os centavos. Confira a aba **Linhas com problema** antes de compartilhar o resultado.

## Primeiro uso

> [!NOTE]
> A edição 0.7.1 inclui o **modelo geral 1.1.0**. Todas as instalações dessa edição recebem a mesma base de formatos. **Ensinar este tipo** personaliza apenas sua conta do Windows. Em **F6**, confira o modelo ativo e procure atualizações. O programa funciona offline.

1. Na [página de versões](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./releases/latest), baixe o arquivo cujo nome termina em **Windows-x64.zip**. Ele inclui o Python. Você pode usar o aplicativo sem instalar Excel ou Power BI.
2. Extraia a pasta inteira em um local novo. Abra **Task automation project.exe** e mantenha a pasta **Aplicativo** ao lado dele.
3. Pressione **Ctrl+E** e escolha **Excel com duas tabelas** para experimentar com dados fictícios.
4. Selecione a área **A3:D5** e clique em **Usar esta área**. Confira as duas vendas na prévia e clique em **Limpar**.
5. Clique em **Exportar** para salvar uma cópia ou em **Relatório** para ver o painel. Confira o faturamento de **R$ 19,50**. Se incluir a linha de total da planilha, você contará o mesmo valor duas vezes.

> [!TIP]
> Durante a leitura, o programa mostra a etapa em andamento e bloqueia uma segunda seleção. No modo iniciante, o botão da próxima etapa recebe um destaque suave. Use **F1** para ajustar a aparência e a orientação.

## Analisar colunas

Em **Colunas → Analisar colunas · IA**, compare os formatos sugeridos e confira colunas vazias, repetidas e índices de exportação. Escolha o que deseja retirar da cópia. O aprendizado opcional guarda padrões de formato no computador. [Entenda o modelo e as cinco novas regras de limpeza](Aplicativo/README.md#diagnóstico-local-de-planilhas).

## Painéis

Escolha um dos nove modelos ou aproveite a sugestão feita a partir dos cabeçalhos. Confira as colunas usadas, filtre os resultados e personalize os cartões e gráficos. Para compartilhar, salve uma cópia em HTML ou PDF.

| Modelo | Pergunta que o painel ajuda a responder |
|:--|:--|
| **Financeiro** | Quanto custa parcelar a compra? Como o preço do fornecedor mudou? Quanto entrou e saiu do caixa? |
| **Vendas** | Qual foi o faturamento por mês, produto e vendedor? Qual foi o ticket médio? |
| **Estoque** | Quais produtos ficaram abaixo do mínimo na última posição disponível? |
| **Recursos Humanos** | Como estão distribuídos os vínculos, departamentos e salários? |
| **Pessoas** | Há CPFs inválidos ou repetidos entre os cadastros? |
| **Comercial** | Quanto permanece em negociação e quantas oportunidades foram ganhas? |
| **Educação** | Qual foi a média por turma e quantas aprovações foram registradas? |
| **Logística** | Qual foi o custo de frete e quantas entregas chegaram no prazo? |
| **Genérico** | Como os valores variam por data e categoria? Como evoluiu cada série do Banco Central? |

<details>
<summary><strong>Exemplo de compras e juros</strong></summary>

Uma proposta de R$ 1.000 à vista com entrada de R$ 100 e quatro parcelas de R$ 275 custa R$ 1.200 a prazo. A diferença de R$ 200 representa um acréscimo total de 20%. Só a diferença de preço não revela a taxa mensal.

Para calcular um contrato, use **Capital**, **Taxa mensal**, **Meses** e **Regime**. Com R$ 1.000 a 2% por mês durante três meses, os juros simples somam R$ 60,00 e os compostos somam R$ 61,21. Confira o [guia financeiro](Aplicativo/README.md#como-o-financeiro-escolhe-o-cálculo).

</details>

### Como apresentar o lucro do trimestre

| Passo | Escolha no aplicativo |
|:--|:--|
| 1. Confira as datas | Em **Conferir**, escolha **Data EUA** para mês/dia ou **Data Europa** para dia/mês. |
| 2. Separe as moedas | Em **Relatório → Moeda**, escolha por exemplo **USD** ou **EUR**. Os cálculos usam a moeda de origem. |
| 3. Escolha o período | Em **Agrupar datas**, escolha **Trimestral**. Em **Período**, **2025-T1** reúne janeiro, fevereiro e março de 2025. |
| 4. Revise os totais | Em **Conferir linhas**, veja o motivo do alerta. Use **Retirar do painel** para simular o resultado sem o lançamento. **Reincluir** desfaz a retirada. |
| 5. Prepare a apresentação | Em **Personalizar**, mantenha os gráficos automáticos ou escolha a apresentação de cada série. **F2** lê os valores completos dos cartões. |

O painel usa o lucro informado na planilha. Para conhecer o formato das colunas e os limites da leitura, veja [Moedas e períodos](Aplicativo/README.md#moedas-e-períodos).

## Conferência

> [!IMPORTANT]
> **Uma linha pode ter mais de um aviso.** Clique em **Conferir linhas** para ver onde está a dúvida e como ela pode afetar a conta. Se um preço estiver ilegível, por exemplo, o faturamento pode ficar incompleto. Confira a origem e corrija a cópia ou continue com a ressalva. Ao mudar os filtros do painel, os alertas acompanham os registros exibidos.


| Entrada | O que conferir |
|:--|:--|
| Excel (.xlsx) | Aba, cabeçalho e intervalo. Exclua subtotais e confira o resultado das fórmulas. |
| CSV, TSV e TXT delimitado | Separador, acentos e códigos com zeros à esquerda. |
| JSON | Escolha a tabela de registros. Confira se os campos esperados aparecem. |
| SQLite e PostgreSQL local | Selecione a tabela de origem. O histórico do aplicativo é separado. |

A cópia em Excel reúne os dados limpos, o resumo e as linhas com problema. O painel apresenta os indicadores. Uma data impossível, uma venda sem preço e um total divergente pedem revisões diferentes. Use a **Central de inconsistências** para localizar os registros.

**Um número pode estar bem escrito e ainda estar errado.** Para procurar diferenças de cadastro, abra a tabela atual e acesse **F11 → Comparar versões → Validar com referência**. Use uma base confiável com um identificador único, como o código do produto. Confira as diferenças antes de substituir qualquer informação.

[Como testamos a leitura](Aplicativo/docs/EVOLUCAO.md#verificação-da-leitura) · [Como conferir a limpeza](Aplicativo/README.md#como-conferir-a-limpeza)

### Como corrigir várias células de uma vez

Em **Conferir linhas → Corrigir em lote**, clique em **Aplicar tudo**. O aplicativo verifica todas as páginas do filtro e pede confirmação. Para examinar os exemplos primeiro, use **Ver prévia**. A opção de deixar campos ilegíveis em branco começa desligada. **Desfazer** reverte o lote enquanto a central está aberta.

A validação de CPF tenta recuperar zeros iniciais perdidos em documentos de 9 ou 10 dígitos. A central mostra apenas CPFs inválidos. Repetições continuam disponíveis para análise no painel de Pessoas.

Veja o [plano de melhorias da central](Aplicativo/docs/EVOLUCAO.md#plano-de-melhorias-da-central).

Se um erro de digitação se repete, selecione um exemplo em **Por linha** e escolha **Substituir valores iguais** na aba de lote. O aplicativo procura o mesmo valor na mesma coluna com o mesmo aviso. Veja [como usar as regras de correção](Aplicativo/README.md#correções-em-lote).

## Atalhos

| Tecla | O que você pode fazer |
|:--|:--|
| **F1** | Ajustar o modo iniciante, o contraste e os temas em azul e âmbar para daltonismo. |
| **F4** | Salvar regras de limpeza e marcar perfis favoritos para arquivos recorrentes. |
| **F6** | Conferir a versão e procurar atualizações do GitHub. |
| **F8** | Ativar, consultar ou administrar o histórico local. |
| **F9** | Perguntar “Quanto vendi em janeiro?” e depois “E por vendedor?”. O assistente usa regras locais e entende um conjunto limitado de perguntas. |
| **F11** | Revisar inconsistências, comparar versões, automatizar uma pasta ou testar a integração com outro sistema. |

## Privacidade

A leitura, a limpeza e os painéis funcionam localmente. A busca de atualizações usa a internet. O histórico começa desativado e, quando habilitado, usa a proteção da conta do Windows. As exportações podem conter dados pessoais. Revise o conteúdo e o destino antes de compartilhar. Nos cadastros de RH, use apenas informações autodeclaradas.

O Windows pode mostrar um aviso ao abrir o programa. A comprovação de origem disponível no GitHub e o certificado de assinatura de um executável são verificações distintas. Veja [como conferir o download](SECURITY.md#origem-do-download).

## Para quem desenvolve

- [Abrir o projeto no VS Code](Aplicativo/README.md#estudar-no-vs-code) e executar o código Python.
- [Integrar com outros sistemas](Aplicativo/README.md#integrar-com-outros-sistemas) usando arquivos e um layout local.
- [Sugerir uma melhoria ou relatar um problema](https://github.com/BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets./issues) com um exemplo fictício e o resultado esperado.
- [Consultar a publicação](PUBLICACAO.md) e o [histórico de mudanças](CHANGELOG.md).

---

<div align="center">

Criado e desenvolvido por **[BernardoFerreiraBrito](https://github.com/BernardoFerreiraBrito)**　 · 　[Licença MIT](LICENSE)

</div>
