"""Indicadores de cada setor. Só recebem as colunas marcadas e as linhas do filtro."""
import pandas as pd

# Nomes usados na interface, na exportação e nos perfis salvos.
ARQUIVOS = {"Estoque": "estoque_limpo.xlsx", "Recursos Humanos": "rh_limpo.xlsx",
            "Comercial": "comercial_limpo.xlsx", "Educação": "educacao_limpa.xlsx",
            "Logística": "logistica_limpa.xlsx"}
DIMENSOES = {
    "Estoque": ["Categoria", "Depósito", "Produto", "Fornecedor"],
    "Recursos Humanos": ["Departamento", "Cargo", "Situação", "Unidade"],
    "Comercial": ["Etapa", "Vendedor", "Canal", "Região", "Produto"],
    "Educação": ["Turma", "Curso", "Disciplina", "Resultado", "Unidade"],
    "Logística": ["Transportadora", "Destino", "Região", "UF", "Modalidade"],
}
GRUPOS = {
    "Depósito": ("Depósito", "Armazém", "Local de estoque", "Almoxarifado"),
    "Etapa": ("Etapa", "Fase", "Etapa da venda", "Etapa do funil", "Status", "Situação"),
    "Turma": ("Turma", "Série", "Ano escolar"), "Curso": ("Curso", "Curso superior"),
    "Disciplina": ("Disciplina", "Matéria", "Componente curricular"),
    "Unidade": ("Unidade", "Escola", "Filial", "Campus"),
    "Resultado": ("Resultado", "Situação", "Status", "Situação final"),
    "Transportadora": ("Transportadora", "Operador logístico"),
    "Destino": ("Destino", "Cidade destino", "Cidade de destino", "UF destino", "Cidade"),
}
DATAS = {
    "Estoque": ("Data do estoque", "Data do inventário", "Data de referência", "Data"),
    "Recursos Humanos": ("Data de admissão", "Admissão", "Data admissão", "Data de contratação"),
    "Comercial": ("Data de abertura", "Data da proposta", "Data da oportunidade", "Data de criação", "Data"),
    "Educação": ("Data da avaliação", "Data da prova", "Data de matrícula", "Data"),
    "Logística": ("Data de envio", "Data de expedição", "Data do pedido", "Data de saída", "Data"),
}
ESTOQUE = ("Estoque atual", "Estoque", "Saldo em estoque", "Quantidade em estoque", "Saldo atual", "Qtd em estoque")
MINIMO = ("Estoque mínimo", "Mínimo", "Ponto de reposição", "Quantidade mínima")
PREVISTA = ("Entrega prevista", "Data prevista", "Previsão de entrega", "Data prevista de entrega", "Prazo de entrega")
REAL = ("Entrega realizada", "Data da entrega", "Data de entrega", "Entrega real", "Data de entrega real", "Data efetiva")
NOTA = ("Nota final", "Média final", "Nota", "Média", "Nota da prova")
PROPOSTA = ("Valor da proposta", "Valor da oportunidade", "Valor previsto", "Valor potencial", "Valor estimado")
from scripts.cadastros_rh import SALARIOS as SALARIO


def reconhecer(tem):
    # Evite confundir uma venda com uma entrega ou uma oportunidade comercial.
    if (tem(*PREVISTA) and tem(*REAL)) or (
            tem("Transportadora", "ID entrega", "ID remessa", *REAL, *PREVISTA)
            and tem("Frete", "Valor do frete", "ID pedido", "Pedido", "Destino", "Data de envio")) or (
            tem("Transportadora") and tem(*REAL, *PREVISTA, "ID remessa")):
        return "Logística"
    if tem(*ESTOQUE, "Estoque mínimo", "Ponto de reposição") or (
            tem("SKU", "Depósito", "Armazém") and tem("Quantidade", "Saldo") and tem("Produto", "Item", "Custo unitário")):
        return "Estoque"
    if tem("Aluno", "Estudante", "ID aluno", "Turma", "Disciplina", "Curso", "Escola") and tem(
            *NOTA, "Frequência", "Presença", "Frequência (%)", "Situação final", "Resultado"):
        return "Educação"
    if tem("Oportunidade", "ID oportunidade", "ID da oportunidade", "Lead", "Proposta", "ID proposta", "Etapa do funil") or (
            tem("Etapa", "Fase", "Etapa da venda") and tem("Vendedor", "Valor", *PROPOSTA)):
        return "Comercial"
    if tem(*SALARIO, *DATAS["Recursos Humanos"], "Desligamento", "Data de desligamento", "Matrícula") and tem(
            "Cargo", "Função", "Departamento", "Setor", "Funcionário", "Colaborador"):
        return "Recursos Humanos"


