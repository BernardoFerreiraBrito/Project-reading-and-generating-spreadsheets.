"""Histórico local do usuário. A interface e as próximas funções usam a mesma API.

SQLite faz parte do Python. As tabelas da planilha variam, por isso cada linha
guarda uma lista JSON na ordem das colunas. Códigos como "0007" continuam textos.
"""
from contextlib import contextmanager, closing, nullcontext
from scripts import protecao as seg
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3

import pandas as pd

CAMINHO = (Path(os.environ.get("LOCALAPPDATA") or Path.home()) /
           "Task automation project" / "banco" / "task_automation.db")
MODOS = ("Desativado", "Manual", "Automático")
TIPOS = {"object", "bool", "boolean", "int64", "Int64", "float64", "Float64", "str", "string"}
TABELAS = ("dados_originais", "dados_tratados", "dados_exportados")
VERSAO = 1
IDENTIFICADOR = 0x54415031  # Identifica o arquivo do aplicativo entre outros bancos SQLite.


class ErroBanco(ValueError):
    """Aviso para o usuário sem incluir os conteúdos particulares."""


def _json(objeto):
    return json.dumps(objeto, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _valor(v):
    # Diferencie os marcadores de ausência do pandas de um campo Python None.
    if v is None:
        return None
    if v is pd.NA:
        return {"ausente": "NA"}
    if pd.isna(v):
        return {"ausente": "NaN"}
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, (str, int, float, bool)):
        return v
    # Os leitores atuais entregam datas como texto. Evite conversões silenciosas.
    raise ErroBanco("Essa coluna contém um tipo que ainda não pode ser salvo no histórico.")


def _restaurar(valor):
    if isinstance(valor, dict):
        if valor == {"ausente": "NA"}:
            return pd.NA
        if valor == {"ausente": "NaN"}:
            return float("nan")
    elif valor is None or isinstance(valor, (str, int, float, bool)):
        return valor
    raise ErroBanco("Encontrei uma célula com formato incompatível no histórico.")


def _quadro(colunas, tipos, indices, linhas):
    # Uma coluna numérica com células vazias deve continuar numérica.
    if len(tipos) != len(colunas) or not set(tipos).issubset(TIPOS):
        raise ErroBanco("Confira os tipos das colunas no histórico.")
    quadro = pd.DataFrame(linhas, index=indices, columns=colunas, dtype=object)
    # No pandas 2, astype("str") transformaria vazios em texto.
    mapa = {c: t for c, t in zip(colunas, tipos)
            if t != "object" and not (t == "str" and pd.__version__.startswith("2."))}
    return quadro.astype(mapa) if mapa else quadro


def _iniciar(con):
    """Crie a estrutura em uma transação. O perfil local dispensa nome real e senha."""
    con.execute("CREATE TABLE usuarios (id INTEGER PRIMARY KEY CHECK(id=1), apelido TEXT NOT NULL)")
    con.execute("INSERT INTO usuarios VALUES (1, 'Perfil local')")
    con.execute("""CREATE TABLE configuracoes (
        usuario INTEGER PRIMARY KEY REFERENCES usuarios(id),
        modo TEXT NOT NULL CHECK(modo IN ('Desativado','Manual','Automático')))""")
    con.execute("INSERT INTO configuracoes VALUES(1, 'Desativado')")
    con.execute("""CREATE TABLE importacoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, usuario INTEGER NOT NULL REFERENCES usuarios(id),
        nome TEXT NOT NULL, modelo TEXT NOT NULL, criado TEXT NOT NULL, atualizado TEXT NOT NULL,
        etapa TEXT NOT NULL, linhas INTEGER NOT NULL, opcoes TEXT NOT NULL)""")
    # As únicas tabelas interpoladas no SQL são constantes internas.
    for tabela in TABELAS:
        con.execute(f"""CREATE TABLE {tabela} (
            trabalho INTEGER REFERENCES importacoes(id) ON DELETE CASCADE,
            posicao INTEGER, indice INTEGER NOT NULL, valores TEXT NOT NULL,
            PRIMARY KEY(trabalho, posicao), UNIQUE(trabalho, indice))""")
    con.execute("""CREATE TABLE historico_limpeza (
        trabalho INTEGER REFERENCES importacoes(id) ON DELETE CASCADE,
        numero INTEGER, instante TEXT NOT NULL, resumo TEXT NOT NULL, regras TEXT NOT NULL,
        PRIMARY KEY(trabalho, numero))""")
    con.execute("""CREATE TABLE relatorios (
        trabalho INTEGER REFERENCES importacoes(id) ON DELETE CASCADE,
        numero INTEGER, instante TEXT NOT NULL, modelo TEXT NOT NULL,
        filtros TEXT NOT NULL, indicadores TEXT NOT NULL, PRIMARY KEY(trabalho, numero))""")
    con.execute(f"PRAGMA application_id = {IDENTIFICADOR}")
    con.execute(f"PRAGMA user_version = {VERSAO}")


