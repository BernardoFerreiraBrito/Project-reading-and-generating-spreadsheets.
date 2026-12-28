"""Monta um ZIP para revisão local. Este script não envia nada ao GitHub."""
from datetime import datetime
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile


RAIZ = Path(__file__).resolve().parents[1]
ICONES = {
    "recursos/marca.png", "recursos/arquivos.png", "recursos/linhas.png",
    "recursos/colunas.png", "recursos/alertas.png", "recursos/importar.png",
    "recursos/aplicativo.ico", "docs/interface.png",
}
# Lista limitada aos arquivos públicos. As entradas, saídas e o cache ficam de fora.
INCLUIR = (
    "app.py", "README.md", "requirements.txt", "CONTRIBUTING.md", "ETAPA_*.md",
    ".gitignore", ".github/ISSUE_TEMPLATE/*.yml", ".github/PULL_REQUEST_TEMPLATE.md",
    ".vscode/settings.json", "scripts/*.py", "docs/*.md", "docs/power_bi/*.md",
    "docs/paineis.svg", "dados/entrada/README.md", "dados/saida/README.md",
    "relatorios_power_bi/README.md",
)
FORMATOS = {".json", ".tmdl", ".pbip", ".pbism", ".pbir", ".png"}
CAMINHO_PESSOAL = re.compile(r"(?:[a-z]:[\\/]+(?:users|usuários)[\\/]+|/(?:home|users)/)", re.I)


def arquivos_publicos() -> list[Path]:
    """Recusa modelos que ainda apontam para uma planilha local."""
    selecionados = {p for padrao in INCLUIR for p in RAIZ.glob(padrao)}
    for nome in ICONES:
        if not (RAIZ / nome).is_file():
            raise ValueError(f"Falta o recurso visual {nome}.")
        selecionados.add(RAIZ / nome)
    for nome in ("Vendas", "Pessoas", "Generico"):
        modelo = RAIZ / "modelos" / nome.lower()
        consulta = modelo / f"{nome}.SemanticModel/definition/expressions.tmdl"
        if not (modelo / f"{nome}.pbip").is_file():
            raise ValueError(f"Falta o projeto {nome}.")
        if 'File.Contents("__PLANILHA__")' not in consulta.read_text(encoding="utf-8-sig"):
            raise ValueError(f"Revise o caminho de origem do modelo {nome}.")
        if len(list(modelo.glob("*.Report/definition/pages/*/page.json"))) != 2:
            raise ValueError(f"Confira as duas páginas do painel {nome}.")
        for arquivo in modelo.rglob("*"):
            if not arquivo.is_file() or ".pbi" in arquivo.parts:
                continue
            if arquivo.suffix in FORMATOS or arquivo.name == ".platform":
                selecionados.add(arquivo)

    for arquivo in selecionados:
        if not arquivo.resolve().is_relative_to(RAIZ) or arquivo.is_symlink():
            raise ValueError(f"Revise o destino do atalho {arquivo.name}.")
        if arquivo.relative_to(RAIZ).as_posix() in ICONES:
            continue
        if arquivo.suffix == ".png":
            if arquivo.name not in {"painel.png", "detalhes.png"}:
                raise ValueError(f"Revise a imagem adicional {arquivo.name}.")
            continue
        texto = arquivo.read_text(encoding="utf-8-sig")
        if CAMINHO_PESSOAL.search(texto):
            raise ValueError(f"Confira o caminho pessoal em {arquivo.relative_to(RAIZ)}.")
        if arquivo.suffix in {".json", ".pbip", ".pbism", ".pbir"} or arquivo.name == ".platform":
            json.loads(texto)

    return sorted(selecionados)


def empacotar() -> Path:
    """Usa uma nova pasta compactada para preservar os pacotes anteriores."""
    arquivos = arquivos_publicos()
    destino = RAIZ / "local"
    destino.mkdir(exist_ok=True)
    momento = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    pacote = destino / f"Task_automation_project_GitHub_{momento}.zip"
    with ZipFile(pacote, "x", compression=ZIP_DEFLATED) as zip_saida:
        for arquivo in arquivos:
            zip_saida.write(arquivo, "planilhas_estudo/" + arquivo.relative_to(RAIZ).as_posix())
    with ZipFile(pacote) as zip_entrada:
        if zip_entrada.testzip() is not None:
            raise ValueError("Não foi possível ler todos os arquivos do pacote.")
    return pacote


if __name__ == "__main__":
    try:
        arquivo = empacotar()
    except (OSError, ValueError) as erro:
        raise SystemExit(f"Não consegui preparar o pacote. {erro}") from erro
    print("Pacote criado. Extraia e revise os arquivos antes de publicá-los.")
    print(arquivo)
