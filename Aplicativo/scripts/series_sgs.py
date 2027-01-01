"""Importação e leitura de séries temporais em CSV do Banco Central."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import re

import pandas as pd
from scripts import periodos as ciclos

COLUNA = "Série SGS"
TODAS = "Todas as séries SGS"


def codigo_sgs(caminho):
    """Extrai somente o código público, até em cópias com sufixo (1)."""
    nome = Path(caminho).name
    codigo = re.fullmatch(r"bcdata\.sgs\.(\d{1,9})(?:\s*\(\d+\))?\.csv", nome, re.I)
    return f"SGS {codigo[1]}" if codigo else None


def ler_series(caminhos, detectar_csv):
    """Só devolve o conjunto se todos os CSVs puderem ser lidos."""
    tabelas, origens = [], {}
    for caminho in caminhos:
        codigo = codigo_sgs(caminho)
        separador, codificacao = detectar_csv(caminho)
        dados = pd.read_csv(caminho, sep=separador, encoding=codificacao,
                            dtype=str, na_filter=False, engine="python")
        dados.columns = [str(c).strip().casefold() for c in dados.columns]
        if not codigo or set(dados.columns) != {"data", "valor"} or len(dados.columns) != 2:
            raise ValueError(f"Confira o arquivo {Path(caminho).name}. "
                             "Cada CSV do SGS precisa das colunas data e valor.")
        if dados.empty:
            raise ValueError(f"O arquivo {Path(caminho).name} só tem cabeçalho.")
        # O código faz parte da linha ANTES de remover duplicatas. Assim, a mesma
        # data e o mesmo valor em dois indicadores não viram uma única observação.
        dados.insert(0, COLUNA, codigo)
        tabelas.append(dados[[COLUNA, "data", "valor"]])
        for numero in range(2, len(dados) + 2):
            origens[len(origens)] = {"arquivo": Path(caminho).name, "linha": numero}
    return pd.concat(tabelas, ignore_index=True), origens


def formatar_medida(valor):
    """Mantém os decimais disponíveis sem pressupor reais ou porcentagem."""
    if valor is None or pd.isna(valor):
        return "—"
    numero = Decimal(str(valor))
    if not numero.is_finite():
        return "—"
    casas = max(2, -numero.normalize().as_tuple().exponent)
    return f"{numero:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def painel_series(dados, periodo, categoria, numeros, ao_filtrar=None, frequencia="Mensal"):
    """Filtra por série e mês. As observações ficam separadas, mesmo na mesma data."""
    nomes = {str(c).strip().casefold(): c for c in dados.columns}
    data, valor = nomes.get("data"), nomes.get("valor")
    avisos = []
    codigos = dados[COLUNA].astype("string").str.strip()
    # Evita que textos livres de uma coluna renomeada apareçam no HTML.
    codigos = codigos.where(codigos.str.fullmatch(r"SGS \d{1,9}", na=False), "Sem código")
    categorias = sorted(codigos.unique().tolist())
    datas = pd.Series(pd.NaT, index=dados.index, dtype="datetime64[ns]")
    if data is not None:
        texto = dados[data].astype("string").str.strip()
        iso = texto.str.match(r"^\d{4}-\d\d-\d\d", na=False)
        datas = pd.to_datetime(texto.mask(iso), format="%d/%m/%Y", errors="coerce")
        datas.loc[iso] = pd.to_datetime(texto[iso].str[:10], format="%Y-%m-%d", errors="coerce")
    else:
        avisos.append("Marque a coluna data para ver a evolução de cada série.")
    medidas = pd.Series(float("nan"), index=dados.index)
    if valor is not None:
        medidas = numeros(dados[valor])
    else:
        avisos.append("Marque a coluna valor para ver as medidas.")
    meses = datas.dt.strftime("%Y-%m").fillna("Sem data")
    calendario = meses
    meses = ciclos.agrupar(calendario, frequencia)
    periodos = sorted(meses.unique().tolist())
    filtro = pd.Series(True, index=dados.index)
    if periodo in periodos:
        filtro &= meses.eq(periodo)
    else:
        periodo = "Todos"
    if categoria in categorias:
        filtro &= codigos.eq(categoria)
    else:
        categoria = "Todas"

    ciclos.conferir(calendario, meses, filtro, frequencia, avisos)
    if frequencia != "Mensal":
        avisos.append("As observações originais foram mantidas. Taxas e saldos não foram somados.")
    if ao_filtrar is not None:
        ao_filtrar(dados.index[filtro])
    linhas = int(filtro.sum())
    completas = int((filtro & datas.notna() & medidas.notna() & codigos.ne("Sem código")).sum())
    series = []
    for codigo in categorias:
        selecao = filtro & codigos.eq(codigo)
        ordem = datas[selecao].sort_values(kind="stable", na_position="last")
        if ordem.empty:
            continue
        itens = [(dia, None if pd.isna(v) else float(v))
                 for dia, v in zip(ordem.dt.strftime("%d/%m/%Y").fillna("Sem data"),
                                   medidas.loc[ordem.index])]
        series.append({"titulo": codigo, "itens": itens, "moeda": False})
        validas = ordem.dropna()
        if validas.duplicated().any():
            avisos.append(f"{codigo} tem mais de um registro na mesma data. Confira os valores na tabela.")
    if not linhas:
        avisos.append("Nenhum registro nesta seleção. Experimente limpar os filtros.")
    else:
        avisos.append("Cada série tem sua própria escala. Os valores de indicadores diferentes ficam separados.")
    if linhas > completas:
        avisos.append("Há observações sem data, código ou valor válido. Elas continuam nas tabelas.")
    cartoes = [("Séries", str(len(series))), ("Observações", str(linhas)),
               ("Completas", str(completas)), ("A revisar", str(linhas - completas))]
    return {"tipo": "Genérico", "sgs": True, "periodos": periodos,
            "dimensoes": [COLUNA], "dimensao": COLUNA, "categorias": categorias,
            "periodo": periodo, "categoria": categoria, "cartoes": cartoes,
            "series": series, "avisos": avisos, "linhas": linhas}
