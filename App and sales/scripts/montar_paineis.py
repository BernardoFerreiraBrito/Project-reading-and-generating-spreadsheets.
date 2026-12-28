"""Cria uma versão local de um painel ou dos três projetos do Power BI."""

from pathlib import Path
import shutil
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


# False mostra o CPF mascarado. True oculta também os dígitos do meio.
# O ajuste vale para a próxima cópia de Pessoas e preserva o modelo original.
OCULTAR_CPF = False

RAIZ = Path(__file__).resolve().parents[1]

# Nome do projeto, sem acentos, e nome do arquivo exportado pelo aplicativo.
PAINEIS = {
    "Vendas": "dados_limpos.xlsx",
    "Pessoas": "pessoas_limpos.xlsx",
    "Generico": "generico_limpos.xlsx",
}


def substituir(arquivo: Path, marcador: str, valor: str) -> None:
    """Altera somente a cópia e avisa se ela não tiver o marcador esperado."""
    texto = arquivo.read_text(encoding="utf-8-sig")
    if marcador not in texto:
        raise ValueError(f"Confira o modelo de {arquivo.name}. Falta o trecho {marcador!r}.")
    arquivo.write_text(texto.replace(marcador, valor), encoding="utf-8")


def _modelo(nome: str) -> Path:
    """Verifica a presença do projeto, do relatório e do modelo de dados."""
    if nome not in PAINEIS:
        raise ValueError("Escolha o relatório Vendas, Pessoas ou Genérico.")
    modelo = RAIZ / "modelos" / nome.lower()
    relatorio = modelo / f"{nome}.Report"
    dados = modelo / f"{nome}.SemanticModel"
    tabela = "Dados" if nome == "Generico" else nome
    obrigatorios = [
        modelo / f"{nome}.pbip",
        relatorio / "definition.pbir",
        relatorio / "definition" / "report.json",
        dados / "definition.pbism",
        dados / "definition" / "model.tmdl",
        dados / "definition" / "expressions.tmdl",
        dados / "definition" / "tables" / f"{tabela}.tmdl",
    ]
    for arquivo in obrigatorios:
        if not arquivo.is_file():
            raise ValueError(f"Falta o arquivo {arquivo}. Extraia o projeto completo.")
    return modelo


def _copiar_painel(
    versao: Path, modelo: Path, nome: str, base: Path, ocultar_cpf: bool
) -> Path:
    """Aponta a cópia para o Excel correto sem modificar o modelo ou a planilha."""
    copia = versao / nome.lower()
    shutil.copytree(
        modelo, copia, ignore=shutil.ignore_patterns(".pbi", "*.abf", "*.pbix")
    )
    definicao = copia / f"{nome}.SemanticModel" / "definition"
    # Em Power Query, a sequência #( inicia um código especial dentro de um texto.
    caminho = str(base).replace("#(", "#(#)(").replace('"', '""')
    substituir(definicao / "expressions.tmdl", "__PLANILHA__", caminho)

    if nome == "Pessoas" and ocultar_cpf:
        substituir(
            definicao / "tables" / "Pessoas.tmdl",
            "OcultarCPF = false",
            "OcultarCPF = true",
        )
    return copia / f"{nome}.pbip"


def preparar_painel(versao: Path, nome: str, arquivo_excel: str) -> None:
    """Prepara o painel padrão, mesmo que os dados só sejam exportados depois."""
    modelo = _modelo(nome)
    base = RAIZ / "dados" / "saida" / arquivo_excel
    if not base.is_file():
        print(f"Aviso! Exporte a planilha para {base} antes de atualizar o painel.")
    _copiar_painel(versao, modelo, nome, base, OCULTAR_CPF)


def _nova_versao() -> Path:
    """Reserva uma pasta local sem substituir edições anteriores."""
    local = RAIZ / "local"
    local.mkdir(exist_ok=True)
    # A criação exclusiva reserva o número sem renomear uma pasta em uso pelo Windows.
    numero = 1
    while True:
        versao = local / f"v{numero}"
        try:
            versao.mkdir()
            return versao
        except FileExistsError:
            numero += 1


def gerar_relatorio(tipo: str, planilha: Path, ocultar_cpf: bool = False) -> Path:
    """Gera só o PBIP escolhido no aplicativo, ligado ao Excel realmente exportado."""
    nome = "Generico" if tipo == "Genérico" else tipo
    modelo = _modelo(nome)
    base = Path(planilha).resolve()
    if base.suffix.lower() != ".xlsx":
        raise ValueError("Exporte os dados como planilha Excel (.xlsx) antes de gerar o painel.")
    if not base.is_file():
        raise ValueError(f"A planilha {base} não foi encontrada. Exporte os dados novamente.")

    # Um XLSX é um ZIP. Basta conferir os nomes das abas, sem carregar as células.
    try:
        with ZipFile(base) as livro:
            estrutura = ElementTree.fromstring(livro.read("xl/workbook.xml"))
    except (BadZipFile, KeyError, ElementTree.ParseError, RuntimeError) as erro:
        raise ValueError("O arquivo não é um Excel legível. Exporte os dados novamente.") from erro
    except OSError as erro:
        raise ValueError(f"Não consegui ler {base}. Confira se o arquivo está acessível.") from erro
    if not any(aba.get("name") == "Dados limpos" for aba in estrutura.iterfind(".//{*}sheet")):
        raise ValueError("Falta a aba Dados limpos. Use o Excel exportado pelo aplicativo.")

    try:
        return _copiar_painel(_nova_versao(), modelo, nome, base, ocultar_cpf)
    except OSError as erro:
        raise ValueError(f"Não consegui criar o painel em {RAIZ / 'local'}. {erro}") from erro


def montar() -> Path:
    """Devolve a pasta da versão nova com todos os projetos padrão."""
    versao = _nova_versao()
    try:
        for nome, arquivo_excel in PAINEIS.items():
            preparar_painel(versao, nome, arquivo_excel)
    except (OSError, ValueError) as erro:
        raise ValueError(f"A pasta {versao} está incompleta. Confira o erro e gere uma nova versão. {erro}") from erro
    return versao


if __name__ == "__main__":
    try:
        pasta = montar()
    except (OSError, ValueError) as erro:
        raise SystemExit(f"Não consegui criar os painéis. {erro}") from erro

    print("Abra cada projeto no Power BI Desktop e clique em Atualizar.")
    print("Use Salvar como e escolha o formato PBIX na pasta relatorios_power_bi.")
    for nome in PAINEIS:
        print(pasta / nome.lower() / f"{nome}.pbip", "->", f"Relatorio_{nome}.pbix")
