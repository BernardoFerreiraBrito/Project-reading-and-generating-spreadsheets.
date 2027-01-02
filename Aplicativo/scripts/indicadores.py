"""Cálculos locais dos painéis. A janela e o HTML recebem o mesmo resumo."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
import re
import unicodedata

import pandas as pd
from scripts import periodos as ciclos, moedas as divisas
if __package__:
    from . import series_sgs, cenarios as cenario, financeiro, compras, setores
else:
    import series_sgs, cenarios as cenario, financeiro, compras, setores


def formatar(valor, moeda=False):
    """Exibe uma contagem ou um valor em português, sem mudar a região do Windows."""
    try:
        numero = Decimal(str(valor))
        if not numero.is_finite():
            return "—"
        if not moeda and numero == numero.to_integral_value():
            return f"{int(numero):,}".replace(",", ".")
        arredondado = numero.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        texto = f"{arredondado:,.2f}".translate(str.maketrans(",.", ".,"))
        return ((moeda + " ") if isinstance(moeda, str) and moeda else "R$ " if moeda else "") + texto
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        return "—"


_chave = cenario.chave


def _rotulo(valor):
    """Reduz exposição acidental em rótulos. Não é um mecanismo de anonimização."""
    if pd.isna(valor) or not str(valor).strip():
        return "Sem categoria"
    texto = unicodedata.normalize("NFKC", str(valor)).strip()
    if (len(texto) > 64 or len(texto.split()) > 9 or len(re.findall(r"\d", texto)) >= 7
            or re.search(r"@|\*{2}|[\r\n]|https?://|\b(cpf|e-?mail|telefone)\b", texto, re.I)
            or any(unicodedata.category(c).startswith("C") for c in texto)):
        return "Rótulo oculto"
    # Confira caracteres equivalentes acima, mas não junte rótulos como m² e m2.
    texto = " ".join(unicodedata.normalize("NFC", str(valor)).split())
    # "Todas" tem uma função especial no seletor.
    return texto + " (categoria)" if texto in {"Todas", "Sem categoria", "Rótulo oculto"} else texto


def _numeros(coluna):
    from scripts.motor import converter_valor
    return pd.to_numeric(coluna.map(converter_valor), errors="coerce").astype("float64")


def _somar(valores):
    """Some em decimal para que meio centavo no ticket seja arredondado corretamente."""
    if valores is None:
        return None
    conhecidos = valores.dropna()
    return sum((Decimal(str(v)) for v in conhecidos), Decimal(0)) if len(conhecidos) else None


def _total_por_item(quantidades, precos):
    def calcular(qtd, preco):
        if pd.isna(qtd) or pd.isna(preco):
            return float("nan")
        valor = Decimal(str(qtd)) * Decimal(str(preco))
        try:
            return float(valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        except InvalidOperation:
            return float("nan")
    return pd.Series([calcular(q, p) for q, p in zip(quantidades, precos)],
                     index=quantidades.index, dtype="float64")


def _meses(coluna):
    # A limpeza e os gráficos seguem a mesma validação de calendário.
    from scripts.motor import converter_datas
    return converter_datas(coluna).dt.strftime("%Y-%m").fillna("Sem data")


def _vazios(coluna):
    return coluna.astype("string").fillna("").str.strip().eq("")


def _serie(titulo, grupos, valores=None, moeda=False, mensal=False):
    """As barras mostram soma quando há valores e contagem nos demais casos."""
    if valores is None:
        totais = grupos.value_counts()
    else:
        # Uma categoria sem nenhum valor conhecido não é uma venda de valor zero.
        if moeda:
            totais = valores.groupby(grupos).agg(_somar).dropna()
        else:
            totais = valores.groupby(grupos).sum(min_count=1).dropna()
    totais = totais.sort_index() if mensal else totais.sort_values(ascending=False)
    itens = [(str(nome), float(valor)) for nome, valor in totais.items() if math.isfinite(valor)]
    return {"titulo": titulo, "itens": itens, "moeda": moeda, "temporal": mensal}


def _pessoas(tabela, buscar, avisos):
    """Conta cadastros, não documentos distintos. Repetição e validade são independentes."""
    cpf = buscar("CPF", "Documento", "CPF cliente", "CPF do cliente")
    valido = buscar("CPF valido", "Documento valido", "CPF cliente valido", "CPF do cliente valido")
    repetido = buscar("CPF repetido", "Documento repetido", "CPF cliente repetido", "CPF do cliente repetido")
    campos = [buscar("Nome", "Nome completo", "Cliente", "Nome do cliente"), cpf,
              buscar("Cidade", "Município"), buscar("Estado", "UF", "Sigla UF"),
              buscar("Email", "E-mail", "Correio eletrônico")]
    vazios = sum(int(_vazios(tabela[c]).sum()) for c in campos if c is not None)
    if any(c is not None for c in campos):
        avisos.append(f"Campos vazios entre nome, CPF, cidade, estado e e-mail disponíveis: {vazios}.")
    else:
        avisos.append("Faltam os campos de cadastro para avaliar o preenchimento.")
    sim = {"true", "verdadeiro", "sim", "1", "1.0", "valido"}
    nao = {"false", "falso", "nao", "0", "0.0", "invalido"}
    status = pd.Series("Sem validação", index=tabela.index, dtype="string")
    if valido is not None:
        marcas = tabela[valido].map(_chave)
        status.loc[marcas.isin(sim)] = "Válido"
        status.loc[marcas.isin(nao)] = "Inválido"
    if cpf is not None:
        status.loc[_vazios(tabela[cpf]) & status.ne("Inválido")] = "Sem CPF"
    if valido is None or repetido is None or status.eq("Sem validação").any():
        avisos.append("Faltam verificações de CPF. Ative o tratamento de CPF na limpeza para calculá-las.")
    repeticoes = "—"
    if repetido is not None:
        n = int(tabela[repetido].map(_chave).isin(sim).sum())
        repeticoes = formatar(n)
        if n:
            avisos.append("Cada linha com documento repetido conta uma vez. Um CPF válido também pode se repetir.")
    cartoes = [
        ("Cadastros", formatar(len(tabela))),
        ("CPF válido", formatar(status.eq("Válido").sum()) if valido is not None else "—"),
        ("CPF inválido", formatar(status.eq("Inválido").sum()) if valido is not None else "—"),
        ("CPF repetido", repeticoes),
    ]
    return cartoes, status if valido is not None else None


def analisar(dados, tipo, periodo="Todos", dimensao="", categoria="Todas", tipos=None, ate="Mesmo mês",
             *, ao_filtrar=None, frequencia="Mensal", moeda="Todas"):
    """Mantém os totais com precisão completa. Só a apresentação abrevia valores."""
    dados = pd.DataFrame() if dados is None else dados.loc[:, ~dados.columns.duplicated()]
    escolhida = moeda
    dados, opcoes, moeda = divisas.preparar(dados, tipos or {}, moeda)
    p = _analisar(dados, tipo, periodo, dimensao, categoria, tipos, ate, ao_filtrar, frequencia)
    p.update(frequencia=frequencia, moedas=opcoes, moeda=moeda)
    if escolhida not in ("Todas","",None,moeda):
        p["avisos"].insert(0, "A moeda solicitada não está disponível. Confira os filtros antes de usar os totais.")
    if len(opcoes)>1 and moeda == "Todas":
        p["avisos"].insert(0, "Há moedas diferentes. Selecione uma moeda para conferir os valores sem misturar unidades.")
    if moeda in ("$", "¥") or moeda == "Todas" and set(opcoes) & {"$","¥"}:
        p["avisos"].append("O símbolo sozinho pode representar moedas diferentes. Confira a sigla na coluna Moeda.")
    if frequencia != "Mensal" and not p.get("sgs"):
        rotulo = "trimestre" if frequencia == "Trimestral" else "semestre"
        for serie in p["series"]:
            if serie.get("temporal"):
                serie["titulo"] = serie["titulo"].replace("por mês", "por " + rotulo)
    return p


def _analisar(dados, tipo, periodo, dimensao, categoria, tipos, ate, ao_filtrar, frequencia):
    """Filtra uma visão da planilha e devolve apenas indicadores e grupos permitidos."""
    modelos = ("Vendas", "Pessoas", "Financeiro", *setores.ARQUIVOS)
    tipo = next((nome for nome in modelos if _chave(nome) == _chave(tipo)), "Genérico")
    vendas, pessoas = tipo == "Vendas", tipo == "Pessoas"
    avisos, series = [], []
    # A janela precisa ligar o aviso à linha original. Os identificadores
    # ficam fora do dicionário do relatório e das cópias HTML/PDF.
    indices = dados.index if dados is not None else pd.RangeIndex(0)
    def informar(posicoes):
        if ao_filtrar is not None:
            ao_filtrar(indices.take(posicoes))
    dados = pd.DataFrame() if dados is None else dados.reset_index(drop=True)
    dados = dados.loc[:, ~dados.columns.duplicated()]
    if series_sgs.COLUNA in dados.columns:
        return series_sgs.painel_series(dados, periodo, categoria, _numeros, informar, frequencia)
    nomes = {_chave(c): c for c in dados.columns}
    # Os equivalentes completam os nomes, sem trocar a coluna escolhida pela pessoa.
    for c in dados.columns:
        nomes.setdefault(cenario.significado(c), c)
    tipos = tipos or {}

    def buscar(*opcoes):
        return next((nomes[_chave(n)] for n in opcoes if _chave(n) in nomes), None)

    # Somente cabeçalhos reconhecidos entram nos filtros, nunca nomes de clientes
    # ou campos de observação. A escolha manual de tipo não amplia essa lista.
    permitidos = {
        "Produto": ("Produto", "Item"), "Vendedor": ("Vendedor",),
        "Cidade": ("Cidade", "Município"), "Estado": ("Estado",),
        "UF": ("UF", "Sigla UF"), "Categoria": ("Categoria", "Grupo", "Classe",
                                                 "Tipo", "Departamento", "Segmento"),
    }
    permitidos.update({
        "Fornecedor": compras.FORNECEDOR, "Departamento": cenario.SETOR, "Cargo": ("Cargo", "Função"),
        "Situação": ("Situação", "Status", "Vínculo", "Situação funcional"),
        "Regime": cenario.REGIME, "Natureza": cenario.NATUREZA,
        "Modalidade": ("Modalidade", "Tipo de contrato"), "Canal": ("Canal", "Canal de vendas"),
        "Região": ("Região", "Regional"), "Pagamento": ("Forma de pagamento", "Pagamento"),
    })
    ordem = (["Departamento", "Cidade", "Estado", "UF", "Situação", "Cargo"] if pessoas else
             ["Fornecedor", "Produto", "Categoria", "Modalidade", "Regime", "Natureza", "Pagamento", "Cidade", "UF"] if tipo == "Financeiro" else
             ["Produto", "Vendedor", "Categoria", "Cidade", "UF", "Estado", "Região", "Canal", "Pagamento"] if vendas else
             ["Categoria", "Produto", "Cidade", "Estado", "UF", "Vendedor"])
    if tipo in setores.ARQUIVOS:
        permitidos.update(setores.GRUPOS)
        permitidos["Vendedor"] = ("Vendedor", "Consultor", "Representante")
        if tipo == "Recursos Humanos":
            permitidos["Departamento"] = ("Departamento", "Área", "Setor", "Equipe")
        ordem = setores.DIMENSOES[tipo]
    grupos = {}
    for nome in ordem:
        coluna = buscar(*permitidos[nome])
        if coluna is not None and coluna not in grupos.values() and _chave(tipos.get(coluna)) not in {"cpf", "nome", "email", "e mail"}:
            grupos[nome] = coluna
    dimensao = next((g for g in grupos if _chave(g) == _chave(dimensao)), next(iter(grupos), ""))
    categorias = []
    filtro = pd.Series(True, index=dados.index)
    rotulos = None
    if dimensao:
        rotulos = dados[grupos[dimensao]].map(_rotulo)
        categorias = sorted(rotulos.unique().tolist(), key=_chave)
        if "Rótulo oculto" in categorias:
            avisos.append("Rótulos com possível dado pessoal ou texto extenso foram agrupados em Rótulo oculto.")
    elif tipo in setores.ARQUIVOS:
        avisos.append("Para agrupar, inclua uma destas colunas na seleção. " + ", ".join(ordem) + ".")
    else:
        avisos.append("Sem coluna para agrupar. Use Departamento, Cidade ou Estado." if pessoas else
                      "Sem grupo. Inclua Categoria, Regime ou Modalidade." if tipo == "Financeiro" else
                      "Sem coluna para agrupar. Use Produto, Vendedor, Categoria, Cidade ou UF.")
    if categoria in categorias:
        filtro &= rotulos.eq(categoria)
    else:
        categoria = "Todas"

    prioridade = ("Data da venda", "Data do pedido") if vendas else (*cenario.ADMISSAO, "Data de cadastro", "Data cadastro") if pessoas else ("Data", "Data da compra", "Data da cotação", "Data da operação", "Vencimento", "Data de vencimento")
    data = buscar(*prioridade, "Data", "Data do lançamento", "Data lançamento", "Data da venda",
                  "Data do pedido", "Data de cadastro", "Date")
    if tipo in setores.DATAS:
        data = buscar(*setores.DATAS[tipo])
    elif data is None:
        data = next((c for c in dados.columns if tipos.get(c) in {"Data","Data EUA","Data BR","Data Europa","Data Excel"}), None)
    meses = None
    if data is not None:
        if data+"_valida" in dados:
            # Nunca reinterpretar uma data que o motor deixou para revisão.
            meses = _meses(dados[data].where(dados[data+"_valida"].eq(True)))
        else:
            from scripts.motor import datas_da_fonte
            calculadas, ambiguas = datas_da_fonte(dados[data], tipos.get(data, "Data"), data)
            meses = calculadas.dt.strftime("%Y-%m").fillna("Sem data")
            if ambiguas.any():
                avisos.append("Confira as datas ambíguas em Colunas. Selecione Data BR, Data Europa ou Data EUA.")
    calendario = meses
    meses = ciclos.agrupar(calendario, frequencia)
    periodos = sorted(meses.unique().tolist()) if meses is not None else []
    if data is None:
        if tipo in setores.DATAS:
            avisos.append(f"Inclua {setores.DATAS[tipo][0]} para filtrar por mês.")
        else:
            avisos.append("Falta a coluna de data. Não foi possível separar os registros por mês.")
    if periodo in periodos:
        if tipo == "Financeiro" and periodo != "Sem data" and ate in periodos and ate != "Sem data" and ate >= periodo:
            filtro &= meses.between(periodo, ate)
        else:
            if tipo == "Financeiro" and ate != "Mesmo mês":
                avisos.append("Intervalo inválido. Selecione um período final igual ou posterior ao inicial.")
            ate = "Mesmo mês"
            filtro &= meses.eq(periodo)
    else:
        periodo, ate = "Todos", "Mesmo mês"

    ciclos.conferir(calendario, meses, filtro, frequencia, avisos)
    tabela = dados.loc[filtro]
    if tipo == "Estoque" and data is not None and len(tabela):
        # Posições diárias não são movimentações. Evite somar saldos de dias diferentes.
        from scripts.motor import converter_datas
        dias = converter_datas(tabela[data])
        if dias.notna().any():
            ultimo = dias.max()
            tabela = tabela.loc[dias.eq(ultimo)]
            avisos.append("Posição de " + ultimo.strftime("%d/%m/%Y") + ", última data válida da seleção. Datas anteriores ficam fora dos totais.")
        else:
            avisos.append("Sem data válida de inventário. Confira se as linhas representam a mesma posição.")
    informar(tabela.index)
    linhas = len(tabela)
    if not linhas:
        avisos.append("Nenhum registro nesta seleção. Confira os filtros ou a planilha.")
    if meses is not None:
        meses = meses.loc[tabela.index]
    valores, status = None, None
    unidade = True if vendas else False
    resultado = {
        "tipo": tipo, "periodos": periodos, "dimensoes": list(grupos), "dimensao": dimensao,
        "categorias": categorias, "periodo": periodo, "categoria": categoria,
        "avisos": avisos, "linhas": linhas, "ate": ate,
    }
    campo_lucro = buscar(*cenario.LUCRO)
    if campo_lucro and len([c for c in dados if cenario.significado(c)==cenario.significado(campo_lucro)])>1:
        avisos.append("Há várias colunas de lucro equivalentes. Escolha uma moeda ou renomeie a coluna que deseja usar.")
        if tipo == "Financeiro" and not buscar(*cenario.ENTRADAS,*cenario.SAIDAS,*cenario.CAPITAL,*cenario.TAXA):
            return dict(resultado, cartoes=[("Registros",formatar(linhas)), ("Lucro","—")], series=[])
        campo_lucro = None
    def incluir_lucro(painel, substituir=False):
        if campo_lucro is None:
            return painel
        cods = set()
        if campo_lucro+"_moeda" in tabela:
            cods = set(tabela[campo_lucro+"_moeda"].dropna())
        if len(cods)>1 or cods-divisas.ACEITAS:
            painel["avisos"].append("Lucro em moedas diferentes ou não identificadas. Confira o filtro Moeda.")
            if substituir:
                painel["cartoes"] = [("Registros",formatar(linhas)), ("Lucro","—")]
            return painel
        lucro = _numeros(tabela[campo_lucro])
        sigla = next(iter(cods), "u.m." if cenario.significado(campo_lucro)!=_chave(campo_lucro) else "BRL")
        unidade_lucro = True if sigla=="BRL" else sigla
        nome = {"lucro liquido":"Lucro líquido","lucro bruto":"Lucro bruto",
                "resultado liquido":"Resultado líquido"}.get(cenario.significado(campo_lucro),"Lucro")
        if not substituir and any(k==nome for k,v in painel["cartoes"]):
            return painel
        cartao = (nome,formatar(_somar(lucro),unidade_lucro))
        if substituir:
            painel["cartoes"] = [cartao, ("Registros", formatar(linhas)),
                                 ("Com prejuízo", formatar(lucro.lt(0).sum())),
                                 ("Sem valor", formatar(lucro.isna().sum()))]
        else:
            painel["cartoes"].append(cartao)
        if meses is not None:
            serie = _serie(nome+" por mês", meses, lucro, unidade_lucro, mensal=True)
            if serie["itens"]:
                painel["series"].append(dict(serie, grafico="colunas"))
        if dimensao:
            serie = _serie(nome+" por "+dimensao.lower(), rotulos.loc[tabela.index], lucro, unidade_lucro)
            if serie["itens"]:
                painel["series"].append(dict(serie, grafico="barras"))
        painel["avisos"].append("O lucro usa os valores informados na coluna de lucro, sem conversão de câmbio.")
        return painel

    if tipo == "Financeiro" and campo_lucro and not buscar(*cenario.ENTRADAS,*cenario.SAIDAS,
            *cenario.NATUREZA,*cenario.CAPITAL,*cenario.TAXA,"juros") and not compras.identificar(buscar):
        return incluir_lucro(dict(resultado, cartoes=[], series=[]), True)
    if tipo in setores.ARQUIVOS or tipo == "Financeiro":
        # Não apresente uma soma em reais quando o arquivo informa outra unidade.
        from scripts.motor import unidades, sugerir_tipo
        moedas = set()
        for nome in tabela:
            if nome.endswith("_moeda") or nome == buscar("Moeda"):
                for v in tabela[nome].dropna().unique():
                    cod = str(v).strip().upper()
                    if cod:
                        moedas.add({"R$":"BRL","£":"GBP","€":"EUR","US$":"USD"}.get(cod,cod))
            elif tipos.get(nome) == "Valor" or (not tipos and sugerir_tipo(nome) == "Valor"):
                if not pd.api.types.is_numeric_dtype(tabela[nome]):
                    moedas.update(unidades(tabela[nome])[1])
        if len(moedas) > 1 or moedas - divisas.ACEITAS:
            avisos.append("Moedas diferentes ou indefinidas. Separe a planilha por moeda antes de calcular.")
            return dict(resultado, cartoes=[("Registros", str(linhas)), ("Moeda", "Revisar"),
                                            ("Total", "—"), ("Média", "—")], series=[])
        moeda_setor = next(iter(moedas), "BRL")
        if moeda_setor != "BRL":
            avisos.append(f"Valores em {moeda_setor}, sem conversão de câmbio.")

        def concluir(res):
            if moeda_setor != "BRL":
                def ajustar(v):
                    return moeda_setor + v[2:] if isinstance(v, str) and v.startswith("R$ ") else v
                res["cartoes"] = [(k, ajustar(v)) for k, v in res["cartoes"]]
                for grafico in res["series"]:
                    if grafico.get("moeda"):
                        grafico["moeda"] = moeda_setor
                if "detalhe" in res:
                    res["detalhe"]["linhas"] = [(linha[0], *map(ajustar, linha[1:])) for linha in res["detalhe"]["linhas"]]
            return dict(resultado, **res)
    if tipo in setores.ARQUIVOS:
        cartoes, series = setores.calcular(tipo, tabela, buscar, grupos, dimensao, meses, avisos)
        return concluir(dict(cartoes=cartoes, series=series))
    if tipo == "Financeiro":
        modo = compras.identificar(buscar)
        if modo:
            return concluir(compras.comparar(tabela, buscar, _numeros, formatar, _rotulo, data, avisos, modo))
        cartoes, series = financeiro.calcular(tabela, buscar, _numeros, formatar, _serie, meses,
                                             rotulos.loc[filtro] if dimensao else None, dimensao, avisos)
        return incluir_lucro(concluir(dict(cartoes=cartoes, series=series)))
    if pessoas:
        if buscar("CPF", "Documento", "CPF cliente", "CPF do cliente") is not None:
            cartoes, status = _pessoas(tabela, buscar, avisos)
        else:
            def contar(grupo):
                if grupo not in grupos:
                    return "—"
                serie = tabela[grupos[grupo]]
                return formatar(serie[~_vazios(serie)].map(_chave).nunique())
            ativos = "—"
            if "Situação" in grupos:
                situacoes = tabela[grupos["Situação"]].map(_chave)
                if situacoes.isin(["ativo", "ativa", "inativo", "inativa", "desligado", "desligada"]).any():
                    ativos = formatar(situacoes.isin(["ativo", "ativa"]).sum())
            cartoes = [("Cadastros", formatar(linhas)), ("Ativos", ativos),
                       ("Departamentos", contar("Departamento")), ("Cargos", contar("Cargo"))]
            avisos.append("Cada linha conta como um cadastro. Para contar ativos, use Ativo ou Ativa na coluna Situação. Sem CPF, não há validação de documentos.")
    else:
        if vendas:
            campo = buscar(*cenario.TOTAL)
        else:
            campo = buscar("Valor", "Total", "Valor total", "Receita", "Montante", "Preço",
                           "Faturamento", "Valor unitário")
        if campo is None and not vendas:
            candidatas = [c for c in dados.columns if tipos.get(c) == "Valor"
                          and (not vendas or "unit" not in _chave(c))]
            if len(candidatas) == 1:
                campo = candidatas[0]
        quantidade = buscar(*cenario.QUANTIDADE)
        preco = buscar("Valor unitário", "Preço unitário", "Preço")
        if campo is not None:
            valores = _numeros(tabela[campo])
        elif vendas and quantidade and preco:
            valores = _total_por_item(_numeros(tabela[quantidade]), _numeros(tabela[preco]))
            avisos.append("Sem a coluna Total, o faturamento usa quantidade × preço unitário em cada linha.")
        else:
            avisos.append("Falta a coluna Total. Os gráficos disponíveis mostram contagens." if vendas else
                          "Falta a coluna Valor. Os gráficos disponíveis mostram contagens.")
        origem_valor = campo if campo is not None else preco
        if origem_valor is not None and valores is not None:
            from scripts.motor import unidades as ler_unidades
            codigos = set()
            for nome in (origem_valor+"_moeda",) if origem_valor+"_moeda" in tabela else (buscar("Moeda"),):
                if nome in tabela:
                    for v in tabela[nome].dropna().unique():
                        cod = str(v).strip().upper()
                        if cod:
                            codigos.add({"R$":"BRL","£":"GBP","€":"EUR","US$":"USD"}.get(cod,cod))
            if origem_valor+"_moeda" not in dados and not pd.api.types.is_numeric_dtype(dados[origem_valor]):
                codigos.update(ler_unidades(tabela[origem_valor])[1])
            if len(codigos) > 1 or codigos - divisas.ACEITAS:
                valores = None
                avisos.append("Moedas diferentes ou não identificadas. Separe os valores por moeda antes de somar.")
            elif codigos:
                sigla = next(iter(codigos))
                unidade = True if sigla=="BRL" else sigla
                if sigla!="BRL":
                    avisos.append(f"Valores em {sigla}, sem conversão de câmbio.")
            elif cenario.significado(origem_valor)!=_chave(origem_valor):
                unidade = "u.m."
                avisos.append("A fonte não indica a moeda. Os valores estão em unidades monetárias (u.m.).")
        total = _somar(valores)
        faltantes = int(valores.isna().sum()) if valores is not None else None
        if vendas:
            identificador = buscar(*cenario.PEDIDO, "ID")
            pedidos = linhas
            if identificador is None:
                avisos.append("Sem ID venda, cada linha conta como uma venda.")
            else:
                codigos = tabela[identificador].astype("string").str.strip()
                pedidos = int(codigos[~_vazios(codigos)].nunique())
                if pedidos != linhas:
                    avisos.append("A quantidade conta somente IDs de venda distintos e preenchidos.")
                sem_id = int(_vazios(codigos).sum())
                if sem_id:
                    avisos.append(f"Linhas sem ID de venda: {sem_id}. Seus valores entram no faturamento, "
                                  "mas não aumentam a contagem de vendas. Confira o ticket médio.")
            ticket = total / pedidos if pedidos and total is not None else None
            cartoes = [("Faturamento", formatar(total, unidade)), ("Vendas", formatar(pedidos)),
                       ("Ticket médio", formatar(ticket, unidade)), ("Sem valor", formatar(faltantes))]
            if faltantes and faltantes == linhas:
                avisos.append("Sem valor numérico nesta seleção. Não foi possível calcular o ticket médio.")
            elif faltantes:
                detalhe = "1 venda sem valor" if faltantes == 1 else f"{faltantes} vendas sem valor"
                if pedidos == linhas:
                    avisos.append(f"O ticket médio divide o faturamento por {pedidos} vendas, incluindo {detalhe}.")
                else:
                    avisos.append(f"Linhas sem valor: {faltantes}. O ticket usa os IDs distintos.")
        else:
            # Uma linha incompleta entra na contagem só uma vez.
            categoria_base = grupos.get("Categoria", grupos.get("Produto"))
            completas = "—"
            revisar = "—"
            if categoria_base is None:
                avisos.append("Falta Categoria ou Produto para avaliar o preenchimento.")
            if categoria_base is not None and meses is not None and valores is not None:
                ok = ~_vazios(tabela[categoria_base]) & meses.ne("Sem data") & valores.notna()
                quantidade = int(ok.sum())
                revisar = formatar(linhas - quantidade)
                if linhas:
                    completas = f"{100 * quantidade / linhas:.1f}%".replace(".", ",")
                    avisos.append(f"{quantidade} de {linhas} linhas têm categoria, data válida e valor numérico.")
            cartoes = [("Total de linhas", formatar(linhas)), ("Soma dos valores", formatar(total, unidade)),
                       ("Linhas completas", completas), ("A revisar", revisar)]
    if meses is not None and meses.eq("Sem data").any():
        sem_data = meses.eq("Sem data")
        sem_mes = int(sem_data.sum())
        detalhe = f"Sem data válida: {sem_mes} " + ("registro" if sem_mes == 1 else "registros")
        if valores is not None:
            soma = _somar(valores[sem_data])
            if pd.notna(soma):
                detalhe += f", com soma de {formatar(soma, unidade)}"
        avisos.append(detalhe + ". O gráfico por período separa esse grupo das datas válidas." if not pessoas
                      else detalhe + ". Selecione Sem data para conferir esses cadastros.")

    titulo = "Faturamento" if vendas and valores is not None else "Valor" if valores is not None else "Registros"
    moeda = unidade if valores is not None else False
    # A primeira dimensão segue o filtro. As demais mostram o mesmo recorte.
    def distribuicao(nome, estilo="barras"):
        grupo = tabela[grupos[nome]].map(_rotulo)
        dados_serie = _serie(f"{titulo} por {nome.lower()}", grupo, valores, moeda)
        series.append(dict(dados_serie, grafico=estilo))

    if dimensao:
        distribuicao(dimensao)
    if status is not None:
        series.append(dict(_serie("Situação do CPF", status), grafico="rosca"))
    if meses is not None:
        legenda = "Admissões" if pessoas and data == buscar(*cenario.ADMISSAO) else titulo
        series.append(dict(_serie(f"{legenda} por mês", meses, valores, moeda, mensal=True),
                           grafico="linha" if vendas else "colunas"))
    if vendas or pessoas:
        if vendas:
            for grupo in ("Produto", "Vendedor"):
                if grupo not in grupos:
                    avisos.append(f"Falta {grupo} para mostrar o detalhamento por {grupo.lower()}.")
        ordem_extra = (["Situação", "Departamento", "Cargo", "Estado", "UF", "Cidade"] if pessoas else
                       ["Vendedor", "Produto", "Categoria", "Canal", "Região", "UF", "Estado", "Cidade", "Pagamento"])
        for grupo in ordem_extra:
            if grupo in grupos and grupo != dimensao:
                distribuicao(grupo, "rosca" if grupo in ("Situação", "UF", "Estado", "Canal", "Categoria") else "barras")
        if pessoas and status is not None:
            repetido = buscar("CPF repetido", "Documento repetido", "CPF cliente repetido")
            if repetido:
                marca = tabela[repetido].map(_chave).isin(["true", "sim", "1", "verdadeiro", "1.0"])
                series.append(_serie("Repetição de CPF", marca.map({True:"Repetido", False:"Sem marca de repetição"})))
            campos = [buscar("Nome", "Nome completo"), buscar("CPF", "Documento"), buscar("Cidade"),
                      buscar("Estado", "UF"), buscar("Email", "E-mail")]
            vazios = [(str(c), float(_vazios(tabela[c]).sum())) for c in campos if c is not None]
            if linhas and vazios:
                series.append({"titulo":"Campos vazios", "itens": sorted(vazios, key=lambda x:-x[1]), "moeda":False})
        if vendas and quantidade and "Produto" in grupos:
            unidades = _numeros(tabela[quantidade])
            series.append(_serie("Unidades por produto", tabela[grupos["Produto"]].map(_rotulo), unidades))
    painel = dict(resultado, cartoes=cartoes, series=[s for s in series if s["itens"]])
    return incluir_lucro(painel) if vendas else painel
