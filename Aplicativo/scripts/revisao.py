"""Explica as diferenças, sempre comparando com o arquivo lido no início."""
import pandas as pd


def base_painel(app):
    """Respeita a seleção mesmo após reordenar, filtrar ou renomear no Excel."""
    selecionadas = [n for n, opcao in app.colunas_escolhidas.items() if opcao.get()]
    dados = app.dados_limpos
    if app.dados_exportar is not None:
        # O nome de origem permite reconhecer CPF mesmo depois de uma troca de nome.
        dados = app.dados_exportar.rename(columns=app.nomes_originais)
    from scripts.inclusao import identificar
    incluir = {c for c in selecionadas if not identificar(c)}
    for coluna in selecionadas:
        for final in ("_valido", "_valida", "_repetido", "_moeda"):
            if coluna + final not in app.colunas_escolhidas:
                incluir.add(coluna + final)
    return dados.loc[:, [c for c in dados.columns if c in incluir]]


def _texto(dado, cpf):
    if pd.isna(dado) or str(dado) == "":
        return "(vazio)"
    if cpf:
        return "(CPF oculto)"
    # As aspas deixam visíveis os espaços nas bordas do texto.
    return f'“{dado}”' if isinstance(dado, str) else str(dado)


def comparar(app, inicio=0, quantidade=25):
    """Lê uma página da origem por vez, sem copiar a planilha inteira."""
    selecionadas = [c for c, marcada in app.colunas_escolhidas.items() if marcada.get()]
    for indice in app.dados.index[inicio:inicio + quantidade]:
        origem = app.origens_linha.get(indice, {})
        numero = origem.get("linha", indice + 2)
        linha = f"{origem['arquivo']} • {numero}" if origem.get("arquivo") else str(numero)
        if indice in app.excluidas:
            yield linha, "Linha inteira", "Na origem", "Removida", app.excluidas[indice]
            continue
        for coluna in selecionadas:
            if coluna not in app.dados_limpos:
                if indice == app.dados.index[0]:
                    yield linha, coluna, "Na origem", "Fora da cópia", "Retirada confirmada no diagnóstico"
                continue
            antes = app.dados.at[indice, coluna]
            depois = app.dados_limpos.at[indice, coluna]
            tipo = app.tipos_colunas.get(coluna)
            cpf = tipo == "CPF" or "cpf" in coluna.casefold() or "documento" in coluna.casefold()
            original = _texto(antes, cpf)
            proposto = _texto(depois, cpf)
            motivos = list(app.motivos.get((indice, coluna), []))
            if (pd.isna(antes) or str(antes) == "") and pd.isna(depois) and not motivos:
                continue
            if original == proposto and not motivos and (not cpf or str(antes) == str(depois)):
                continue
            if isinstance(antes, str) and antes.strip() != antes and str(antes) != str(depois):
                motivos.append("Espaços nas pontas")
            if cpf and str(antes) != str(depois):
                motivos.append("Formato de CPF")
            elif tipo == "Valor" and not pd.isna(depois) and not isinstance(depois, str):
                motivos.append("Valor numérico")
            elif tipo == "Data" and original != proposto and not motivos:
                motivos.append("Data em dia/mês/ano")
            elif tipo in {"Nome", "Vendedor", "Produto", "Cidade", "Estado"} and str(antes).strip() != str(depois):
                motivos.append("Maiúsculas e minúsculas")
            yield linha, coluna, original, proposto, " • ".join(motivos) or "Padronização"
