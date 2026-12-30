"""Cálculos locais dos painéis. A janela e o HTML recebem o mesmo resumo."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
import re
import unicodedata

import pandas as pd
if __package__:
    from . import series_sgs
else:
    import series_sgs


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
        return ("R$ " if moeda else "") + texto
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        return "—"


def _chave(texto):
    # Assim, CPF_valido, CPF válido e CPF VALIDO identificam o mesmo campo.
    texto = unicodedata.normalize("NFKD", str(texto).casefold())
    return re.sub(r"[\s_-]+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def _rotulo(valor):
    """Reduz exposição acidental em rótulos. Não é um mecanismo de anonimização."""
    if pd.isna(valor) or not str(valor).strip():
        return "Sem categoria"
    texto = unicodedata.normalize("NFKC", str(valor)).strip()
    if (len(texto) > 64 or len(texto.split()) > 9 or len(re.findall(r"\d", texto)) >= 7
            or re.search(r"@|\*{2}|[\r\n]|https?://|\b(cpf|e-?mail|telefone)\b", texto, re.I)
            or any(unicodedata.category(c).startswith("C") for c in texto)):
        return "Rótulo oculto"
    texto = " ".join(texto.split())
    # "Todas" tem uma função especial no seletor.
    return texto + " (categoria)" if texto in {"Todas", "Sem categoria", "Rótulo oculto"} else texto


def _numeros(coluna):
    if pd.api.types.is_numeric_dtype(coluna):
        numeros = coluna.astype("float64")
    else:
        textos = coluna.astype("string").str.replace(r"R\$|\s", "", regex=True)
        textos = textos.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
        brasileiro = textos.str.contains(",", na=False)
        textos = textos.mask(brasileiro, textos.str.replace(".", "", regex=False)
                            .str.replace(",", ".", regex=False))
        numeros = pd.to_numeric(textos, errors="coerce").astype("float64")
    return numeros.where(numeros.map(math.isfinite))


def _meses(coluna):
    # A data ISO é lida separadamente para não inverter dia e mês.
    texto = coluna.astype("string").str.strip()
    iso = texto.str.match(r"^\d{4}-\d\d-\d\d(?:$|[ T])", na=False)
    local = texto.mask(iso).str.replace(r"^(\d{1,2}[/.-]\d{1,2}[/.-]\d{4})[ T].*$", r"\1", regex=True)
    br = pd.to_datetime(local, dayfirst=True, format="mixed", errors="coerce", utc=True)
    meses = br.dt.strftime("%Y-%m")
    if iso.any():
        datas = pd.to_datetime(texto.loc[iso].str[:10], format="%Y-%m-%d", errors="coerce")
        meses.loc[iso] = datas.dt.strftime("%Y-%m")
    return meses.fillna("Sem data")


def _vazios(coluna):
    return coluna.astype("string").fillna("").str.strip().eq("")


def _serie(titulo, grupos, valores=None, moeda=False, mensal=False):
    """As barras mostram soma quando há valores e contagem nos demais casos."""
    if valores is None:
        totais = grupos.value_counts()
    else:
        # Uma categoria sem nenhum valor conhecido não é uma venda de valor zero.
        totais = valores.groupby(grupos).sum(min_count=1).dropna()
    totais = totais.sort_index() if mensal else totais.sort_values(ascending=False)
    itens = [(str(nome), float(valor)) for nome, valor in totais.items() if math.isfinite(valor)]
    return {"titulo": titulo, "itens": itens, "moeda": moeda}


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
        status.loc[_vazios(tabela[cpf])] = "Sem CPF"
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


def analisar(dados, tipo, periodo="Todos", dimensao="", categoria="Todas", tipos=None):
    """Filtra uma visão da planilha e devolve apenas indicadores e grupos permitidos."""
    tipo = {"vendas": "Vendas", "pessoas": "Pessoas"}.get(_chave(tipo), "Genérico")
    vendas, pessoas = tipo == "Vendas", tipo == "Pessoas"
    avisos, series = [], []
    dados = pd.DataFrame() if dados is None else dados.reset_index(drop=True)
    dados = dados.loc[:, ~dados.columns.duplicated()]
    if tipo == "Genérico" and series_sgs.COLUNA in dados.columns:
        return series_sgs.painel_series(dados, periodo, categoria, _numeros)
    nomes = {_chave(c): c for c in dados.columns}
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
    ordem = (["Cidade", "Estado", "UF"] if pessoas else
             ["Produto", "Vendedor", "Categoria", "Cidade", "UF", "Estado"] if vendas else
             ["Categoria", "Produto", "Cidade", "Estado", "UF", "Vendedor"])
    grupos = {}
    for nome in ordem:
        coluna = buscar(*permitidos[nome])
        if coluna is not None and _chave(tipos.get(coluna)) not in {"cpf", "nome", "email", "e mail"}:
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
    else:
        avisos.append("Sem coluna para agrupar. Use Cidade ou Estado." if pessoas else
                      "Sem coluna para agrupar. Use Produto, Vendedor, Categoria, Cidade ou UF.")
    if categoria in categorias:
        filtro &= rotulos.eq(categoria)
    else:
        categoria = "Todas"

    prioridade = ("Data da venda", "Data do pedido") if vendas else ("Data de cadastro", "Data cadastro") if pessoas else ()
    data = buscar(*prioridade, "Data", "Data do lançamento", "Data lançamento", "Data da venda",
                  "Data do pedido", "Data de cadastro", "Date")
    if data is None:
        data = next((c for c in dados.columns if tipos.get(c) == "Data"), None)
    meses = _meses(dados[data]) if data is not None else None
    periodos = sorted(meses.unique().tolist()) if meses is not None else []
    if data is None:
        avisos.append("Falta a coluna de data. Não foi possível separar os registros por mês.")
    if periodo in periodos:
        filtro &= meses.eq(periodo)
    else:
        periodo = "Todos"

    tabela = dados.loc[filtro]
    linhas = len(tabela)
    if not linhas:
        avisos.append("Nenhum registro nesta seleção. Confira os filtros ou a planilha.")
    if meses is not None:
        meses = meses.loc[filtro]
    valores, status = None, None
    if pessoas:
        cartoes, status = _pessoas(tabela, buscar, avisos)
    else:
        if vendas:
            campo = buscar("Total", "Valor total", "Total da venda", "Faturamento", "Valor")
        else:
            campo = buscar("Valor", "Total", "Valor total", "Receita", "Montante", "Preço",
                           "Faturamento", "Valor unitário")
        if campo is None:
            candidatas = [c for c in dados.columns if tipos.get(c) == "Valor"
                          and (not vendas or "unit" not in _chave(c))]
            if len(candidatas) == 1:
                campo = candidatas[0]
        if campo is not None:
            valores = _numeros(tabela[campo])
        else:
            avisos.append("Falta a coluna Total. Os gráficos disponíveis mostram contagens." if vendas else
                          "Falta a coluna Valor. Os gráficos disponíveis mostram contagens.")
        total = valores.sum(min_count=1) if valores is not None else None
        faltantes = int(valores.isna().sum()) if valores is not None else None
        if vendas:
            identificador = buscar("ID venda", "ID da venda", "ID pedido", "ID")
            pedidos = linhas
            if identificador is None:
                avisos.append("Sem ID venda, cada linha conta como uma venda.")
            else:
                codigos = tabela[identificador].astype("string").str.strip()
                pedidos = int(codigos[~_vazios(codigos)].nunique())
                if pedidos != linhas:
                    avisos.append("A quantidade conta somente IDs de venda distintos e preenchidos.")
            ticket = total / pedidos if pedidos and total is not None else None
            cartoes = [("Faturamento", formatar(total, True)), ("Vendas", formatar(pedidos)),
                       ("Ticket médio", formatar(ticket, True)), ("Sem valor", formatar(faltantes))]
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
            cartoes = [("Total de linhas", formatar(linhas)), ("Soma dos valores", formatar(total)),
                       ("Linhas completas", completas), ("A revisar", revisar)]
    if meses is not None and meses.eq("Sem data").any():
        sem_data = meses.eq("Sem data")
        sem_mes = int(sem_data.sum())
        detalhe = f"Sem data válida: {sem_mes} " + ("registro" if sem_mes == 1 else "registros")
        if valores is not None:
            soma = valores[sem_data].sum(min_count=1)
            if pd.notna(soma):
                detalhe += f", com soma de {formatar(soma, vendas)}"
        avisos.append(detalhe + ". O gráfico mensal separa esse grupo dos meses." if not pessoas
                      else detalhe + ". Selecione Sem data para conferir esses cadastros.")

    titulo = "Faturamento" if vendas and valores is not None else "Valor" if valores is not None else "Registros"
    moeda = vendas and valores is not None
    if rotulos is not None:
        series.append(_serie(f"{titulo} por {dimensao.lower()}", rotulos.loc[filtro], valores, moeda))
    if status is not None:
        series.append(_serie("Situação do CPF", status))
    elif meses is not None:
        series.append(_serie(f"{titulo} por mês", meses, valores, moeda, mensal=True))
    return {
        "tipo": tipo, "periodos": periodos, "dimensoes": list(grupos), "dimensao": dimensao,
        "categorias": categorias, "periodo": periodo, "categoria": categoria, "cartoes": cartoes,
        "series": [s for s in series if s["itens"]], "avisos": avisos, "linhas": linhas,
    }