def situacao(caminho):
    """Confira o tipo antes de abrir. Nunca substitua um banco desconhecido."""
    caminho = Path(caminho)
    if caminho.is_symlink():
        raise ErroBanco("O arquivo do histórico é um atalho. Verifique a pasta.")
    try:
        with caminho.open("rb") as arquivo:
            cab = arquivo.read(100)
    except FileNotFoundError:
        return "Novo"
    except OSError as erro:
        raise ErroBanco("Não consegui consultar o arquivo do histórico.") from erro
    if cab.startswith(seg.MARCA):
        return "Protegido"
    if cab.startswith(seg.SQLITE) and int.from_bytes(cab[68:72], "big") == IDENTIFICADOR:
        return "Antigo"
    raise ErroBanco("Arquivo de histórico desconhecido ou incompleto. Preserve-o e confira a sua cópia de segurança.")


def _validar(con, completa=False):
    if (con.execute("PRAGMA application_id").fetchone()[0] != IDENTIFICADOR
            or con.execute("PRAGMA user_version").fetchone()[0] != VERSAO):
        raise ErroBanco("Banco incompatível. Confira a versão do aplicativo.")
    if completa:
        tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        exigidas = {"usuarios", "configuracoes", "importacoes", "historico_limpeza", "relatorios", *TABELAS}
        if (not exigidas.issubset(tabelas) or con.execute("PRAGMA quick_check").fetchone()[0] != "ok"
                or con.execute("PRAGMA foreign_key_check").fetchone() is not None):
            raise ErroBanco("A verificação do histórico falhou. A operação foi cancelada.")
        _modo(con)


@contextmanager
def _memoria(conteudo=None, *, completa=False):
    if not all(hasattr(sqlite3.Connection, k) for k in ("serialize", "deserialize")):
        raise ErroBanco("Para usar o histórico protegido, utilize a edição portátil ou Python 3.11+ com SQLite completo.")
    with closing(sqlite3.connect(":memory:")) as con:
        # Não use arquivos temporários em texto aberto para o banco ou suas consultas.
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA temp_store = MEMORY")
        con.execute("PRAGMA trusted_schema = OFF")
        if conteudo is not None:
            if not conteudo.startswith(seg.SQLITE):
                raise ErroBanco("O conteúdo da cópia não é um histórico SQLite.")
            con.deserialize(conteudo)
            _validar(con, completa)
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA secure_delete = ON")
        yield con


@contextmanager
def _erros():
    try:
        yield
    except ErroBanco:
        raise
    except seg.ErroProtecao as erro:
        raise ErroBanco(str(erro)) from erro
    except (sqlite3.Error, OSError, MemoryError) as erro:
        raise ErroBanco("Não consegui acessar o histórico. Confira o arquivo, o espaço livre e as permissões. "
                        "O programa não gravou uma versão sem criptografia.") from erro
    except (TypeError, ValueError, IndexError, KeyError, OverflowError, RecursionError) as erro:
        raise ErroBanco("Formato incompatível. A operação no histórico foi cancelada.") from erro


