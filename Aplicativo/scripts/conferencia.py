"""Reabre o Excel temporário e confere o conteúdo antes da entrega da cópia."""
from datetime import date, datetime
from decimal import Decimal
from itertools import chain, zip_longest
from numbers import Real

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


def _mesmo_valor(esperado, lido, tipo):
    """Datas reais e células em branco têm representações próprias no Excel."""
    if pd.isna(esperado) or (isinstance(esperado, str) and esperado == ""):
        return lido is None
    if isinstance(esperado, bool):
        return type(lido) is bool and esperado == lido
    if isinstance(esperado, (Real, Decimal)):
        # Impede aceitar True no lugar de 1 ou um código de texto no lugar de um número.
        return type(lido) in (int, float) and Decimal(str(esperado)) == Decimal(str(lido))
    if isinstance(lido, datetime):
        if isinstance(esperado, date):
            return esperado == lido or (type(esperado) is date and esperado == lido.date())
        return tipo in {"Data", "Data BR", "Data Europa", "Data EUA", "Data Excel"} and lido.strftime("%d/%m/%Y") == esperado
    if isinstance(esperado, str):
        esperado = esperado.replace("\r\n", "\n").replace("\r", "\n")
    return esperado == lido


def verificar_excel(caminho, dados, resumo, problemas, tipos):
    """Compara as três tabelas linha por linha sem carregar outro livro inteiro na memória."""
    # No Windows, uma interrupção no meio de iter_rows pode manter o ZIP aberto.
    # Controlamos também o descritor para liberar o temporário mesmo com um erro.
    with open(caminho, "rb") as arquivo:
        livro = load_workbook(arquivo, read_only=True, data_only=False, keep_links=False)
        _comparar(livro, dados, resumo, problemas, tipos)


def _comparar(livro, dados, resumo, problemas, tipos):
    from scripts import cadastros_rh as rh, moedas
    from scripts.cenarios import significado
    posicoes = {c:i for i,c in enumerate(dados)}
    geral = next((i for c,i in posicoes.items() if significado(c)=="moeda"),None)
    salarios = {i:(posicoes.get(c+"_moeda",geral), moedas.cabecalho(c)[1] or "BRL")
                for c,i in posicoes.items() if tipos.get(c)=="Valor" and rh.salarial(c)}
    try:
        for nome, quadro, inicio in (("Dados limpos", dados, 1), ("Resumo", resumo, 4),
                                    ("Linhas com problema", problemas, 1)):
            aba = livro[nome]
            if aba.max_column != len(quadro.columns) or aba.max_row != inicio + len(quadro):
                raise ValueError(f"A quantidade de linhas ou colunas mudou na aba {nome}. "
                                 "A exportação foi interrompida.")
            # A primeira linha de cada tabela contém os nomes originais das colunas.
            colunas = tuple(quadro.columns)
            esperadas = chain([colunas], quadro.itertuples(index=False, name=None))
            lidas = aba.iter_rows(min_row=inicio)
            for i, (esperada, lida) in enumerate(zip_longest(esperadas, lidas), inicio):
                if esperada is None or lida is None or len(esperada) != len(lida):
                    raise ValueError(f"Não consegui conferir a linha {i} da aba {nome}.")
                for j, (valor, celula) in enumerate(zip(esperada, lida)):
                    tipo = tipos.get(colunas[j]) if nome == "Dados limpos" and i > inicio else None
                    if tipo=="Valor" and j in salarios and type(celula.value) in (int,float):
                        indice, sigla = salarios[j]
                        if indice is not None:
                            sigla = moedas.codigo(esperada[indice])
                        mascara = celula.number_format or ""
                        prefixo = "R$" if sigla=="BRL" else sigla
                        if "#,##0.00" not in mascara or (sigla in moedas.ACEITAS and f'"{prefixo}"' not in mascara):
                            raise ValueError(f"Confira a moeda e os centavos na coluna {colunas[j]}, linha {i}.")
                    if celula.data_type in ("f", "e") or not _mesmo_valor(valor, celula.value, tipo):
                        endereco = get_column_letter(j + 1) + str(i)
                        raise ValueError(f"A célula {endereco} da aba {nome} mudou ao gravar o Excel. "
                                         "Confira o tipo da coluna. A cópia não foi salva.")
    finally:
        livro.close()
