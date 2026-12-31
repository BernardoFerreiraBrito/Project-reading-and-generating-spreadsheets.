"""Ponte pequena para a biblioteca oficial libpq da instalação local do PostgreSQL."""
import ctypes as c
from functools import lru_cache
import os
from pathlib import Path
import re

import pandas as pd


@lru_cache(maxsize=1)
def biblioteca():
    # Carregue apenas a DLL da instalação do PostgreSQL, nunca da pasta dos dados.
    pasta = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    pastas = sorted((p for p in pasta.glob("*") if p.name.isdigit()), key=lambda p: int(p.name), reverse=True)
    for versao in pastas:
        try:
            lib = c.CDLL(str(versao / "bin" / "libpq.dll"))
            break
        except OSError:
            continue
    else:
        raise ValueError("Não encontrei o cliente PostgreSQL x64 em Arquivos de Programas. "
                         "Instale as ferramentas do PostgreSQL para Windows ou use um banco SQLite.")
    ptr, texto, inteiro = c.c_void_p, c.c_char_p, c.c_int
    arr = c.POINTER(texto)
    # ctypes precisa conhecer o tamanho dos ponteiros do processo de 64 bits.
    for nome, retorno, args in (
        ("PQconnectdbParams", ptr, [arr, arr, inteiro]), ("PQfinish", None, [ptr]),
        ("PQstatus", inteiro, [ptr]), ("PQresultStatus", inteiro, [ptr]),
        ("PQexecParams", ptr, [ptr, texto, inteiro, ptr, arr, ptr, ptr, inteiro]),
        ("PQclear", None, [ptr]), ("PQnfields", inteiro, [ptr]), ("PQntuples", inteiro, [ptr]),
        ("PQfname", texto, [ptr, inteiro]), ("PQftype", c.c_uint, [ptr, inteiro]),
        ("PQgetvalue", texto, [ptr, inteiro, inteiro]),
    ):
        metodo = getattr(lib, nome)
        metodo.restype, metodo.argtypes = retorno, args
    return lib


def _vetor(strings):
    vetor = list(strings)
    if any("\x00" in v for v in vetor):
        raise ValueError("Remova os caracteres nulos da seleção.")
    return (c.c_char_p * (len(vetor) + 1))(*(v.encode("utf-8") for v in vetor), None)


class Postgres:
    """Uma sessão curta. Nenhuma credencial é gravada no histórico."""
    def __init__(self, banco, usuario, senha, porta):
        if not banco.strip() or not usuario.strip() or not senha:
            raise ValueError("Preencha o banco, o usuário e a senha do PostgreSQL local.")
        if not re.fullmatch("[0-9]{1,5}", str(porta)) or not 1 <= int(porta) <= 65535:
            raise ValueError("Informe uma porta entre 1 e 65535.")
        self.lib = biblioteca()
        opcoes = dict(host="127.0.0.1", hostaddr="127.0.0.1", port=str(porta), dbname=banco.strip(),
                       user=usuario.strip(), password=senha, client_encoding="UTF8", connect_timeout="4",
                       application_name="Task automation project", gssencmode="disable",
                       options="-c default_transaction_read_only=on -c statement_timeout=15000 "
                               "-c lock_timeout=2500 -c search_path=pg_catalog -c datestyle=ISO,DMY")
        # Zero impede que um nome de banco seja reinterpretado como uma URL.
        self.con = self.lib.PQconnectdbParams(_vetor(opcoes), _vetor(opcoes.values()), 0)
        if not self.con or self.lib.PQstatus(self.con) != 0:
            self.fechar()
            raise ValueError("Não consegui conectar ao PostgreSQL local. Confira o serviço, a porta, "
                             "o nome do banco, o usuário e a senha.")
        try:
            self._ler("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
        except Exception:
            self.fechar()
            raise

    def fechar(self):
        if self.con:
            self.lib.PQfinish(self.con)
            self.con = None

    close = fechar  # Usado por contextlib.closing ao sair do bloco de leitura.

    def _ler(self, sql, parametros=()):
        """Aceita comandos fixos do programa. Valores do filtro são parâmetros separados."""
        if not self.con:
            raise ValueError("A conexão foi encerrada. Atualize a lista de tabelas.")
        lib = self.lib
        resultado = lib.PQexecParams(self.con, sql.encode("utf8"), len(parametros),
                                     None, _vetor(parametros), None, None, 0)
        if not resultado:
            raise ValueError("A conexão foi interrompida. Atualize a lista e tente novamente.")
        try:
            if lib.PQresultStatus(resultado) not in (1, 2):
                raise ValueError("Não consegui consultar a tabela. Confira a permissão de leitura, "
                                 "os tipos das colunas e o tempo de resposta do banco.")
            campos = range(lib.PQnfields(resultado))
            if any(lib.PQftype(resultado, i) == 17 for i in campos):
                raise ValueError("Há campos binários nesta tabela. Selecione uma tabela de texto e números.")
            colunas = [lib.PQfname(resultado, i).decode("utf8") for i in campos]
            # A libpq retorna um texto vazio para NULL. O motor já trata campos vazios.
            linhas = [[lib.PQgetvalue(resultado, linha, i).decode("utf8") for i in campos]
                      for linha in range(lib.PQntuples(resultado))]
            return colunas, linhas
        finally:
            lib.PQclear(resultado)

    def tabelas(self):
        # O catálogo exclui visões, tabelas externas, partições filhas e esquemas internos.
        _, linhas = self._ler("""SELECT n.nspname, c.relname FROM pg_class c
            JOIN pg_namespace n ON c.relnamespace=n.oid
            WHERE c.relkind IN ('r','p') AND NOT c.relispartition
              AND n.nspname NOT LIKE 'pg_%' AND n.nspname <> 'information_schema'
              AND has_schema_privilege(n.oid,'USAGE') AND has_table_privilege(c.oid,'SELECT')
            ORDER BY n.nspname,c.relname""")
        return [(a, b) for a, b in linhas]

    def ler(self, tabela, coluna="", valor="", limite=None):
        if tabela not in self.tabelas():
            raise ValueError("Tabela indisponível. Atualize a lista.")
        def ident(nome):
            return '"' + nome.replace('"', '""') + '"'
        origem = ".".join(ident(campo) for campo in tabela)
        sql = f"SELECT * FROM {origem}"
        parametros = []
        if coluna:
            nomes, _ = self._ler(sql + " LIMIT 0")
            if coluna not in nomes:
                raise ValueError("O campo do filtro não existe mais.")
            sql += f" WHERE {ident(coluna)}::text = $1"
            parametros.append(valor)
        if limite is not None:
            if type(limite) is not int or limite < 0:
                raise ValueError("Confira o limite da prévia.")
            parametros.append(str(limite))
            sql += f" LIMIT $" + str(len(parametros))
        nomes, linhas = self._ler(sql, parametros)
        return pd.DataFrame(linhas, columns=nomes, dtype=str)
