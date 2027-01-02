"""Cria uma edição portátil do aplicativo no Windows, sem enviar dados.

Execute no ambiente de desenvolvimento com as dependências do app e o
PyInstaller 6 instalados. O usuário final precisa apenas extrair o ZIP.
"""
from __future__ import annotations

from datetime import datetime
from importlib import metadata
from importlib.util import find_spec
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from time import monotonic
from zipfile import ZIP_DEFLATED, ZipFile

if __package__:
    from .preparar_publicacao import RAIZ, arquivos_publicos
    from . import versao
else:
    from preparar_publicacao import RAIZ, arquivos_publicos
    import versao

NOME = "Task automation project"
DEPENDENCIAS = (
    "reportlab", "charset-normalizer", "customtkinter", "darkdetect", "packaging", "numpy", "pandas", "tzdata",
    "python-dateutil", "openpyxl", "et_xmlfile", "Pillow", "six", "pytz",
    "PyInstaller", "pyinstaller-hooks-contrib",
)


def incluir_licencas(pasta: Path) -> None:
    """Agrupa os avisos locais e conserva os textos originais dos fornecedores."""
    pasta.mkdir(exist_ok=True)
    python = Path(sys.base_prefix)
    avisos = [f"Python {sys.version.split()[0]}"]
    textos = [python / "LICENSE.txt", *sorted((python / "tcl").glob("*/license.terms"))]
    for arquivo in textos:
        if arquivo.is_file():
            nome = "Python" if arquivo.parent == python else arquivo.parent.name
            shutil.copyfile(arquivo, pasta / f"{nome}.txt")

    for nome in DEPENDENCIAS:
        try:
            pacote = metadata.distribution(nome)
        except metadata.PackageNotFoundError:
            continue  # Bibliotecas opcionais podem não estar no ambiente.
        avisos.append(f"{nome} {pacote.version}")
        partes = []
        for item in pacote.files or []:
            if not item.parts[0].endswith(".dist-info"):
                continue
            if not item.name.lower().startswith(("licen", "copying", "notice", "authors")):
                continue
            arquivo = Path(pacote.locate_file(item))
            if arquivo.is_file():
                partes.extend([str(item), arquivo.read_text(encoding="utf-8-sig")])
        if partes:
            (pasta / f"{nome}.txt").write_text("\n\n".join(partes), encoding="utf-8")
    (pasta / "AVISOS.txt").write_text(
        "Dependências e ferramentas disponíveis na geração desta edição.\n"
        "Os avisos de licença disponíveis localmente acompanham este arquivo.\n\n"
        + "\n".join(avisos), encoding="utf-8-sig"
    )


def compilar(temporario: Path, arquivos: list[Path]) -> Path:
    """O Python empacotado usa Aplicativo como base de __file__."""
    destino = temporario / "dist"
    ambiente = os.environ.copy()
    ambiente["PYINSTALLER_CONFIG_DIR"] = str(temporario / "cache")
    # Sem console, o Windows deixa sys.stderr vazio. O CustomTkinter tenta usar
    # esse destino para avisos sobre fontes. Evite falhas e logs com dados locais.
    sem_console = temporario / "sem_console.py"
    sem_console.write_text(
        "import os, sys\n"
        "if sys.stderr is None:\n    sys.stderr = open(os.devnull, 'w', encoding='utf-8')\n"
        "if sys.stdout is None:\n    sys.stdout = open(os.devnull, 'w', encoding='utf-8')\n",
        encoding="utf-8",
    )
    # O modo em pasta mantém as planilhas de saída acessíveis após fechar o app.
    comando = [
        sys.executable, "-m", "PyInstaller", "--onedir", "--windowed", "--noupx",
        "--name", NOME, "--contents-directory", "Aplicativo",
        "--distpath", str(destino), "--workpath", str(temporario / "b"),
        "--specpath", str(temporario), "--paths", str(RAIZ),
        "--runtime-hook", str(sem_console),
        "--icon", str(RAIZ / "recursos" / "aplicativo.ico"),
        "--collect-data", "customtkinter", "--collect-data", "tzdata",
        "--hidden-import", "openpyxl", "--hidden-import", "pandas", "--hidden-import", "sqlite3",
        "--log-level", "WARN",
    ]
    # Só entram os recursos que passaram pela revisão da versão pública.
    for arquivo in arquivos:
        if arquivo.parent == RAIZ / "recursos":
            comando.extend(["--add-data", f"{arquivo}:recursos"])
    # Metadados públicos do executável. A assinatura de editor é uma etapa separada.
    numero = (*versao.numero(versao.VERSAO), 0)
    campos = {"FileDescription":NOME, "ProductName":NOME, "OriginalFilename":NOME+".exe",
              "FileVersion":versao.VERSAO, "ProductVersion":versao.VERSAO,
              "CompanyName":"BernardoFerreiraBrito", "LegalCopyright":"Copyright (c) 2026 BernardoFerreiraBrito"}
    itens = ",".join(f"StringStruct({chave!r}, {valor!r})" for chave,valor in campos.items())
    recurso = temporario / "versao.txt"
    recurso.write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={numero!r},prodvers={numero!r},"
                       f"mask=63,flags=0,OS=262148,fileType=1,subtype=0,date=(0,0)),"
                       f"kids=[StringFileInfo([StringTable('041604B0',[{itens}])]),"
                       f"VarFileInfo([VarStruct('Translation',[1046,1200])])])",encoding="utf-8")
    comando.extend(["--version-file",str(recurso)])
    comando.append(str(RAIZ / "app.py"))
    subprocess.run(comando, check=True, env=ambiente)
    return destino / NOME


