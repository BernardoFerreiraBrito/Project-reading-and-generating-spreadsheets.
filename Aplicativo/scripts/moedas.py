"""Unidades monetárias. Nunca converta câmbio ou deduza a moeda pelo país."""
import re
import pandas as pd

ISO = set("BRL USD EUR GBP CAD AUD NZD CHF JPY CNY INR MXN ARS CLP COP PEN SEK NOK DKK PLN CZK ZAR HKD SGD AED KRW TRY".split())
SIMBOLOS = {"£":"GBP", "US$":"USD", "€":"EUR", "R$":"BRL", "C$":"CAD", "CA$":"CAD",
            "A$":"AUD", "AU$":"AUD", "NZ$":"NZD", "HK$":"HKD", "S$":"SGD", "₹":"INR",
            "₩":"KRW", "₺":"TRY", "$":"$", "¥":"¥"}
ACEITAS = ISO | {"$", "¥"}
PADRAO = "|".join(re.escape(s) for s in sorted(ISO | set(SIMBOLOS), key=lambda s:(-len(s),s)))
_CABECALHO = re.compile(r"^(.*?)(?:\s+|\s*(?:\(|\[))(" + PADRAO + r")(?:\)|\])?$", re.I)
_VALOR = re.compile(r"^([+-]?)\s*(" + PADRAO + r")\s*(.+)$|^(.+?)\s*(" + PADRAO + r")$", re.I)


def codigo(valor):
    s = str(valor).strip().upper()
    if not s or s in {"NONE","NAN","<NA>"}:
        return ""
    return SIMBOLOS.get(s, s if s in ISO else "INDEFINIDA")


def cabecalho(nome):
    m = _CABECALHO.fullmatch(str(nome).strip().replace("_", " "))
    if not m:
        return nome, ""
    return re.sub(r"\s+(em|in)$", "", m[1].strip(), flags=re.I), codigo(m[2])


def separar(texto):
    parenteses = texto.startswith("(") and texto.endswith(")")
    m = _VALOR.fullmatch(texto[1:-1].strip() if parenteses else texto)
    if not m:
        return "",texto
    unidade = codigo(m[2] or m[5])
    numero = (m[1] or "") + (m[3] or m[4]).strip()
    return unidade, ("("+numero+")" if parenteses else numero)


def identificar(coluna, declarada=None, nome="", *, completar=True):
    """Confronta célula, título e coluna Moeda. Um conflito exige revisão."""
    siglas = coluna.map(lambda v: separar(v.strip())[0] if isinstance(v,str) else "").astype("object")
    _, titulo = cabecalho(nome)
    for origem in (titulo, declarada):
        if origem is None or (isinstance(origem, str) and not origem):
            continue
        outra = pd.Series(origem,index=coluna.index) if isinstance(origem,str) else origem.map(codigo)
        # Um símbolo genérico pode ser desambiguado por uma declaração específica.
        dolar = siglas.eq("$") & outra.isin(["USD","CAD","AUD","NZD","HKD","SGD","MXN","ARS","CLP","COP"])
        iene = siglas.eq("¥") & outra.isin(["JPY","CNY"])
        conflito = siglas.ne("") & outra.ne("") & siglas.ne(outra) & ~(dolar | iene)
        siglas = siglas.mask(siglas.eq("") | dolar | iene, outra).mask(conflito, "CONFLITO")
    ativas = set(siglas) - {""}
    if completar and ativas == {"$", "USD"}:
        siglas = siglas.replace("$","USD")
        ativas = {"USD"}
    if completar and declarada is None and len(ativas)==1 and ativas <= ACEITAS:
        siglas = siglas.replace("", next(iter(ativas)))
    return siglas, ativas


def preparar(dados, tipos, escolha):
    """Identifica moedas antes de filtrar. Mantém o índice das linhas de origem."""
    from scripts.motor import sugerir_tipo
    from scripts.cenarios import significado
    declarada = next((dados[c] for c in dados if significado(c)=="moeda"), None)
    mapa = {}
    for c in dados:
        if c.endswith("_moeda") or (tipos.get(c) or sugerir_tipo(c)) != "Valor":
            continue
        auxiliar = c + "_moeda"
        if auxiliar in dados:
            codigos = dados[auxiliar].map(codigo)
        elif declarada is None and pd.api.types.is_numeric_dtype(dados[c]) and not cabecalho(c)[1]:
            continue
        else:
            codigos, ativas = identificar(dados[c],declarada,c)
            if not ativas:
                continue
        mapa[c] = codigos.mask(codigos.eq(""),"INDEFINIDA")
    todas = sorted(set().union(*(set(s) for s in mapa.values())) & ACEITAS)
    if not mapa:
        return dados, [], "Todas"
    tabela = dados.copy(deep=False)
    filtrar = escolha in todas
    mascara = pd.Series(False, index=tabela.index)
    for campo, codigos in mapa.items():
        if filtrar:
            esta = codigos.eq(escolha)
            mascara |= esta
            # Em uma linha com duas moedas, só a coluna da moeda escolhida participa.
            tabela[campo] = tabela[campo].where(esta)
            codigos = codigos.where(esta)
        tabela[campo+"_moeda"] = codigos
    if filtrar:
        tabela = tabela.loc[mascara]
        # Em um arquivo largo podem coexistir "Profit USD" e "Profit EUR".
        # O cabeçalho da outra unidade não deve esconder o campo selecionado.
        presentes = {significado(c) for c in mapa if mapa[c].eq(escolha).any()}
        remover = [c for c in mapa if significado(c) in presentes and not mapa[c].eq(escolha).any()]
        tabela = tabela.drop(columns=remover+[c+"_moeda" for c in remover])
    return tabela, todas, escolha if filtrar else "Todas"
