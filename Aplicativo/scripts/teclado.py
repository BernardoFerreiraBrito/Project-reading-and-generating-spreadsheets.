"""Navegação por teclado nos controles do CustomTkinter e na tabela de prévia."""
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from . import visual


# As abas formam uma única parada. As setas escolhem a opção dentro do grupo.
_LISTAS = (ctk.CTkOptionMenu, ctk.CTkSegmentedButton)
_MARCAVEIS = (ctk.CTkCheckBox, ctk.CTkSwitch)
_CONTROLES = _LISTAS + _MARCAVEIS + (ctk.CTkButton, ctk.CTkEntry, ttk.Treeview)


def _controle(item):
    """Um clique pode focar o texto dentro do botão, ou a entrada dentro da caixa."""
    while item is not None and not isinstance(item, tk.Toplevel):
        if isinstance(item, _CONTROLES):
            return item
        item = item.master
    return None


def _ativo(item):
    if item is None or not item.winfo_exists() or not item.winfo_viewable():
        return False
    if isinstance(item, ttk.Treeview):
        return not item.instate(["disabled"])
    return item.cget("state") != "disabled"


def _ordem(pai):
    """Consulta a árvore atual para incluir colunas novas e pular abas escondidas."""
    for item in pai.winfo_children():
        if isinstance(item, (tk.Toplevel, tk.Menu)) or not item.winfo_viewable():
            continue
        if isinstance(item, _CONTROLES):
            yield item
        else:
            yield from _ordem(item)


def _rolar_ate(item):
    """Acompanha o foco quando a lista é maior do que o espaço visível."""
    pai = item.master
    while pai is not None:
        if isinstance(pai, ctk.CTkScrollableFrame):
            tela = pai.master  # O Tk posiciona o conteúdo da lista dentro de um Canvas.
            altura = tela.winfo_height()
            total = pai.winfo_height()
            y = item.winfo_rooty() - tela.winfo_rooty()
            excesso = y + item.winfo_height() - altura
            if total > altura and (y < 0 or excesso > 0):
                deslocamento = y if y < 0 else excesso
                tela.yview_moveto((tela.canvasy(0) + deslocamento) / total)
        pai = pai.master


def _marcar(janela, item):
    """Desenha um contorno temporário, sem alterar o tamanho ou o estilo original."""
    for linha in getattr(janela, "_linhas_foco", ()):
        if linha.winfo_exists():
            linha.destroy()
    janela._linhas_foco = []
    if not _ativo(item):
        return
    _rolar_ate(item)
    for canto in ("nw", "se"):
        for dimensoes in (dict(relwidth=1, height=2), dict(relheight=1, width=2)):
            linha = tk.Frame(item, background=visual.LARANJA, takefocus=False, bd=0)
            ponto = 0 if canto == "nw" else 1
            linha.place(relx=ponto, rely=ponto, anchor=canto, **dimensoes)
            janela._linhas_foco.append(linha)


def focar(widget):
    """Leva o foco a um controle habilitado sem sair da janela modal ativa."""
    if not _ativo(widget):
        return
    janela = widget.winfo_toplevel()
    modal = janela.grab_current()
    if modal is not None and modal.winfo_toplevel() != janela:
        return
    # Apenas campos de texto precisam do foco no editor interno.
    if isinstance(widget, ctk.CTkEntry):
        widget.focus_set()
    else:
        tk.Misc.focus_set(widget)
    _marcar(janela, widget)


def _tab(janela, evento, direcao):
    controles = list(_ordem(janela))
    atual = _controle(evento.widget)
    if atual in controles:
        inicio = controles.index(atual)
    else:
        inicio = -1 if direcao == 1 else 0
    for passo in range(1, len(controles) + 1):
        proximo = controles[(inicio + passo * direcao) % len(controles)]
        if _ativo(proximo):
            focar(proximo)
            break
    return "break"


def _escolher(item, valor):
    """O método set muda o texto, mas só a função de retorno atualiza os dados."""
    if _ativo(item) and item.get() != valor:
        item.set(valor)
        acao = item.cget("command")
        if acao:
            acao(valor)


