"""Gera código, portátil e material da Release em pastas separadas. Não publica nada."""
from datetime import datetime
from pathlib import Path
import hashlib
import shutil
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import preparar_publicacao, gerar_portatil, versao


def organizar(pasta, codigo, portatil):
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    publicacao = pasta / "Release"
    publicacao.mkdir(exist_ok=False)
    repositorio = pasta / "Repositorio"
    repositorio.mkdir(exist_ok=False)
    fonte = pasta / "Codigo_para_GitHub.zip"
    pacote = publicacao / versao.PACOTE
    if fonte.resolve() != Path(codigo).resolve():
        shutil.copyfile(codigo, fonte)
    shutil.copyfile(portatil, pacote)
    if versao.comparar(pacote)[0] != versao.VERSAO:
        raise ValueError("O número da edição do executável diverge do código.")
    for arquivo in (fonte,pacote):
        with ZipFile(arquivo) as z:
            if z.testzip() or len(set(z.namelist())) != len(z.namelist()):
                raise ValueError("Revise o conteúdo dos arquivos ZIP.")
            for nome in z.namelist():
                if (nome.lower().endswith((".db",".tap",".tapbak",".sqlite",".sqlite3",".xlsx",".csv",".env",".html"))
                        or ".." in Path(nome).parts or Path(nome).is_absolute()):
                    raise ValueError("O pacote contém dados ou caminhos inesperados.")
            if arquivo == fonte:
                obrigatorios={"README.md","PUBLICACAO.md","CHANGELOG.md","SECURITY.md","Aplicativo/app.py"}
                if not obrigatorios.issubset(z.namelist()):
                    raise ValueError("Faltam arquivos do repositório.")
                z.extractall(repositorio)
    with pacote.open("rb") as entrada:
        soma = hashlib.file_digest(entrada, "sha256").hexdigest()
    assinatura = publicacao / "SHA256.txt"
    assinatura.write_text(f"{soma}  {pacote.name}\n",encoding="utf8")
    guia = pasta / "COMO_PUBLICAR.md"
    shutil.copyfile(repositorio/"PUBLICACAO.md", guia)
    # O kit reúne os dois ZIPs e o guia, sem duplicar os fontes extraídos.
    with ZipFile(pasta/"Kit_para_publicacao.zip","x") as kit:
        for item in (guia,fonte,pacote,assinatura):
            kit.write(item, item.relative_to(pasta).as_posix())
    return pasta


def gerar():
    destino = preparar_publicacao.RAIZ/"local"/f"Entrega_{versao.VERSAO}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    return organizar(destino, preparar_publicacao.gerar(), gerar_portatil.gerar())


if __name__=="__main__":
    print("Pasta pronta para revisar",gerar())
