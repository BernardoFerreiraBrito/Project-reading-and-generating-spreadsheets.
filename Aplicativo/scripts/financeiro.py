"""Cálculos para o painel Financeiro. Nenhuma taxa é obtida de fontes externas."""
from decimal import Decimal, DecimalException, ROUND_HALF_UP
import math

import pandas as pd

if __package__:
    from . import cenarios as c
else:
    import cenarios as c


def prazos_incompativeis(taxa, prazo):
    t, p = c.significado(taxa), c.significado(prazo)
    return ("anual" in t and "mes" in p) or ("mensal" in t and "ano" in p)


def juros_do_periodo(capital, taxa, prazo, regime, cabecalho):
    """Taxa em % quando indicada. Para frações, o cabeçalho deve ser Taxa decimal."""
    try:
        texto = str(taxa).strip().replace(" ", "").replace(",", ".")
        nome = c.significado(cabecalho)
        if texto.endswith("%") or "%" in nome:
            i = Decimal(texto.removesuffix("%")) / 100
        elif nome == "taxa decimal":
            i = Decimal(texto)
        else:
            return None
        n, principal = Decimal(str(prazo)), Decimal(str(capital))
        if not all(v.is_finite() for v in (n, i, principal)):
            return None
        if n != int(n) or not 0 <= n <= 12000 or principal < 0 or i < 0:
            return None
        if c.chave(regime) in ("simples", "juros simples", "simple"):
            juros = principal * i * n
        elif c.chave(regime) in ("composto", "compostos", "juros compostos", "compound"):
            juros = principal * ((1 + i) ** int(n) - 1)
        else:
            return None
        resultado = float(juros.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        return resultado if math.isfinite(resultado) else None
    except (DecimalException, ValueError, TypeError, OverflowError):
        return None


def calcular(tabela, buscar, numeros, formatar, serie, meses, grupos, dimensao, avisos):
    """Distingue movimentos de caixa e contratos. Não soma saldos de várias datas."""
    def ler(*nomes):
        campo = buscar(*nomes)
        if campo is None:
            return pd.Series(float("nan"), index=tabela.index)
        return numeros(tabela[campo])

    def total(coluna):
        return formatar(coluna.sum(min_count=1), True)

    series = []
    def incluir(titulo, valores, eixo, grafico="barras", mensal=False):
        if eixo is None:
            return
        grupo = serie(titulo, eixo, valores, True, mensal=mensal)
        if grupo["itens"]:
            series.append(dict(grupo, grafico=grafico))

    campo_capital = buscar(*c.CAPITAL)
    taxa, prazo, regime = buscar(*c.TAXA), buscar(*c.PRAZO), buscar(*c.REGIME)
    campo_juros = buscar("juros", "juros pagos", "juros recebidos", "valor dos juros")
    movimentos = buscar(*c.NATUREZA, "tipo")
    if any(x is not None for x in (campo_capital, taxa, campo_juros, buscar("montante"))):
        capital = ler(*c.CAPITAL) if campo_capital else ler("valor")
        juros = ler("juros", "juros pagos", "juros recebidos", "valor dos juros")
        montante = ler("montante", "valor final")
        # Primeiro respeite o que veio no arquivo. Só complete o que está ausente.
        informados = juros.notna()
        juros = juros.fillna((montante - capital).round(2))
        derivados = int((juros.notna() & ~informados).sum())
        calculados = 0
        if taxa and prazo and regime:
            if prazos_incompativeis(taxa, prazo):
                avisos.append("Unidades incompatíveis. Use a mesma unidade de tempo na taxa e no prazo.")
            else:
                periodos = ler(*c.PRAZO)
                for idx in tabela.index[juros.isna()]:
                    valor = juros_do_periodo(capital.at[idx], tabela.at[idx, taxa], periodos.at[idx],
                                             tabela.at[idx, regime], taxa)
                    if valor is not None:
                        juros.at[idx] = valor
                        calculados += 1
        diferenca = (montante - capital - juros).abs().gt(0.009).sum()
        if diferenca:
            avisos.append(f"Em {diferenca} linha(s), o montante informado difere de capital mais juros. Confira encargos ou erros.")
        montante = montante.fillna(capital + juros)
        avisos.append(f"Juros informados em {informados.sum()} linha(s), obtidos por diferença em {derivados} e calculados em {calculados}. Cada linha representa uma operação.")
        if juros.isna().any():
            avisos.append(f"Sem juros em {juros.isna().sum()} linha(s). Para calcular, use Capital, Taxa (ex.: 2%), Períodos inteiros e Regime (simples ou composto). Para 0,02 use Taxa decimal. Confira se a taxa e o prazo têm a mesma unidade.")
        if calculados:
            avisos.append("Juros simples = capital × taxa × períodos. Compostos = capital × ((1 + taxa) elevado ao número de períodos − 1). Cada resultado é arredondado a centavos.")
        cartoes = [("Capital", total(capital)), ("Juros", total(juros)), ("Montante", total(montante)),
                   ("Sem juros apurados", formatar(juros.isna().sum()))]
        incluir("Juros por mês", juros, meses, "colunas", True)
        incluir(f"Juros por {dimensao.lower()}", juros, grupos)
        incluir(f"Capital por {dimensao.lower()}", capital, grupos, "rosca")
        incluir("Montante por mês", montante, meses, "linha", True)
        incluir(f"Montante por {dimensao.lower()}", montante, grupos)
        medida = juros
    elif buscar(*c.ENTRADAS, *c.SAIDAS) or (movimentos and buscar("valor", "total")):
        if buscar(*c.ENTRADAS, *c.SAIDAS):
            entradas, saidas = ler(*c.ENTRADAS), ler(*c.SAIDAS)
            if not buscar(*c.ENTRADAS) or not buscar(*c.SAIDAS):
                avisos.append("Falta uma coluna de entradas ou saídas. Não há resultado líquido para comparar.")
        else:
            natureza = tabela[movimentos].map(c.chave)
            valores = ler("valor", "total")
            entradas = valores.where(natureza.isin(map(c.chave, c.ENTRADAS)))
            saidas = valores.where(natureza.isin(map(c.chave, c.SAIDAS)))
        if (saidas < 0).any():
            avisos.append("Saídas são tratadas como despesas pelo valor absoluto. Confira eventuais estornos.")
        saidas = saidas.abs()
        ausentes = entradas.isna() & saidas.isna()
        fluxo = (entradas.fillna(0) - saidas.fillna(0)).mask(ausentes)
        if ausentes.any():
            avisos.append(f"{ausentes.sum()} linha(s) sem movimento reconhecido. Confira valor e natureza.")
        ambos = entradas.notna().any() and saidas.notna().any()
        cartoes = [("Entradas", total(entradas)), ("Saídas", total(saidas)),
                   ("Resultado líquido", total(fluxo) if ambos else "—"), ("A conferir", formatar(ausentes.sum()))]
        incluir("Entradas por mês", entradas, meses, "colunas", True)
        incluir(f"Entradas por {dimensao.lower()}", entradas, grupos)
        incluir(f"Saídas por {dimensao.lower()}", saidas, grupos, "rosca")
        if ambos:
            incluir("Resultado por mês", fluxo, meses, "linha", True)
        incluir("Saídas por mês", saidas, meses, "colunas", True)
        medida = fluxo
    else:
        medida = ler("valor", "total")
        cartoes = [("Lançamentos", formatar(len(tabela))), ("Soma", total(medida)),
                   ("Média", formatar(medida.mean(), True)), ("Sem valor", formatar(medida.isna().sum()))]
        incluir("Valor por mês", medida, meses, "colunas", True)
        incluir(f"Valor por {dimensao.lower()}", medida, grupos)
        avisos.append("Para ver o fluxo, inclua Entradas e Saídas. Para calcular juros, inclua Capital, Taxa, Períodos e Regime.")
    if meses is not None and meses.eq("Sem data").any():
        avisos.append("Os registros sem data válida aparecem em Sem data e entram nos totais.")
    return cartoes, series