def _seta(evento, direcao):
    item = _controle(evento.widget)
    # A prévia tem somente linhas e colunas. Sem uma árvore para expandir,
    # as setas horizontais podem mostrar também as colunas fora da tela.
    if (isinstance(item, ttk.Treeview) and item is getattr(item.winfo_toplevel(), "tabela", None)
            and evento.keysym in ("Left", "Right")):
        item.xview_scroll(direcao * 8, "units")
        return "break"
    if not isinstance(item, _LISTAS) or not _ativo(item):
        return  # Respeita as setas da prévia e dos campos de texto.
    valores = item.cget("values")
    if valores:
        anterior = valores.index(item.get()) if item.get() in valores else -1
        indice = max(0, min(len(valores) - 1, anterior + direcao))
        _escolher(item, valores[indice])
    return "break"


def _abrir_menu(item):
    """Mostra as opções em um menu do Tk que também aceita setas, Enter e Esc."""
    menu = tk.Menu(item, tearoff=False, font=item.cget("dropdown_font"))
    valores = item.cget("values")
    for valor in valores:
        menu.add_command(label=valor, command=lambda v=valor: _escolher(item, v))
    try:
        if valores:
            indice = valores.index(item.get()) if item.get() in valores else 0
            menu.tk_popup(item.winfo_rootx(), item.winfo_rooty() + item.winfo_height(), indice)
    finally:
        if menu.winfo_exists():
            menu.destroy()


def _ativar(evento):
    item = _controle(evento.widget)
    if not _ativo(item):
        return
    if isinstance(item, ctk.CTkOptionMenu):
        _abrir_menu(item)
    elif evento.keysym == "F4":
        return
    elif isinstance(item, ctk.CTkButton):
        item.invoke()
    elif isinstance(item, _MARCAVEIS):
        item.toggle()
    elif isinstance(item, ctk.CTkSegmentedButton):
        valores = item.cget("values")
        if valores:
            atual = valores.index(item.get()) if item.get() in valores else -1
            _escolher(item, valores[(atual + 1) % len(valores)])
    else:
        return
    return "break"


def descrever(janela) -> str:
    """Explica o item em foco sem revelar o texto digitado ou valores da prévia."""
    item = _controle(janela.focus_get())
    if item is None or item.winfo_toplevel() != janela:
        return "Use Tab para avançar e Shift + Tab para voltar."
    nome = getattr(item, "nome_acessivel", "")
    if isinstance(item, ctk.CTkEntry):
        return f"Campo de texto. {nome or item.cget('placeholder_text') or 'Digite aqui'}."
    if isinstance(item, ttk.Treeview):
        if item is getattr(janela, "tabela", None):
            return "Prévia dos dados. Use as setas para navegar. F3 informa os campos vazios da linha."
        return f"{nome or 'Tabela'}. Use as setas para navegar pelas linhas."
    if isinstance(item, ctk.CTkSegmentedButton):
        return f"Aba {item.get()}. Use as setas para mudar de aba."
    if isinstance(item, ctk.CTkOptionMenu):
        if item is getattr(janela, "menu_arquivos", None):
            nome = "Arquivo"
        elif item is getattr(janela, "menu_abas", None):
            nome = "Separador das colunas" if janela.escolhendo_separador else "Aba ou tabela da fonte de dados"
        elif item is getattr(janela, "menu_tipo_relatorio", None):
            nome = "Modelo de relatório"
        return f"{nome or 'Lista de opções'}. {item.get()}. Use as setas ou pressione F4."
    nome = nome or item.cget("text")
    if isinstance(item, _MARCAVEIS):
        estado = "marcada" if item.get() == item.cget("onvalue") else "desmarcada"
        return f"{nome}. Opção {estado}. Espaço para mudar."
    return f"{nome}. Botão. Enter para ativar."


def preparar(janela):
    """Os eventos só valem nesta janela. Repetir a chamada não duplica os atalhos."""
    if getattr(janela, "_teclado_ativo", False):
        return
    janela._teclado_ativo = True
    janela.bind("<Tab>", lambda e: _tab(janela, e, 1), add="+")
    janela.bind("<Shift-Tab>", lambda e: _tab(janela, e, -1), add="+")
    janela.bind("<FocusIn>", lambda e: _marcar(janela, _controle(e.widget)), add="+")
    for tecla in ("Return", "KP_Enter", "space", "F4"):
        janela.bind(f"<{tecla}>", _ativar, add="+")
    for tecla, delta in (("Up", -1), ("Left", -1), ("Down", 1), ("Right", 1)):
        janela.bind(f"<{tecla}>", lambda e, d=delta: _seta(e, d), add="+")
