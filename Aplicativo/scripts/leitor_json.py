"""Leitura de registros JSON locais. Os valores chegam à limpeza como texto."""
import json
from pathlib import Path
import re

import pandas as pd


# Sequências escapadas podem trazer caracteres que a janela ou o Excel não aceitam.
_INCOMPATIVEL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _objeto(pares):
    # O json padrão usa só o último valor de uma chave repetida. Avise antes disso.
    objeto = {}
    for nome, valor in pares:
        if not nome.strip():
            raise ValueError("Há uma chave JSON sem nome. Preencha o nome do campo.")
        if _INCOMPATIVEL.search(nome) or (isinstance(valor, str) and _INCOMPATIVEL.search(valor)):
            raise ValueError("Há caracteres inválidos para a planilha em uma chave ou valor JSON. "
                             "Revise os caracteres de controle no arquivo.")
        if nome in objeto:
            raise ValueError("Há uma chave repetida no mesmo objeto JSON. Diferencie os nomes.")
        objeto[nome] = valor
    return objeto


def _numero_invalido(_):
    raise ValueError("O JSON contém NaN ou infinito. Use um número válido ou null.")


def _tabelas(caminho):
    try:
        # Preservar os dígitos evita arredondar identificadores e valores decimais.
        with Path(caminho).open("rb") as arquivo:
            raiz = json.load(arquivo, object_pairs_hook=_objeto, parse_int=str,
                             parse_float=str, parse_constant=_numero_invalido)
    except json.JSONDecodeError as erro:
        raise ValueError(f"JSON inválido na linha {erro.lineno}, coluna {erro.colno}. "
                         "Confira as aspas, vírgulas e chaves.") from None
    except UnicodeDecodeError:
        raise ValueError("Não foi possível ler os caracteres do JSON. Salve-o em UTF-8.") from None
    except RecursionError:
        raise ValueError("O JSON tem muitos níveis internos. Separe os dados em tabelas.") from None
    except OSError:
        raise ValueError("Não consegui abrir o JSON. Confira o arquivo e a permissão de leitura.") from None

    if isinstance(raiz, list):
        return {"Dados": raiz}
    if not isinstance(raiz, dict):
        raise ValueError("Use uma lista de registros JSON ou um objeto com tabelas nomeadas.")
    tabelas = {k: v for k, v in raiz.items() if isinstance(v, list)}
    if not tabelas:
        return {"Dados": [raiz]}

    # Em respostas de APIs é comum haver campos extras ao lado das tabelas.
    # Disponibilize-os uma vez, sem repetir os metadados em todas as linhas.
    extras = {k: v for k, v in raiz.items() if not isinstance(v, list)}
    if extras:
        nome = "Metadados"
        while nome in tabelas:
            nome += " (geral)"
        tabelas[nome] = [extras]
    return tabelas


def listar_tabelas(caminho) -> list[str]:
    """Retorna os nomes na ordem em que aparecem no arquivo."""
    return list(_tabelas(caminho))


def _campos(objeto, numero, caminho=()):
    for chave, valor in objeto.items():
        partes = (*caminho, chave)
        if isinstance(valor, list):
            raise ValueError(f"O registro {numero} contém uma lista interna. "
                             "Separe essa lista em outra tabela para evitar repetir valores.")
        if isinstance(valor, dict) and valor:
            yield from _campos(valor, numero, partes)
        else:
            # null e campos ausentes viram células vazias. Zero e False são dados.
            yield partes, "" if valor is None else str(valor)


def ler(caminho, tabela="", limite=None) -> pd.DataFrame:
    """Lê uma tabela. O limite reduz as linhas da prévia, preservando as colunas."""
    if limite is not None and (type(limite) is not int or limite < 0):
        raise ValueError("O limite da prévia deve ser um número inteiro maior ou igual a zero.")
    tabelas = _tabelas(caminho)
    nome = tabela or next(iter(tabelas))
    if nome not in tabelas:
        raise ValueError("A tabela solicitada não existe neste JSON. Confira a seleção.")
    if not tabelas[nome]:
        raise ValueError("A tabela JSON está vazia. Selecione uma tabela com registros.")

    caminhos, linhas = {}, []
    for numero, registro in enumerate(tabelas[nome], 1):
        if not isinstance(registro, dict):
            raise ValueError(f"O registro {numero} não é um objeto JSON. "
                             "Cada linha deve ter campos nomeados entre chaves.")
        linha = {}
        for partes, valor in _campos(registro, numero):
            coluna = ".".join(partes)
            # Exemplo de conflito entre um campo literal 'a.b' e um 'b' dentro de 'a'.
            if caminhos.setdefault(coluna, partes) != partes:
                raise ValueError(f"Conflito de nomes no registro {numero}. Renomeie os campos "
                                 "com pontos que coincidem com campos internos.")
            linha[coluna] = valor
        if limite is None or numero <= limite:
            linhas.append(linha)
    if not caminhos:
        raise ValueError("A tabela JSON não contém campos para criar colunas.")
    return pd.DataFrame(linhas, columns=list(caminhos), dtype=object).fillna("")
