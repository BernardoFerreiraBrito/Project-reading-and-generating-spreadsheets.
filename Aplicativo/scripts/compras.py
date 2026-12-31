"""Compara propostas ou datas. Um acréscimo de preço não comprova cobrança de juros."""
import pandas as pd

if __package__:
    from .cenarios import chave
else:
    from cenarios import chave

VISTA = ("à vista", "valor à vista", "preço à vista", "preço de tabela", "total à vista")
PRAZO = ("a prazo", "preço a prazo", "total a prazo", "valor a prazo", "valor parcelado", "total parcelado",
         "valor com juros", "preço com juros")
PARCELA = ("valor da parcela", "valor parcela", "parcela", "prestação")
NUMERO = ("parcelas", "número de parcelas", "qtd parcelas", "nº parcelas", "quantidade de parcelas")
ANTES = ("preço anterior", "preço antigo", "valor anterior", "valor antigo", "preço inicial",
         "valor original", "valor sem juros", "preço sem juros", "custo anterior")
DEPOIS = ("preço atual", "preço novo", "valor atual", "novo preço", "novo valor", "custo atual", "valor novo")
PRECO = ("preço unitário", "custo unitário", "valor unitário", "preço de compra", "preço", "custo", "valor")
FORNECEDOR = ("fornecedor", "nome do fornecedor", "distribuidor")
PRODUTO = ("produto", "item", "descrição do produto", "mercadoria", "serviço")
UNIDADE = ("unidade", "unidade de medida", "un", "embalagem")


def identificar(buscar):
    if buscar(*VISTA) or (buscar(*ANTES) and buscar(*PRAZO, *PARCELA)):
        return "propostas"
    if buscar(*ANTES, *DEPOIS):
        return "reajustes"
    if buscar(*FORNECEDOR) and buscar(*PRECO):
        return "historico"
    return None


