"""Prepara uma cópia para revisão. Nomes, e-mails e outros dados pessoais podem permanecer."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import unicodedata

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


# Detecta onze posições, inclusive em textos livres e com máscara parcial.
# A validade dos dígitos não importa para a privacidade. Telefones de onze
# dígitos também podem ser ocultados por precaução.
_CPF = re.compile(
    r"(?<!\d)[\d*xX#•](?:[.\s-]*[\d*xX#•]){10}(?!\d)"
    r"|(?i:\bc\.?p\.?f\b.*\d)"
)
_ORIGEM = re.compile(
    r"(?:[a-z]:[\\/]|\\\\|file:/|(?:^|\s)(?:/|\.\.?/)\S+/|\.(?:xlsx?|csv|json|sqlite3?|db|xlsm|pbix|pbip)\b)",
    re.I,
)
_OCULTO = "[oculto]"


def _chave(nome: object) -> str:
    """Trata C.P.F., CPF_cliente e nomes com acentos de forma consistente."""
    texto = unicodedata.normalize("NFKD", str(nome)).casefold()
    return "".join(letra for letra in texto if letra.isalnum())


def _restrita(nome: str, protegidas: set[str]) -> bool:
    chave = _chave(nome)
    # Retira o CPF e as colunas auxiliares criadas pelo app, inclusive se a
    # pessoa escolheu manualmente o tipo CPF para uma coluna com outro nome.
    return (
        any(trecho in chave for trecho in (
            "cpf", "documento", "cadastrodepessoafisica", "cadastrodepessoasfisicas",
            "arquivo", "caminho", "problema", "original",
        ))
        or chave in {"fonte", "origem", "linhaorigem", "linhaoriginal", "valorbruto", "filtro"}
        or chave in protegidas
        or bool(_CPF.search(nome) or _ORIGEM.search(nome))
    )


def _valor(valor: object) -> object:
    if pd.isna(valor):
        return None
    # Também confere valores que o Excel interpretou como números.
    texto = unicodedata.normalize("NFKC", str(valor))
    if _CPF.search(texto) or _ORIGEM.search(texto):
        return _OCULTO
    # O prefixo protege fórmulas vindas de campos de texto. Um número
    # negativo de verdade continua numérico, inclusive em colunas de valores.
    if isinstance(valor, str) and texto.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def preparar_copia(dados: pd.DataFrame, tipos: dict | None = None) -> pd.DataFrame:
    """Devolve os campos a conferir na tela, sem alterar as linhas da base de trabalho."""
    protegidas = {
        _chave(coluna) + sufixo
        for coluna, tipo in (tipos or {}).items() if _chave(tipo) == "cpf"
        for sufixo in ("", "valido", "valida", "repetido", "repetida")
    }
    campos = {}
    for posicao, coluna in enumerate(dados.columns):
        nome = str(coluna).strip()
        if not nome or _restrita(nome, protegidas):
            continue
        nome = str(_valor(nome))
        if nome in campos:
            raise ValueError("Há duas colunas com o mesmo nome. Renomeie uma delas antes de compartilhar.")
        campos[nome] = dados.iloc[:, posicao].map(_valor)

    if not campos:
        raise ValueError("Não sobraram colunas para compartilhar. Confira os campos e seus tipos.")
    # O índice e os atributos do DataFrame podem conter nomes e caminhos de origem.
    return pd.DataFrame(campos).reset_index(drop=True)


def salvar_copia(destino: str | Path, dados_preparados: pd.DataFrame) -> Path:
    """Grava só a tabela revisada, em uma nova pasta de trabalho com uma única aba."""
    destino = Path(destino)
    if destino.suffix.lower() != ".xlsx":
        raise ValueError("Use a extensão .xlsx para salvar a cópia.")
    if destino.exists():
        raise FileExistsError("Esse arquivo já existe. Escolha um nome novo para a cópia.")
    colunas = list(dados_preparados.columns)
    if not colunas or any(_restrita(str(nome), set()) for nome in colunas):
        raise ValueError("Confira novamente as colunas da cópia antes de salvar.")

    livro = Workbook()
    livro.properties.creator = "Task automation project"
    livro.properties.lastModifiedBy = None
    aba = livro.active
    aba.title = "Dados"
    aba.sheet_view.showGridLines = False
    aba.sheet_properties.tabColor = "008F5A"
    aba.freeze_panes = "A2"
    verde = PatternFill("solid", fgColor="006B45")
    suave = PatternFill("solid", fgColor="E8F5ED")
    titulo = Font(name="Calibri", bold=True, color="FFFFFF")
    aba.row_dimensions[1].height = 25

    def escrever(numero: int, valores) -> None:
        for indice, valor in enumerate(valores, 1):
            if pd.isna(valor):
                continue
            celula = aba.cell(numero, indice, valor)
            if isinstance(valor, str):
                # Nem cabeçalhos nem textos do usuário podem virar fórmulas.
                celula.data_type = "s"
            if numero == 1:
                celula.fill = verde
                celula.font = titulo
                aba.column_dimensions[get_column_letter(indice)].width = min(48, max(20, len(str(valor)) + 6))
            elif numero % 2 == 0:
                celula.fill = suave

    escrever(1, colunas)
    for numero, linha in enumerate(dados_preparados.itertuples(index=False, name=None), 2):
        escrever(numero, linha)
    aba.auto_filter.ref = f"A1:{get_column_letter(len(colunas))}{len(dados_preparados) + 1}"

    # Só cria o arquivo após montar o Excel. O modo exclusivo continua
    # protegendo o destino se outra pessoa o criar enquanto a cópia é montada.
    with BytesIO() as conteudo:
        livro.save(conteudo)
        with destino.open("xb") as arquivo:
            arquivo.write(conteudo.getbuffer())
    return destino
