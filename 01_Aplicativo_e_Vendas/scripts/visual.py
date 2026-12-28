"""Cores, tipos de letra e componentes comuns do Task automation project."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

NOME = "Task automation project"
RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
FUNDO = "#090D1B"
PAINEL = "#11182C"
CAMPO = "#1B2540"
BORDA = "#2A3653"
TEXTO = "#F5F8FF"
SUAVE = "#AEBBD5"
CIANO = "#28E3EB"
VERDE = "#43E3B3"
LILAS = "#B497FF"
LARANJA = "#FFB260"
TINTA = "#042331"
ATIVO = "#153743"


def fonte(tamanho=13, negrito=False):
    return ctk.CTkFont(family="Segoe UI", size=tamanho, weight="bold" if negrito else "normal")


def icone(pai, nome, fundo=PAINEL):
    """Os desenhos já vêm no pacote e o Tk lê PNG sem precisar de Pillow."""
    imagem = tk.PhotoImage(master=pai, file=str(RECURSOS / f"{nome}.png"))
    escala = pai._get_widget_scaling()
    if escala >= 1.75:
        imagem = imagem.zoom(2)
    rotulo = tk.Label(pai, image=imagem, background=fundo, bd=0, padx=0, pady=0)
    rotulo.imagem = imagem  # Mantém a imagem em memória enquanto o rótulo existir.
    return rotulo


def painel(pai, **opcoes):
    return ctk.CTkFrame(pai, fg_color=PAINEL, border_width=1, border_color=BORDA,
                        corner_radius=14, **opcoes)


def texto(pai, titulo="", tamanho=13, cor=TEXTO, negrito=False, **opcoes):
    return ctk.CTkLabel(pai, text=titulo, font=fonte(tamanho, negrito),
                        text_color=cor, height=tamanho + 5, **opcoes)


def menu(pai, width=120, height=33, **opcoes):
    """Largura fixa para um nome de arquivo comprido não empurrar a prévia."""
    return ctk.CTkOptionMenu(
        pai, width=width, height=height, dynamic_resizing=False, corner_radius=8,
        font=fonte(), dropdown_font=fonte(), fg_color=CAMPO, button_color=BORDA,
        text_color=TEXTO, text_color_disabled=SUAVE, button_hover_color="#31506A",
        dropdown_fg_color=CAMPO, dropdown_hover_color="#344464", dropdown_text_color=TEXTO,
        **opcoes,
    )


def entrada(pai, **opcoes):
    return ctk.CTkEntry(pai, height=33, fg_color=CAMPO, border_width=1, border_color=BORDA,
                        text_color=TEXTO, placeholder_text_color=SUAVE, font=fonte(), **opcoes)


def caixa(pai, **opcoes):
    return ctk.CTkCheckBox(
        pai, width=20, height=23, checkbox_width=18, checkbox_height=18, corner_radius=5,
        font=fonte(), border_width=2, fg_color=VERDE, hover_color="#38C69F",
        checkmark_color=TINTA, border_color="#596C8A", text_color=TEXTO, **opcoes,
    )


def botao(pai, principal=False, **opcoes):
    return ctk.CTkButton(
        pai, fg_color=CIANO if principal else CAMPO,
        text_color=TINTA if principal else TEXTO, text_color_disabled=SUAVE,
        hover_color="#64EFF1" if principal else "#2C3A59", font=fonte(13, True),
        corner_radius=9, **opcoes,
    )


def configurar_tabela(janela):
    """O tema clam permite colorir também o cabeçalho da tabela no Windows."""
    estilo = ttk.Style(janela)
    estilo.theme_use("clam")
    escala = janela._get_window_scaling()
    tamanho = -round(13 * escala)
    estilo.configure(
        "Dados.Treeview", background=PAINEL, fieldbackground=PAINEL, foreground=TEXTO,
        font=("Segoe UI", tamanho), rowheight=round(33 * escala),
        borderwidth=0, lightcolor=PAINEL, darkcolor=PAINEL, bordercolor=PAINEL,
    )
    estilo.layout("Dados.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    estilo.map("Dados.Treeview", background=[("selected", "#164859")],
               foreground=[("selected", "#FFFFFF")])
    estilo.configure(
        "Dados.Treeview.Heading", foreground="#D6E5FA", background=CAMPO,
        font=("Segoe UI", tamanho, "bold"), padding=(6, 9),
        relief="flat", bordercolor=BORDA, darkcolor=CAMPO, lightcolor=CAMPO,
    )
    estilo.map("Dados.Treeview.Heading", background=[("active", BORDA)])


def nova_janela(pai, titulo, largura, altura):
    """Mantém as ações de exportação e dos relatórios perto da janela principal."""
    janela = ctk.CTkToplevel(pai, fg_color=FUNDO)
    janela.title(f"{titulo}  •  {NOME}")
    janela.transient(pai)
    escala = pai._get_window_scaling()
    altura = min(altura, int((pai.winfo_screenheight() - 90) / escala))
    x = max(0, pai.winfo_rootx() + int((pai.winfo_width() - largura * escala) / 2))
    y = max(0, pai.winfo_rooty() + int((pai.winfo_height() - altura * escala) / 2))
    janela.geometry(f"{largura}x{altura}+{x}+{y}")
    janela.minsize(largura, min(altura, 380))
    janela.after(300, lambda: janela.iconbitmap(str(RECURSOS / "aplicativo.ico")))
    janela.bind("<Escape>", lambda evento: janela.destroy())
    janela.grab_set()
    return janela