def comparar(tabela, buscar, numeros, formatar, rotulo, data, avisos, modo):
    """Só compara valores da mesma linha ou do mesmo item, fornecedor e unidade."""
    def ler(*opcoes):
        coluna = buscar(*opcoes)
        if coluna is None:
            return pd.Series(float("nan"), index=tabela.index)
        return numeros(tabela[coluna])

    produto, fornecedor, unidade = buscar(*PRODUTO), buscar(*FORNECEDOR), buscar(*UNIDADE)
    chaves = [c for c in (produto, fornecedor, unidade) if c]
    def nome(idx):
        partes = [rotulo(tabela.at[idx, c]) for c in chaves]
        return " · ".join(partes) or f"Proposta {idx+1}"

    comparacoes = []
    historico = modo == "historico"
    proposta = modo == "propostas"
    if historico:
        if not data or not produto:
            avisos.append("Para comparar o histórico, inclua Produto, Fornecedor, Data e Preço unitário.")
        else:
            texto = tabela[data].astype("string").str.strip()
            iso = texto.str.match(r"^\d{4}-\d\d-\d\d", na=False)
            datas = pd.to_datetime(texto.mask(iso), format="mixed", dayfirst=True, errors="coerce")
            datas.loc[iso] = pd.to_datetime(texto[iso].str[:10], format="%Y-%m-%d", errors="coerce")
            precos = ler(*PRECO)
            base = tabela[chaves].copy()
            for col in chaves:
                base[col] = base[col].astype("string").str.strip().str.casefold().replace("", pd.NA)
            aptas = base.notna().all(axis=1) & datas.notna() & precos.ge(0)
            if (~aptas).any():
                avisos.append(f"{(~aptas).sum()} linha(s) sem data, identificação ou preço utilizável.")
            ignorados = 0
            for _, grupo in base[aptas].groupby(chaves, sort=False):
                dias = datas.loc[grupo.index].dt.normalize()
                inicio, fim = dias.min(), dias.max()
                primeiro = precos.loc[dias[dias.eq(inicio)].index].unique()
                ultimo = precos.loc[dias[dias.eq(fim)].index].unique()
                if inicio == fim or len(primeiro) != 1 or len(ultimo) != 1 or primeiro[0] <= 0:
                    ignorados += 1
                    continue
                comparacoes.append((nome(grupo.index[0]), primeiro[0], ultimo[0],
                                    f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}"))
            if ignorados:
                avisos.append(f"{ignorados} grupo(s) sem duas datas diferentes, com base zero ou cotações conflitantes no mesmo dia. Tente ampliar o período.")
            avisos.append("A comparação usa o primeiro e o último preço válidos de cada produto e fornecedor no período. Confira a unidade e as datas na tabela.")
    else:
        antes = ler(*VISTA, *ANTES) if proposta else ler(*ANTES)
        depois = ler(*PRAZO) if proposta else ler(*DEPOIS)
        if proposta and buscar(*NUMERO) and buscar(*PARCELA):
            parcelas, valor = ler(*NUMERO), ler(*PARCELA)
            entrada = ler("entrada", "valor da entrada") if buscar("entrada", "valor da entrada") else 0
            calculo = (parcelas * valor + entrada).round(2)
            calculo = calculo.where(parcelas.gt(0) & parcelas.mod(1).eq(0) & valor.ge(0) & (entrada >= 0))
            divergentes = (depois - calculo).abs().gt(.009)
            if divergentes.any():
                avisos.append(f"{divergentes.sum()} total(is) divergem das parcelas. Foi mantido o total a prazo informado.")
            depois = depois.fillna(calculo)
            avisos.append("Quando falta o total a prazo, uso entrada + número de parcelas × valor da parcela. Sem coluna de entrada, considero zero.")
        validos = antes.gt(0) & depois.ge(0)
        for idx in tabela.index[validos]:
            comparacoes.append((nome(idx), antes.at[idx], depois.at[idx], f"Item {idx+1}"))
        if (~validos).any():
            avisos.append(f"{(~validos).sum()} linha(s) sem par de preços válido. O valor de referência precisa ser maior que zero.")
    if proposta:
        avisos.append("O acréscimo total compara o preço a prazo com o à vista. Pode incluir tarifas ou descontos. Não representa uma taxa de juros mensal.")
        a, b = "À vista", "A prazo"
    else:
        avisos.append("A variação mostra a mudança de preço observada. A planilha, por si só, não identifica juros nem inflação como causa.")
        a, b = "Anterior", "Atual"

    linhas = []
    for item, inicial, final, referencia in comparacoes:
        diferenca = round(float(final - inicial), 2)
        percentual = 100 * diferenca / inicial
        linhas.append((item, inicial, final, diferenca, percentual, referencia))
    linhas.sort(key=lambda x: -x[4])
    if not linhas:
        avisos.append("Sem comparação disponível. Use Preço à vista e Total a prazo, ou Preço anterior e Preço atual.")
    if len(linhas) == 1:
        _, inicial, final, delta, pct, _ = linhas[0]
        cartoes = [(a, formatar(inicial, True)), (b, formatar(final, True)),
                   ("Diferença", formatar(delta, True)), ("Variação", formatar(pct)+"%")]
    else:
        cartoes = [("Comparações", str(len(linhas))), ("Altas", str(sum(l[3] > 0 for l in linhas))),
                   ("Quedas", str(sum(l[3] < 0 for l in linhas))),
                   ("Maior variação", formatar(linhas[0][4])+"%" if linhas else "—")]
    series = []
    if linhas:
        serie = [(l[0], float(l[4])) for l in linhas]
        distribuicao = [("Alta", sum(l[3] > 0 for l in linhas)), ("Estável", sum(l[3] == 0 for l in linhas)),
                        ("Queda", sum(l[3] < 0 for l in linhas))]
        series = [
            {"titulo": "Acréscimo total (%)" if proposta else "Variação no período (%)",
             "moeda": False, "percentual": True, "itens": serie},
            {"titulo": "Preços por item", "moeda": True, "grafico": "pares", "legendas": (a, b),
             "par": [float(l[1]) for l in linhas], "itens": [(l[0], float(l[2])) for l in linhas]},
            {"titulo": "Distribuição das diferenças", "grafico": "rosca", "moeda": False, "itens": distribuicao},
        ]
    detalhe = {"colunas": ["Produto / fornecedor", a, b, "Diferença", "Variação", "Referência"],
               "linhas": [(nome, formatar(i, True), formatar(f, True), formatar(d, True),
                           formatar(p)+"%", ref) for nome, i, f, d, p, ref in linhas]}
    return dict(cartoes=cartoes, series=series, detalhe=detalhe, modo=modo)
