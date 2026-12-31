"""Leitura de tabelas SQLite locais. Não executa consultas fornecidas pelo usuário."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

import pandas as pd


@contextmanager
def _abrir(caminho):
    """Abre apenas um arquivo existente e libera a conexão mesmo se a leitura falhar."""
    try:
        arquivo = Path(caminho).resolve()
        if not arquivo.is_file():
            raise ValueError("O banco SQLite não foi encontrado. Selecione um arquivo existente.")

        # as_uri protege caracteres como # e %. mode=ro impede criar ou alterar o banco.
        uri = arquivo.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as banco:
            banco.execute("PRAGMA query_only = ON")
            banco.execute("PRAGMA trusted_schema = OFF")
            # A lista de tabelas e os registros pertencem à mesma leitura.
            banco.execute("BEGIN")
            yield banco
    except sqlite3.Error as erro:
        codigo = getattr(erro, "sqlite_errorcode", 0) & 255
        if codigo in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise ValueError("O banco SQLite está ocupado. Aguarde e tente novamente.") from erro
        if codigo in (sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CORRUPT):
            raise ValueError("Arquivo SQLite inválido, danificado ou criptografado. Confira a origem.") from erro
        raise ValueError("Não consegui ler o SQLite. Confira a permissão de leitura e o formato da tabela.") from erro
    except OSError as erro:
        raise ValueError("Não consegui acessar o banco SQLite. Confira o local e as permissões.") from erro


def _tabelas(banco):
    # table_list distingue tabelas comuns, virtuais, auxiliares (shadow) e visões.
    catalogo = banco.execute("PRAGMA main.table_list")
    if not catalogo.description:
        raise ValueError("Esta leitura requer SQLite 3.37 ou mais recente. Atualize o Python do projeto.")
    comuns = {nome for _, nome, tipo, *_ in catalogo
              if tipo == "table" and not nome.casefold().startswith("sqlite_")}
    # A ordem do catálogo mantém a primeira tabela do exemplo igual à primeira aba do Excel.
    nomes = banco.execute("SELECT name FROM main.sqlite_schema WHERE type = 'table' ORDER BY rowid")
    tabelas = [nome for (nome,) in nomes if nome in comuns]
    if not tabelas:
        raise ValueError("Não há tabelas de dados neste banco SQLite. Visões e tabelas virtuais ficam de fora.")
    return tabelas


def listar_tabelas(caminho) -> list[str]:
    """Devolve os nomes originais para o seletor do aplicativo."""
    with _abrir(caminho) as banco:
        return _tabelas(banco)


def _texto(valor):
    # Converter antes de montar a tabela evita arredondar IDs grandes com valores nulos.
    if valor is None:
        return ""
    if isinstance(valor, bytes) or (isinstance(valor, str) and "\x00" in valor):
        raise ValueError("A tabela contém dados binários ou texto com caractere nulo. "
                         "Escolha uma tabela sem esses campos ou exporte apenas os campos de texto e números.")
    return str(valor)


def ler(caminho, tabela="", limite=None) -> pd.DataFrame:
    """Lê todas as linhas da tabela escolhida. O limite serve apenas para a prévia."""
    if limite is not None and (type(limite) is not int or not 0 <= limite < 2**63):
        raise ValueError("O limite de linhas deve ser um número inteiro não negativo.")
    with _abrir(caminho) as banco:
        opcoes = _tabelas(banco)
        nome = tabela or opcoes[0]
        if nome not in opcoes:
            raise ValueError("A tabela escolhida não está disponível neste banco SQLite. Confira a seleção.")

        # O SQLite aceita parâmetros para valores, mas exige o nome da tabela no SQL.
        # Usamos apenas um nome do catálogo e duplicamos as aspas internas.
        identificador = nome.replace('"', '""')
        cursor = banco.execute(f'SELECT * FROM main."{identificador}" LIMIT ?',
                               (-1 if limite is None else limite,))
        colunas = [campo[0] for campo in cursor.description]
        linhas = ([_texto(valor) for valor in linha] for linha in cursor)
        return pd.DataFrame(linhas, columns=colunas, dtype=str)
