"""Identifica a edição portátil e compara localmente um ZIP escolhido pela pessoa."""
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

# Este arquivo aciona a validação do pacote no GitHub, inclusive dos exemplos sem janela.
if __package__:
    from . import modelo_geral
else:
    import modelo_geral

VERSAO = "0.7.1"
PRODUTO = "Task automation project"
SISTEMA = "Windows x64"
MANIFESTO = "Aplicativo/versao.json"
PACOTE = f"Task-automation-project-{VERSAO}-Windows-x64.zip"
SAIDA = Path.home() / PRODUTO / "Exportacoes"


def pasta_inicial(pasta):
    """A janela Salvar continua disponível mesmo se a pasta sugerida for restrita."""
    try:
        pasta.mkdir(parents=True, exist_ok=True)
    except OSError:
        return {}
    return {"initialdir": str(pasta)}


def identificar(produto):
    """Usado apenas na montagem da versão portátil."""
    arquivo = Path(produto) / MANIFESTO
    dados = dict(produto=PRODUTO, versao=VERSAO, sistema=SISTEMA,
                 modelo_geral=modelo_geral.conferir_pacote(arquivo.parent))
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def numero(versao):
    # Comparar como números evita interpretar 0.10 como uma versão menor que 0.9.
    if not isinstance(versao, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", versao):
        raise ValueError("A versão informada no ZIP é inválida.")
    return tuple(int(parte) for parte in versao.split("."))


def comparar(caminho):
    """Só lê o pequeno manifesto. Nunca extrai, instala ou executa um arquivo."""
    try:
        with ZipFile(caminho) as arquivo:
            nomes = arquivo.namelist()
            if nomes.count(MANIFESTO) != 1 or nomes.count(PRODUTO + ".exe") != 1:
                raise ValueError("Escolha o ZIP portátil para Windows desta série de versões. "
                                 "Pacotes antigos sem identificação e arquivos de código não servem aqui.")
            info = arquivo.getinfo(MANIFESTO)
            if info.file_size > 2048 or info.compress_size > 8192:
                raise ValueError("A identificação da versão tem tamanho inesperado.")
            dados = json.loads(arquivo.read(info))
    except (BadZipFile, RuntimeError, UnicodeError, json.JSONDecodeError, OSError, EOFError, RecursionError):
        raise ValueError("Não consegui ler o ZIP. Confira o download e tente novamente.") from None
    if not isinstance(dados, dict) or dados.get("produto") != PRODUTO or dados.get("sistema") != SISTEMA:
        raise ValueError("Escolha a edição de Task automation project para Windows x64.")
    outra = dados.get("versao")
    if numero(outra) > numero(VERSAO):
        return outra, "O ZIP informa uma versão mais nova. Siga os passos abaixo."
    if outra == VERSAO:
        return outra, "É a mesma edição que você está usando."
    return outra, "O ZIP é de uma versão anterior. Mantenha a edição atual."


def abrir(pai):
    """Exibe a versão, autoria e opções de atualização."""
    from tkinter import filedialog, messagebox
    import customtkinter as ctk
    from scripts import visual as ui

    janela = ui.nova_janela(pai, "Atualizações", 610, 552)
    ui.texto(janela, "Atualizações", 22, negrito=True).pack(anchor="w", padx=24, pady=(18, 4))
    ui.texto(janela, f"Versão {VERSAO}    ·    {SISTEMA}    ·    Atualização opcional",
             14, ui.VERDE, True).pack(anchor="w", padx=24, pady=(0, 12))
    rodape = ctk.CTkFrame(janela, fg_color="transparent")
    rodape.pack(fill="x", side="bottom", padx=22, pady=14)
    informacao = ctk.CTkScrollableFrame(janela, fg_color=ui.PAINEL, corner_radius=12)
    informacao.pack(fill="both", expand=True, padx=20)
    ui.texto(informacao, modelo_geral.titulo(), 14, ui.CIANO, True).pack(anchor="w",padx=14,pady=(12,5))
    ui.texto(informacao, "O modelo geral vem com a edição do aplicativo. Os formatos ensinados ficam "
             "nesta conta do Windows e continuam disponíveis após atualizar no mesmo computador. "
             "A análise funciona offline.",13,justify="left",wraplength=ui.tamanho_px(488)).pack(
             anchor="w",padx=14,pady=(0,6))
    from scripts.atualizar import controles
    controles(pai, janela, informacao)
    ui.texto(informacao, "Projeto de BernardoFerreiraBrito   ·   Licença MIT", 13, ui.CIANO, True).pack(
        anchor="w", padx=14, pady=8)
    passos = [
        ("1    Obtenha o ZIP portátil", "Quando houver uma nova versão, procure o pacote Windows x64 em Releases no GitHub do projeto. Baixe apenas de uma origem de confiança."),
        ("2    Confira a versão", "Use Comparar ZIP para ler a versão declarada no arquivo. A comparação é local e não verifica a autoria nem instala programas."),
        ("3    Abra em outra pasta", "No Windows, clique com o botão direito no ZIP e escolha Extrair Tudo. Use uma pasta nova e abra Task automation project.exe. Mantenha a edição anterior até testar."),
        ("4    Confira seus arquivos", "Feche versões antigas. Antes de trocar de edição, verifique uma cópia protegida em F8. Use a mesma conta do Windows neste computador."),
        ("Pasta sugerida para novas exportações", str(SAIDA)),
    ]
    for titulo, descricao in passos:
        ui.texto(informacao, titulo, 14, ui.CIANO, True).pack(anchor="w", padx=14, pady=(12, 3))
        ui.texto(informacao, descricao, 13, justify="left", wraplength=ui.tamanho_px(502)).pack(
            anchor="w", padx=14, pady=(0, 8))

    def selecionar():
        caminho = filedialog.askopenfilename(parent=janela, title="Escolha o arquivo ZIP portátil",
                                              filetypes=[("Edição portátil", "*.zip")])
        if not caminho:
            return
        try:
            outra, aviso = comparar(caminho)
        except ValueError as erro:
            messagebox.showerror("Confira o arquivo", str(erro), parent=janela)
            return
        messagebox.showinfo("Comparação de versões",
                            f"Em uso     {VERSAO}\nNo ZIP     {outra}\n\n{aviso}\n\n"
                            "A comparação não confirma a origem ou a integridade do pacote.", parent=janela)

    ui.botao(rodape, text="Comparar ZIP", command=selecionar, principal=True, height=36).pack(side="left")
    ui.botao(rodape, text="Ler instruções", command=lambda: messagebox.showinfo(
        "Como atualizar", "\n\n".join(f"{t}\n{d}" for t, d in passos), parent=janela),
        height=36).pack(side="left", padx=10)
    ui.botao(rodape, text="Fechar", command=janela.destroy, width=96, height=36).pack(side="right")
    return janela
