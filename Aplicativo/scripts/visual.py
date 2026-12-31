"""Cores, tipos de letra e componentes comuns do Task automation project."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

NOME = "Task automation project"
RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
# Cada linha segue a mesma ordem de uso, do fundo ao texto dos avisos.
# Os tons de destaque são mais escuros sobre o fundo claro para manter a leitura.
PALETAS = {
    "Escuro": (
        "#090D1B", "#11182C", "#1B2540", "#334565", "#F5F8FF", "#B9C7DE",
        "#28E3EB", "#43E3B3", "#C3A9FF", "#FFB260", "#042331", "#153743",
        "#103332", "#292446", "#463872", "#151F38", "#FFCD97", "#28445D",
    ),
    "Claro": (
        "#EFF4FA", "#FFFFFF", "#E5ECF6", "#B7C7DC", "#102240", "#405472",
        "#006974", "#00674D", "#5A399D", "#97400B", "#FFFFFF", "#D8F4F6",
        "#D7F5EA", "#EEE7FF", "#E2D8FC", "#F1F5FC", "#8C3100", "#C6DBEE",
    ),
    # A distinção entre acerto e alerta combina texto, azul e âmbar.
    "Daltonismo escuro": (
        "#081526", "#10243B", "#1A304D", "#728BA8", "#FFFFFF", "#D3DEEF",
        "#91CEFF", "#ADDFFF", "#E6D8FF", "#FFCD64", "#07172B", "#183859",
        "#163755", "#332B53", "#464271", "#172F48", "#FFE18A", "#344A65",
    ),
    "Daltonismo claro": (
        "#F3F6FC", "#FFFFFF", "#E9EFF9", "#718098", "#111D33", "#344763",
        "#124C86", "#103968", "#4D368B", "#743D00", "#FFFFFF", "#D8ECFF",
        "#DBEDFF", "#EEE8FF", "#D9CDF9", "#EEF4FA", "#653100", "#C7DBF0",
    ),
    "Alto contraste": (
        "#000000", "#000000", "#101010", "#A5A5A5", "#FFFFFF", "#FFFFFF",
        "#00FFFF", "#6BFF9C", "#F1C9FF", "#FFD956", "#000000", "#003444",
        "#052C20", "#240D37", "#47255B", "#191919", "#FFF273", "#383838",
    ),
}
TAMANHOS = (100, 115, 130)


def escolher(tema="Escuro", tamanho=100):
    """A janela inteira usa as mesmas cores, inclusive a tabela e os diálogos."""
    global TEMA, TAMANHO, FUNDO, PAINEL, CAMPO, BORDA, TEXTO, SUAVE, CIANO, VERDE
    global LILAS, LARANJA, TINTA, ATIVO, SUCESSO, NOTA, ABA, PAR, ALERTA, HOVER
    TEMA, TAMANHO = tema, tamanho
    (FUNDO, PAINEL, CAMPO, BORDA, TEXTO, SUAVE, CIANO, VERDE, LILAS, LARANJA,
     TINTA, ATIVO, SUCESSO, NOTA, ABA, PAR, ALERTA, HOVER) = PALETAS[tema]
    ctk.set_appearance_mode("light" if tema in ("Claro", "Daltonismo claro") else "dark")


escolher()


def tamanho_px(base):
    return round(base * TAMANHO / 100)


def fonte(tamanho=13, negrito=False):
    return ctk.CTkFont(family="Segoe UI", size=tamanho_px(tamanho), weight="bold" if negrito else "normal")


def icone(pai, nome, fundo=None):
    """Os desenhos já vêm no pacote e o Tk lê PNG sem precisar de Pillow."""
    imagem = tk.PhotoImage(master=pai, file=str(RECURSOS / f"{nome}.png"))
    escala = pai._get_widget_scaling()
    if escala >= 1.75:
        imagem = imagem.zoom(2)
    rotulo = tk.Label(pai, image=imagem, background=fundo or PAINEL, bd=0, padx=0, pady=0)
    rotulo.imagem = imagem  # Mantém a imagem em memória enquanto o rótulo existir.
    return rotulo


def painel(pai, **opcoes):
    return ctk.CTkFrame(pai, fg_color=PAINEL, border_width=1, border_color=BORDA,
                        corner_radius=14, **opcoes)


def texto(pai, titulo="", tamanho=13, cor=None, negrito=False, **opcoes):
    return ctk.CTkLabel(pai, text=titulo, font=fonte(tamanho, negrito),
                        text_color=cor or TEXTO, height=tamanho_px(tamanho) + 5, **opcoes)


def menu(pai, width=120, height=33, **opcoes):
    """Largura fixa para um nome de arquivo comprido não empurrar a prévia."""
    return ctk.CTkOptionMenu(
        pai, width=width, height=max(height, tamanho_px(22)), dynamic_resizing=False, corner_radius=8,
        font=fonte(), dropdown_font=fonte(), fg_color=CAMPO, button_color=BORDA,
        text_color=TEXTO, text_color_disabled=SUAVE, button_hover_color=HOVER,
        dropdown_fg_color=CAMPO, dropdown_hover_color=HOVER, dropdown_text_color=TEXTO,
        **opcoes,
    )


def entrada(pai, **opcoes):
    return ctk.CTkEntry(pai, height=33, fg_color=CAMPO, border_width=1, border_color=BORDA,
                        text_color=TEXTO, placeholder_text_color=SUAVE, font=fonte(), **opcoes)


def caixa(pai, **opcoes):
    return ctk.CTkCheckBox(
        pai, width=20, height=23, checkbox_width=18, checkbox_height=18, corner_radius=5,
        font=fonte(), border_width=2, fg_color=VERDE, hover_color=CIANO,
        checkmark_color=TINTA, border_color=SUAVE, text_color=opcoes.pop("text_color", TEXTO), **opcoes,
    )


def botao(pai, principal=False, **opcoes):
    return ctk.CTkButton(
        pai, fg_color=CIANO if principal else CAMPO,
        text_color=TINTA if principal else TEXTO, text_color_disabled=SUAVE,
        hover_color=VERDE if principal else HOVER, font=fonte(13, True),
        corner_radius=9, **opcoes,
    )


def configurar_tabela(janela):
    """O tema clam permite colorir também o cabeçalho da tabela no Windows."""
    estilo = ttk.Style(janela)
    estilo.theme_use("clam")
    escala = janela._get_window_scaling()
    tamanho = -round(tamanho_px(13) * escala)
    estilo.configure(
        "Dados.Treeview", background=PAINEL, fieldbackground=PAINEL, foreground=TEXTO,
        font=("Segoe UI", tamanho), rowheight=round(tamanho_px(33) * escala),
        borderwidth=0, lightcolor=PAINEL, darkcolor=PAINEL, bordercolor=PAINEL,
    )
    estilo.layout("Dados.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    estilo.map("Dados.Treeview", background=[("selected", CIANO)],
               foreground=[("selected", TINTA)])
    estilo.configure(
        "Dados.Treeview.Heading", foreground=TEXTO, background=CAMPO,
        font=("Segoe UI", tamanho, "bold"), padding=(6, 9),
        relief="flat", bordercolor=BORDA, darkcolor=CAMPO, lightcolor=CAMPO,
    )
    estilo.map("Dados.Treeview.Heading", background=[("active", HOVER)])


def nova_janela(pai, titulo, largura, altura):
    """Mantém as ações de exportação e dos relatórios perto da janela principal."""
    janela = ctk.CTkToplevel(pai, fg_color=FUNDO)
    janela.title(f"{titulo}  •  {NOME}")
    janela.transient(pai)
    escala = pai._get_window_scaling()
    largura = min(tamanho_px(largura), int((pai.winfo_screenwidth() - 30) / escala))
    altura = min(tamanho_px(altura), int((pai.winfo_screenheight() - 90) / escala))
    x = max(0, pai.winfo_rootx() + int((pai.winfo_width() - largura * escala) / 2))
    y = max(0, pai.winfo_rooty() + int((pai.winfo_height() - altura * escala) / 2))
    janela.geometry(f"{largura}x{altura}+{x}+{y}")
    janela.minsize(largura, min(altura, 380))
    janela.after(300, lambda: janela.iconbitmap(str(RECURSOS / "aplicativo.ico")))
    janela.bind("<Escape>", lambda evento: janela.destroy())
    janela.grab_set()
    from scripts import teclado
    janela.after_idle(lambda: teclado.preparar(janela))
    janela.bind("<F2>", lambda e: pai.ler_estado(janela))
    return janela