def gerar() -> Path:
    """Prepara uma nova cópia. Não substitui pacotes nem lê dados anteriores."""
    if sys.platform != "win32":
        raise ValueError("Para gerar o executável do Windows, use o Windows.")
    if find_spec("PyInstaller") is None:
        raise ValueError("Instale PyInstaller 6 no interpretador que executa este script.")
    # O mesmo controle vale no computador de desenvolvimento e no GitHub.
    for teste in ("verificar_hibrido.py","verificar_treino.py"):
        subprocess.run([sys.executable, "-X", "utf8", str(RAIZ / "scripts" / teste)],
                       check=True, cwd=RAIZ)
    arquivos = arquivos_publicos()
    local = RAIZ / "local"
    local.mkdir(exist_ok=True)
    # Caminhos curtos ajudam com os limites de tamanho do Windows.
    opcoes = (local, Path(gettempdir()), Path.cwd())
    base = min((p for p in opcoes if os.access(p, os.W_OK)), key=lambda p: len(str(p)))
    with TemporaryDirectory(prefix="tap", dir=base) as pasta:
        temporario = Path(pasta)
        produto = compilar(temporario, arquivos)
        interno = produto / "Aplicativo"
        for nome in ("dados/entrada", "dados/saida"):
            (interno / nome).mkdir(parents=True, exist_ok=True)
        incluir_licencas(interno / "licencas")
        pasta_codigo = RAIZ if (RAIZ / "LICENSE").is_file() else RAIZ.parent
        shutil.copyfile(pasta_codigo / "LICENSE", produto / "LICENSE")
        versao.identificar(produto)

        if not (produto / f"{NOME}.exe").is_file() or not (interno / "recursos/marca.png").is_file():
            raise ValueError("O executável ou os ícones não foram incluídos.")
        shutil.copyfile(RAIZ / "LEIA_PRIMEIRO.txt", produto / "LEIA_PRIMEIRO.txt")
        shutil.copyfile(RAIZ / "README.md", interno / "README.md")
        (interno / "docs").mkdir(exist_ok=True)
        shutil.copyfile(RAIZ / "docs/visao.svg", interno / "docs/visao.svg")
        # Preserva as pastas vazias necessárias para as primeiras exportações.
        nome_zip = f"{versao.PACOTE[:-4]}_{datetime.now():%Y%m%d_%H%M%S_%f}.zip"
        zip_temporario = temporario / nome_zip
        with ZipFile(zip_temporario, "x", compression=ZIP_DEFLATED) as saida:
            for item in sorted(produto.rglob("*")):
                if item.name != ".DS_Store":
                    saida.write(item, item.relative_to(produto).as_posix())
        with ZipFile(zip_temporario) as pacote:
            if pacote.testzip() is not None:
                raise ValueError("O ZIP não passou na verificação de integridade.")
        destino = local / nome_zip
        with zip_temporario.open("rb") as origem, destino.open("xb") as novo:
            shutil.copyfileobj(origem, novo)
        return destino


if __name__ == "__main__":
    inicio = monotonic()
    try:
        resultado = gerar()
    except (OSError, ValueError, subprocess.CalledProcessError) as erro:
        raise SystemExit(f"Não foi possível preparar a edição portátil. {erro}") from erro
    print(f"Edição portátil criada em {monotonic() - inicio:.1f} segundos.")
    print(resultado)
    print("Extraia o ZIP inteiro e abra Task automation project.exe.")
