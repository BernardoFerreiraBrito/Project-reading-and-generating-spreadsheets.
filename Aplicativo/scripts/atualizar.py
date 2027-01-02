"""Atualização opcional pela Release pública. Nunca envia a planilha ou abre um executável."""
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
import hashlib
import json
import os
import re
from queue import SimpleQueue, Empty
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit
from urllib.error import HTTPError
from scripts import versao

REPO = "BernardoFerreiraBrito/Project-reading-and-generating-spreadsheets."
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RAIZ = Path(os.getenv("LOCALAPPDATA") or Path.home()) / versao.PRODUTO / "atualizacoes"
LIMITE = 160 * 1024 * 1024


class Redirecionar(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        partes = urlsplit(newurl)
        if partes.scheme != "https" or partes.netloc not in {
                "github.com", "api.github.com", "release-assets.githubusercontent.com",
                "objects.githubusercontent.com"}:
            raise ValueError("Destino inesperado ao consultar o GitHub.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def obter(url):
    # Rotas públicas fixas. Não usamos cookies, tokens, arquivos ou parâmetros do usuário.
    consulta = Request(url, headers={"User-Agent":"TaskAutomation-Windows"})
    return build_opener(Redirecionar()).open(consulta, timeout=18)


def verificar(info):
    if info.get("draft") or info.get("prerelease"):
        return None
    tag = info["tag_name"]
    nova = tag.removeprefix("v")
    if versao.numero(nova) <= versao.numero(versao.VERSAO):
        return None
    nome = f"Task-automation-project-{nova}-Windows-x64.zip"
    url = f"https://github.com/{REPO}/releases/download/{tag}/{nome}"
    opcoes = [a for a in info["assets"] if a["name"] == nome and a["browser_download_url"] == url]
    if len(opcoes) != 1:
        raise ValueError("A edição nova ainda não tem o pacote esperado para Windows x64.")
    item = opcoes[0]
    resumo = item.get("digest") or ""
    if not re.fullmatch("sha256:[0-9a-f]{64}", resumo) or not 0 < item["size"] <= LIMITE:
        raise ValueError("O GitHub não confirmou o tamanho ou o SHA-256 do pacote.")
    return nova, url, item["size"], resumo[7:]


def conferir_modelo(zipado, nova):
    """Confira o recurso declarado pela nova edição antes de criar a pasta."""
    if versao.numero(nova) < (0,7,0):
        return
    try:
        dados=json.loads(zipado.read(versao.MANIFESTO))["modelo_geral"]
        caminho="Aplicativo/"+versao.modelo_geral.ARQUIVO
        info=zipado.getinfo(caminho)
        if dados["arquivo"]!=versao.modelo_geral.ARQUIVO or info.file_size>262144:
            raise ValueError
        bruto=zipado.read(info)
        if hashlib.sha256(bruto).hexdigest()!=dados["sha256"]:
            raise ValueError
        declarado=versao.numero(dados["versao"])
        if declarado!=versao.numero(json.loads(bruto)["versao"]):
            raise ValueError
    except (KeyError,TypeError,ValueError,RecursionError):
        raise ValueError("O modelo geral está ausente ou incompleto. A instalação anterior foi preservada.") from None


def instalar(arquivo, nova, pasta):
    """Confere todos os caminhos antes de extrair em uma pasta separada."""
    if versao.comparar(arquivo)[0] != nova:
        raise ValueError("O pacote não corresponde à versão divulgada.")
    with ZipFile(arquivo) as zipado:
        itens = zipado.infolist()
        if len(itens) > 9000 or sum(i.file_size for i in itens) > 600*1024*1024:
            raise ValueError("Tamanho inesperado de instalação.")
        vistos = set()
        for item in itens:
            nome = item.filename.rstrip("/")
            caminho = PureWindowsPath(nome)
            if (not nome or caminho.anchor or ":" in nome or "\\" in nome or
                    (item.external_attr >> 16) & 0o170000 == 0o120000 or
                    any(c in ("", ".", "..") or c.endswith((" ", ".")) or PureWindowsPath(c).is_reserved()
                        for c in nome.split("/")) or nome.casefold() in vistos):
                raise ValueError("A atualização contém um caminho inválido.")
            vistos.add(nome.casefold())
        conferir_modelo(zipado,nova)
        pasta.mkdir(exist_ok=False)
        zipado.extractall(pasta)


def buscar():
    try:
        with obter(API) as r:
            info = json.loads(r.read(1_000_000))
    except HTTPError as erro:
        if erro.code == 404:
            return "Ainda não há uma versão estável disponível para este repositório."
        raise
    vers = verificar(info)
    if not vers:
        return "Você já está com a edição atual ou uma mais recente."
    nova, url, tamanho, digest = vers
    RAIZ.mkdir(exist_ok=True, parents=True)
    alvo = RAIZ / nova
    if not alvo.exists():
        # Nada substitui a versão aberta. O usuário pode testar antes de trocar o atalho.
        with TemporaryDirectory(dir=RAIZ) as temp:
            arquivo = Path(temp) / "edicao.zip"
            soma = hashlib.sha256()
            with obter(url) as r, arquivo.open("xb") as f:
                while bloco := r.read(1024 * 512):
                    if f.tell() + len(bloco) > tamanho:
                        raise ValueError("Pacote maior que o anunciado.")
                    f.write(bloco)
                    soma.update(bloco)
            if arquivo.stat().st_size != tamanho or soma.hexdigest() != digest:
                raise ValueError("Download incompleto ou diferente do anunciado. Edição atual preservada.")
            novo = Path(temp) / "app"
            instalar(arquivo, nova, novo)
            novo.rename(alvo)
        return f"Versão {nova} instalada em outra pasta. Feche a edição atual e abra a nova em\n{alvo}"
    return f"Já existe uma pasta para {nova}. Confira a instalação em\n{alvo}"


def automatico():
    return (RAIZ/"automatico").is_file()


def configurar(usar):
    if usar:
        RAIZ.mkdir(exist_ok=True, parents=True)
        (RAIZ/"automatico").write_text("1", encoding="ascii")
    else:
        (RAIZ/"automatico").unlink(missing_ok=True)


def iniciar(app, manual=False):
    from tkinter import messagebox
    if getattr(app, "buscando_versao", False) or not (manual or automatico()):
        return
    app.buscando_versao = True
    fila = SimpleQueue()

    def trabalho():
        try:
            resultado = buscar()
        except Exception:
            resultado = "Não foi possível obter uma atualização verificada. Confira a conexão e a Release em F6. A edição atual foi mantida."
        fila.put(resultado)

    def receber():
        try:
            resposta = fila.get_nowait()
        except Empty:
            app.after(400, receber)
            return
        app.buscando_versao = False
        app.status_versao = resposta
        if manual or resposta.startswith("Versão "):
            messagebox.showinfo("Atualizações", resposta, parent=app.grab_current() or app)
    Thread(target=trabalho, daemon=True).start()
    app.after(400, receber)


def controles(app, janela, quadro):
    from scripts import visual as ui
    from tkinter import BooleanVar, messagebox
    var = BooleanVar(janela, automatico())

    def trocar():
        try:
            configurar(var.get())
        except OSError:
            var.set(automatico())
            messagebox.showwarning("Atualizações", "Confira a permissão para salvar a preferência.", parent=janela)

    ui.texto(quadro, "Atualização opcional pelo GitHub", 14, ui.CIANO, True).pack(anchor="w", padx=14, pady=8)
    ui.texto(quadro, "Usa internet para consultar versões públicas, baixar e instalar o ZIP em uma pasta nova "
        "após conferir o SHA-256 fornecido pelo GitHub. Não envia suas planilhas. "
        "Abra a nova versão manualmente. O aplicativo atual será preservado.", 13,
        justify="left", wraplength=ui.tamanho_px(488)).pack(anchor="w", padx=14, pady=4)
    ui.caixa(quadro, text="Verificar e instalar ao iniciar o aplicativo", variable=var,
             command=trocar).pack(anchor="w", padx=14, pady=6)
    def conferir():
        if not getattr(app, "buscando_versao", False):
            iniciar(app, True)
            status.configure(text="Consultando o GitHub…")
            acompanhar()

    def acompanhar():
        if app.buscando_versao:
            janela.after(500, acompanhar)
        else:
            status.configure(text=app.status_versao)
    ui.botao(quadro, text="Buscar e instalar agora", command=conferir).pack(anchor="w", padx=14, pady=6)
    status = ui.texto(quadro, getattr(app, "status_versao", ""), 12, ui.SUAVE,
                      wraplength=ui.tamanho_px(480), justify="left")
    status.pack(anchor="w", padx=14)