@contextmanager
def _conectar(caminho, *, escrita=False, criar=False):
    """Abra somente em memória e publique a versão protegida após o commit."""
    with _erros():
        caminho = Path(caminho)
        if criar:
            caminho.parent.mkdir(parents=True, exist_ok=True)
        with seg.exclusivo(caminho) if escrita else nullcontext():
            estado = situacao(caminho)
            if estado == "Antigo":
                raise ErroBanco("Histórico antigo sem criptografia. Use F8 → Proteger histórico. Novas gravações estão pausadas.")
            if estado == "Novo" and not criar:
                raise ErroBanco("Ative o histórico em F8 para salvar uma cópia.")
            conteudo = None if estado == "Novo" else seg.abrir(seg.ler(caminho))
            with _memoria(conteudo) as con:
                del conteudo
                if not escrita:
                    con.execute("PRAGMA query_only = ON")
                with con:
                    con.execute("BEGIN")
                    if estado == "Novo":
                        _iniciar(con)
                    yield con
                if escrita:
                    pacote = seg.selar(con.serialize())
                    seg.gravar(caminho, pacote, substituir=estado != "Novo")


def _reserva(caminho, pacote, tipo):
    nome = f"{tipo}_{datetime.now():%Y%m%d_%H%M%S_%f}.tapbak"
    destino = caminho.with_name(nome)
    seg.gravar(destino, pacote)
    return destino


def _modo(con):
    linha = con.execute("SELECT modo FROM configuracoes WHERE usuario=1").fetchone()
    if not linha or linha[0] not in MODOS:
        raise ErroBanco("Não foi possível conferir a preferência do histórico.")
    return linha[0]