def calcular(tipo, tabela, buscar, grupos, dimensao, meses, avisos):
    from scripts.indicadores import _numeros, _rotulo, _serie, formatar, _somar, _total_por_item
    from scripts.cenarios import chave
    from scripts.motor import converter_datas
    series = []

    def numeros(*opcoes):
        coluna = buscar(*opcoes)
        if coluna is None:
            rotulo = "Salário" if opcoes==SALARIO else opcoes[0]
            avisos.append(f"Falta a coluna {rotulo}. Os indicadores que dependem dela ficam indisponíveis.")
            return pd.Series(float("nan"), index=tabela.index)
        valores = _numeros(tabela[coluna])
        if valores.isna().any():
            if opcoes==SALARIO:
                avisos.append(f"A média considera {int(valores.notna().sum())} de {len(valores)} registros. Confira os salários ausentes ou inválidos.")
            else:
                avisos.append(f"{int(valores.isna().sum())} registro(s) sem número válido em {opcoes[0]}. A conta usa apenas os valores conhecidos.")
        return valores

    def rotulos(grupo):
        return tabela[grupos[grupo]].map(_rotulo) if grupo in grupos else None

    def situacoes(grupo):
        r = rotulos(grupo)
        if r is None:
            avisos.append(f"Inclua {grupo} para identificar a situação dos registros.")
            return pd.Series("", index=tabela.index, dtype="str")
        return r.map(chave)

    def grafico(titulo, grupo, valores=None, estilo="barras", moeda=False):
        if isinstance(grupo, str):
            grupo = rotulos(grupo)
        if grupo is not None and len(grupo):
            serie = _serie(titulo, grupo, valores, moeda, mensal=grupo is meses)
            if serie["itens"]:
                series.append(dict(serie, grafico=estilo))

    def percentual(parte, total):
        return formatar(100 * int(parte) / int(total)) + "%" if total else "—"

    def contar(mascara, validos):
        return formatar(mascara.sum()) if validos.any() else "—"

    n = formatar(len(tabela))
    if tipo == "Estoque":
        saldo = numeros(*ESTOQUE, "Saldo", "Quantidade", "Qtd")
        minimo = numeros(*MINIMO)
        custo = numeros("Custo unitário", "Custo médio", "Custo", "Preço unitário")
        montante = _total_por_item(saldo, custo)
        ok = saldo.notna() & minimo.notna()
        abaixo = saldo.lt(minimo) & ok
        situacao = pd.Series("Sem referência", index=tabela.index)
        situacao.loc[ok] = "Suficiente"
        situacao.loc[abaixo] = "Repor"
        situacao.loc[saldo.le(0)] = "Sem saldo"
        cartoes = [("Unidades", formatar(_somar(saldo))), ("Abaixo do mínimo", contar(abaixo, ok)),
                   ("Sem saldo", contar(saldo.le(0), saldo.notna())), ("Valor em estoque", formatar(_somar(montante), True))]
        grafico("Unidades por " + dimensao.lower(), dimensao, saldo)
        grafico("Posições do estoque", situacao, estilo="rosca")
        grafico("Unidades para repor", "Produto", (minimo - saldo).where(abaixo))
        grafico("Custo por depósito", "Depósito", montante, moeda=True)
        avisos.append("Cada linha representa uma posição de estoque. Sem saldo inclui quantidades negativas.")
    elif tipo == "Recursos Humanos":
        estado = situacoes("Situação")
        ativo = estado.isin(["ativo", "ativa", "em atividade", "trabalhando"])
        conhecido = ativo | estado.isin(["demitido", "desligado", "desligada", "inativo", "inativa", "afastado", "afastada", "ferias"])
        campo_salario = buscar(*SALARIO)
        salario = numeros(*SALARIO)
        if campo_salario:
            from scripts.cenarios import significado
            importes = [c for c in tabela if significado(c) in SALARIO]
            if len(importes)>1 or significado(campo_salario) not in {"salario","salario base","salario bruto"}:
                avisos.append(f"A média usa somente a coluna {campo_salario}, sem mudar o período da remuneração.")
            if campo_salario+"_moeda" not in tabela and not buscar("Moeda"):
                avisos.append("Salários sem moeda declarada usam R$ por padrão. Confira a unidade na origem.")
        deptos = rotulos("Departamento")
        cartoes = [("Registros", n), ("Ativos", contar(ativo, conhecido)),
                   ("Departamentos", formatar(deptos[deptos.ne("Sem categoria")].nunique()) if deptos is not None else "—"),
                   ("Salário médio", formatar(salario.mean(), True))]
        grafico("Quadro por " + dimensao.lower(), dimensao)
        grafico("Situação funcional", "Situação", estilo="rosca")
        grafico("Admissões por mês", meses, estilo="colunas")
        if dimensao != "Cargo":
            grafico("Registros por cargo", "Cargo")
        avisos.append("Uma linha por vínculo. A média inclui salários informados em todos os vínculos selecionados. O mês usa a admissão.")
    elif tipo == "Comercial":
        etapa = situacoes("Etapa")
        ganho = etapa.isin(["ganha", "ganho", "vendido", "fechada ganha", "fechado ganho", "convertida", "aprovada", "won"])
        perda = etapa.isin(["perdida", "perdido", "fechada perdida", "fechado perdido", "rejeitada", "lost"])
        aberto = etapa.isin(["aberta", "aberto", "em aberto", "negociacao", "em negociacao", "proposta",
                             "prospeccao", "contato", "qualificacao", "lead", "em andamento"])
        valor = numeros(*PROPOSTA, "Valor", "Total")
        conhecido = ganho | perda | aberto
        if (~conhecido).any():
            avisos.append("Etapas não reconhecidas aparecem na distribuição e ficam fora das contas por situação.")
        def soma(mascara):
            if not mascara.any() and conhecido.any() and valor.notna().any():
                return formatar(0, True)
            return formatar(_somar(valor[mascara]), True)
        cartoes = [("Oportunidades", n), ("Em aberto", soma(aberto)), ("Valor ganho", soma(ganho)),
                   ("Conversão", percentual(ganho.sum(), (ganho | perda).sum()))]
        grafico("Oportunidades por etapa", "Etapa", estilo="rosca")
        grupo = dimensao if dimensao != "Etapa" else "Vendedor" if "Vendedor" in grupos else "Etapa"
        grafico("Valor por " + grupo.lower(), grupo, valor, moeda=True)
        grafico("Novas oportunidades por mês", meses, estilo="linha")
        grafico("Valor ganho por canal", "Canal", valor.where(ganho), moeda=True)
        avisos.append("Cada linha conta como uma oportunidade. Conversão é a parcela ganha entre as oportunidades ganhas e perdidas.")
    elif tipo == "Educação":
        notas = numeros(*NOTA)
        estado = situacoes("Resultado")
        aprovados = estado.isin(["aprovado", "aprovada", "aprovacao"])
        reprovados = estado.isin(["reprovado", "reprovada", "reprovacao"])
        concluidos = aprovados | reprovados
        cartoes = [("Registros", n), ("Nota média", formatar(notas.mean())),
                   ("Aprovados", contar(aprovados, concluidos)), ("Aprovação", percentual(aprovados.sum(), concluidos.sum()))]
        if dimensao:
            medias = notas.groupby(rotulos(dimensao)).mean().dropna().sort_values(ascending=False)
            if len(medias):
                series.append(dict(titulo="Nota média por " + dimensao.lower(), itens=list(medias.items()), moeda=False, grafico="barras"))
        grafico("Resultados informados", "Resultado", estilo="rosca")
        grafico("Registros por disciplina", "Disciplina")
        grafico("Registros por mês", meses, estilo="colunas")
        avisos.append("A aprovação usa apenas resultados de aprovado ou reprovado informados. Uma linha por avaliação. Compare notas da mesma escala.")
    else:  # Logística
        def datas(opcoes):
            coluna = buscar(*opcoes)
            if coluna is None:
                avisos.append("Falta " + opcoes[0] + " para avaliar os prazos.")
                return pd.Series(pd.NaT, index=tabela.index, dtype="datetime64[ns]")
            return converter_datas(tabela[coluna])
        prevista, real = datas(PREVISTA), datas(REAL)
        avaliadas = prevista.notna() & real.notna()
        pontuais = avaliadas & real.le(prevista)
        frete = numeros("Frete", "Valor do frete", "Custo do frete", "Custo de transporte")
        status = pd.Series("Sem data realizada", index=tabela.index)
        status.loc[real.notna()] = "Sem previsão"
        status.loc[avaliadas] = "Em atraso"
        status.loc[pontuais] = "No prazo"
        cartoes = [("Remessas", n), ("Com entrega", formatar(real.notna().sum()) if buscar(*REAL) else "—"),
                   ("No prazo", percentual(pontuais.sum(), avaliadas.sum())), ("Frete total", formatar(_somar(frete), True))]
        grafico("Cumprimento de prazos", status, estilo="rosca")
        grafico("Frete por " + dimensao.lower(), dimensao, frete, moeda=True)
        grafico("Remessas por mês", meses, estilo="colunas")
        if dimensao != "Destino":
            grafico("Remessas por destino", "Destino")
        avisos.append("A pontualidade compara apenas entregas com previsão e realização válidas. Entregar no dia previsto conta como pontual.")
    if not series:
        avisos.append("Não há campos suficientes para montar gráficos desta seleção.")
    return cartoes, series