class BancoLocal:
    """Uma instância aponta para um único arquivo. A conexão fecha após cada operação."""

    def __init__(self, caminho=None):
        self.caminho = Path(caminho) if caminho is not None else CAMINHO

    def situacao(self):
        return situacao(self.caminho)

    def proteger(self):
        """Migração explícita. Valide ida e volta antes de trocar o arquivo antigo."""
        p = self.caminho
        with _erros(), seg.exclusivo(p):
            if situacao(p) != "Antigo":
                raise ErroBanco("Somente um histórico da versão anterior pode ser migrado.")
            def ocupado():
                return any(Path(str(p)+fim).exists() for fim in ("-journal","-wal","-shm"))
            if ocupado():
                raise ErroBanco("Feche as outras versões do aplicativo e confira o banco antes de migrar.")
            original = seg.ler(p)
            with _memoria(original, completa=True):
                pass
            pacote = seg.selar(original)
            if seg.abrir(pacote) != original:
                raise ErroBanco("Falha ao conferir a migração. O histórico anterior foi preservado.")
            reserva = _reserva(p, pacote, "Antes_da_migracao")
            if seg.abrir(seg.ler(reserva)) != original:
                raise ErroBanco("Não foi possível validar a cópia de segurança. O histórico foi preservado.")
            if ocupado() or seg.ler(p) != original:
                raise ErroBanco("O banco mudou durante a migração. Feche a versão anterior e tente novamente.")
            seg.gravar(p, pacote, substituir=True)
            return reserva

    def backup(self, destino):
        """Salva o histórico cifrado, restrito à mesma conta do Windows."""
        with _erros():
            if self.situacao() != "Protegido":
                raise ErroBanco("É necessário um histórico protegido para criar uma cópia.")
            if Path(destino).suffix.lower() != ".tapbak":
                raise ErroBanco("Use a extensão .tapbak para a cópia de segurança.")
            pacote = seg.ler(self.caminho)
            with _memoria(seg.abrir(pacote), completa=True):
                pass
            seg.gravar(destino, pacote)

    @staticmethod
    def conferir_backup(origem):
        """Verifique sem substituir a base nem exibir nomes ou conteúdo das linhas."""
        with _erros():
            pacote = seg.ler(origem)
            with _memoria(seg.abrir(pacote), completa=True) as con:
                return con.execute("SELECT count(*) FROM importacoes").fetchone()[0]

    def restaurar(self, origem):
        """Confira a cópia primeiro. Preserve a versão atual antes da restauração."""
        p = self.caminho
        with _erros():
            if Path(origem).suffix.lower() != ".tapbak":
                raise ErroBanco("Escolha uma cópia .tapbak criada pelo aplicativo.")
            pacote = seg.ler(origem)
            with _memoria(seg.abrir(pacote), completa=True):
                pass
            p.parent.mkdir(parents=True, exist_ok=True)
            with seg.exclusivo(p):
                atual = self.situacao()
                if atual == "Antigo":
                    raise ErroBanco("Proteja primeiro o histórico da versão anterior.")
                anterior = None
                if atual == "Protegido":
                    anterior = _reserva(p, seg.ler(p), "Antes_de_restaurar")
                seg.gravar(p, pacote, substituir=atual != "Novo")
                return anterior

    def modo(self):
        if not self.caminho.exists():
            return MODOS[0]
        with _conectar(self.caminho) as con:
            return _modo(con)

    def configurar(self, modo):
        if modo not in MODOS:
            raise ErroBanco("Escolha Desativado, Manual ou Automático.")
        if modo == MODOS[0] and not self.caminho.exists():
            return
        with _conectar(self.caminho, escrita=True, criar=modo != MODOS[0]) as con:
            _modo(con)
            con.execute("UPDATE configuracoes SET modo=? WHERE usuario=1", (modo,))

    def listar(self):
        """Carrega apenas a lista de trabalhos, sem ler as células."""
        if not self.caminho.exists():
            return []
        with _conectar(self.caminho) as con:
            return [dict(linha) for linha in con.execute("""
                SELECT id, nome, modelo, atualizado, etapa, linhas FROM importacoes
                WHERE usuario=1 ORDER BY atualizado DESC, id DESC""")]

    def salvar(self, nome, estado, *, automatico=False, trabalho=None, limpeza=False):
        """Salvar manualmente cria uma cópia. O modo automático atualiza só a sessão em curso."""
        nome = nome.strip()
        if not nome or len(nome) > 90 or not nome.isprintable():
            raise ErroBanco("Dê um nome de até 90 caracteres ao trabalho.")
        if not self.caminho.exists():
            raise ErroBanco("Ative o modo Manual ou Automático antes de salvar.")
        with _conectar(self.caminho, escrita=True) as con:
            modo = _modo(con)
            if modo == MODOS[0] or (automatico and modo != MODOS[2]):
                raise ErroBanco("O salvamento está desativado ou mudou em outra janela. Confira em F8.")
            agora = datetime.now().isoformat(timespec="microseconds")
            opcoes = dict(estado["opcoes"])
            opcoes["inicio_painel"] = agora
            opcoes["quadros"] = {}
            for tabela in TABELAS:
                dados = estado.get(tabela)
                if dados is not None:
                    tipos = list(map(str, dados.dtypes))
                    if not set(tipos).issubset(TIPOS):
                        raise ErroBanco("Uma coluna tem um tipo ainda não suportado pelo histórico.")
                    opcoes["quadros"][tabela] = [list(dados.columns), len(dados), tipos]
            etapa = "Importado"
            if estado.get("dados_tratados") is not None:
                etapa = "Limpo"
            if estado.get("dados_exportados") is not None:
                etapa = "Exportado"
            modelo = opcoes["modelo"]
            valores = (nome, modelo, agora, etapa, len(estado["dados_originais"]), _json(opcoes))
            nova_copia = trabalho is None
            if nova_copia:
                cursor = con.execute("""INSERT INTO importacoes
                    (nome,modelo,atualizado,etapa,linhas,opcoes,usuario,criado) VALUES(?,?,?,?,?,?,1,?)""",
                    (*valores, agora))
                trabalho = cursor.lastrowid
            else:
                if not automatico:
                    raise ErroBanco("Salve uma nova cópia no modo manual.")
                cursor = con.execute("""UPDATE importacoes SET nome=?,modelo=?,atualizado=?,
                    etapa=?,linhas=?,opcoes=? WHERE id=? AND usuario=1""", (*valores, trabalho))
                if cursor.rowcount != 1:
                    raise ErroBanco("O trabalho deixou de existir. Salve uma nova cópia.")
            # Se uma linha falhar, o SQLite desfaz a atualização inteira.
            for tabela in TABELAS:
                con.execute(f"DELETE FROM {tabela} WHERE trabalho=?", (trabalho,))
                dados = estado.get(tabela)
                if dados is None:
                    continue
                linhas = ((trabalho, i, int(r[0]), _json([_valor(v) for v in r[1:]]))
                          for i, r in enumerate(dados.itertuples(index=True, name=None)))
                con.executemany(f"INSERT INTO {tabela} VALUES(?,?,?,?)", linhas)
            if limpeza or (nova_copia and estado.get("dados_tratados") is not None):
                con.execute("""INSERT INTO historico_limpeza
                    SELECT ?, COALESCE(MAX(numero),0)+1, ?, ?, ?
                    FROM historico_limpeza WHERE trabalho=?""",
                    (trabalho, agora, _json(opcoes["resumo"]), _json(opcoes["regras"]), trabalho))
            if estado.get("painel"):
                _salvar_painel(con, trabalho, estado["painel"])
            return trabalho

    def registrar_painel(self, trabalho, painel):
        """Atualizar filtros não exige gravar todas as linhas novamente."""
        with _conectar(self.caminho, escrita=True) as con:
            if _modo(con) != MODOS[2]:
                raise ErroBanco("O modo automático foi desativado. Confira a preferência em F8.")
            _salvar_painel(con, trabalho, painel)
            con.execute("UPDATE importacoes SET modelo=?, atualizado=? WHERE id=? AND usuario=1",
                        (painel["modelo"], datetime.now().isoformat(timespec="microseconds"), trabalho))

    def carregar(self, trabalho):
        """Retorna DataFrames independentes do Excel, do painel e da janela."""
        with _conectar(self.caminho) as con:
            item = con.execute("SELECT * FROM importacoes WHERE id=? AND usuario=1", (trabalho,)).fetchone()
            if not item:
                raise ErroBanco("Não encontrei esse trabalho no histórico.")
            opcoes = json.loads(item["opcoes"])
            opcoes["modelo"] = item["modelo"]
            estado = {"nome": item["nome"], "opcoes": opcoes}
            for tabela in TABELAS:
                estado[tabela] = None
                if tabela not in opcoes["quadros"]:
                    continue
                colunas, tamanho, tipos = opcoes["quadros"][tabela]
                indices, linhas = [], []
                for indice, texto in con.execute(
                        f"SELECT indice,valores FROM {tabela} WHERE trabalho=? ORDER BY posicao", (trabalho,)):
                    valores = json.loads(texto)
                    if not isinstance(valores, list) or len(valores) != len(colunas):
                        raise ErroBanco("Uma das linhas salvas está incompleta.")
                    linhas.append([_restaurar(v) for v in valores])
                    indices.append(indice)
                if len(linhas) != tamanho or len(set(colunas)) != len(colunas):
                    raise ErroBanco("O trabalho salvo contém linhas ou cabeçalhos inconsistentes.")
                estado[tabela] = _quadro(colunas, tipos, indices, linhas)
            estado["limpezas"] = [dict(r) for r in con.execute(
                "SELECT * FROM historico_limpeza WHERE trabalho=? ORDER BY numero", (trabalho,))]
            estado["relatorios"] = [dict(r) for r in con.execute(
                "SELECT * FROM relatorios WHERE trabalho=? ORDER BY numero", (trabalho,))]
            return estado

    def excluir(self, trabalho):
        """A exclusão em cascata só afeta os registros vinculados à cópia escolhida."""
        with _conectar(self.caminho, escrita=True) as con:
            if con.execute("DELETE FROM importacoes WHERE id=? AND usuario=1", (trabalho,)).rowcount != 1:
                raise ErroBanco("Esse trabalho já não consta no histórico.")


def _salvar_painel(con, trabalho, painel):
    valores = (painel["modelo"], _json(painel["filtros"]), _json(painel["indicadores"]))
    anterior = con.execute("""SELECT modelo, filtros, indicadores FROM relatorios
        WHERE trabalho=? ORDER BY numero DESC LIMIT 1""", (trabalho,)).fetchone()
    if anterior and tuple(anterior) == valores:
        return
    con.execute("""INSERT INTO relatorios SELECT ?, COALESCE(MAX(numero),0)+1, ?, ?, ?, ?
                   FROM relatorios WHERE trabalho=?""",
                (trabalho, datetime.now().isoformat(timespec="microseconds"), *valores, trabalho))
