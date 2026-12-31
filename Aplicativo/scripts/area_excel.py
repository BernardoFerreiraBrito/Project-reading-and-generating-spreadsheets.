"""Janela de escolha da área da planilha. Nenhuma célula é escrita na origem."""
import re
from openpyxl.utils import get_column_letter, range_boundaries

from scripts import blocos_excel


def endereco(intervalo):
    inicio, fim, a, b = intervalo
    return f"{get_column_letter(a)}{inicio}:{get_column_letter(b)}{fim}"


def interpretar(texto):
    """A primeira linha do intervalo contém os títulos das colunas."""
    texto = texto.strip().upper()
    if re.fullmatch(r"[A-Z]{1,3}[1-9]\d{0,6}:[A-Z]{1,3}[1-9]\d{0,6}", texto):
        a, inicio, b, fim = range_boundaries(texto)
        if inicio < fim <= 1048576 and a <= b <= 16384:
            return inicio, fim, a, b
    raise ValueError("Use duas células, por exemplo A3:D20. Inclua o cabeçalho e pelo menos uma linha de dados.")


def abrir(pai, caminho, aba, sugestoes=None):
    """Peça confirmação explícita. Cancelar nunca importa uma opção por padrão."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    import customtkinter as ctk
    from scripts import visual as ui

    if sugestoes is None:
        sugestoes = blocos_excel.sugerir(caminho, aba)
    if not sugestoes:
        raise ValueError("Não encontrei cabeçalho e linhas de dados nessa aba.")
    janela = ui.nova_janela(pai, "Área do Excel", 760, 520)
    janela.grid_columnconfigure(0, weight=1)
    janela.grid_rowconfigure(4, weight=1)
    ui.texto(janela, "Escolha a tabela", 21, negrito=True).grid(row=0, column=0, sticky="w", padx=22, pady=(15, 2))
    ui.texto(janela, "Inclua os títulos das colunas. Deixe o total geral e outras tabelas fora da área.",
             13, ui.SUAVE, wraplength=ui.tamanho_px(650), justify="left").grid(row=1, column=0, sticky="w", padx=22)
    controles = ctk.CTkFrame(janela, fg_color="transparent")
    controles.grid(row=2, column=0, sticky="ew", padx=22, pady=10)
    controles.grid_columnconfigure(0, weight=1)
    opcoes = {f"Tabela {i}   ·   {endereco(area)}": area for i, area in enumerate(sugestoes, 1)}
    entrada = tk.StringVar(master=janela)
    status = tk.StringVar(master=janela)
    escolha = tk.StringVar(master=janela, value=next(iter(opcoes)))
    ui.texto(janela, textvariable=status, tamanho=13, cor=ui.VERDE, negrito=True,
             wraplength=ui.tamanho_px(660), justify="left").grid(row=3, column=0, sticky="w", padx=22)
    moldura = ctk.CTkFrame(janela, fg_color=ui.PAINEL)
    moldura.grid(row=4, column=0, sticky="nsew", padx=22, pady=10)
    moldura.grid_columnconfigure(0, weight=1)
    moldura.grid_rowconfigure(0, weight=1)
    grade = ttk.Treeview(moldura, style="Dados.Treeview", show="headings", height=4)
    grade.grid(row=0, column=0, sticky="nsew")
    horizontal = ttk.Scrollbar(moldura, orient="horizontal", command=grade.xview)
    vertical = ttk.Scrollbar(moldura, orient="vertical", command=grade.yview)
    horizontal.grid(row=1, column=0, sticky="ew")
    vertical.grid(row=0, column=1, sticky="ns")
    grade.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)
    grade.nome_acessivel = "Prévia das quatro primeiras linhas"
    rodape = ctk.CTkFrame(janela, fg_color="transparent")
    rodape.grid(row=5, column=0, sticky="ew", padx=22, pady=(2, 16))
    ultima = None
    nomes = []

    def mudou(*_):
        nonlocal ultima
        ultima = None
        grade.delete(*grade.get_children())
        grade.configure(columns=())
        confirmar.configure(state="disabled")
        status.set("Clique em Ver prévia para conferir a nova área.")

    def mostrar():
        nonlocal ultima, nomes
        mudou()
        try:
            area = interpretar(entrada.get())
            cabecalho, *dados = blocos_excel.previa(caminho, aba, area)
        except (ValueError, OSError, KeyError) as erro:
            status.set(str(erro))
            return
        nomes = list(cabecalho)
        # Mantenha a prévia leve. As colunas após a 50ª continuam na importação.
        colunas = ["Linha"] + nomes[:50]
        grade.configure(columns=[str(i) for i in range(len(colunas))])
        for i, nome in enumerate(colunas):
            grade.heading(str(i), text=nome)
            grade.column(str(i), width=ui.tamanho_px(70 if i == 0 else 150), stretch=True)
        for i, linha in enumerate(dados, area[0] + 1):
            grade.insert("", "end", values=[i, *[str(d).replace("\n", " ")[:100] for d in linha[:50]]])
        if area not in sugestoes:
            escolha.set("Área personalizada")
        extra = " · Prévia de 50 colunas" if len(nomes) > 50 else ""
        status.set(f"{aba}   ·   {endereco(area)}   ·   {area[1]-area[0]} linhas   ·   {len(nomes)} colunas{extra}")
        ultima = area
        confirmar.configure(state="normal")

    def selecionar(nome):
        entrada.set(endereco(opcoes[nome]))
        mostrar()

    def usar():
        if ultima is None:
            return
        if pai.dados_limpos is not None and not messagebox.askyesno(
                "Trocar de área?", "A nova área substitui a prévia. Será preciso limpar novamente. Continuar?",
                parent=janela, default="no"):
            return
        pai.intervalos[caminho, aba] = ultima
        janela.destroy()
        pai._ler_planilha_atual()

    def ler():
        texto = status.get()
        if ultima:
            texto += "\n\nColunas da tabela\n" + " • ".join(nomes[:50])
        messagebox.showinfo("Área e cabeçalhos", texto, parent=janela)

    menu = ui.menu(controles, variable=escolha, values=list(opcoes), command=selecionar)
    menu.nome_acessivel = "Tabela sugerida"
    menu.grid(row=0, column=0, sticky="ew")
    campo = ui.entrada(controles, textvariable=entrada, width=ui.tamanho_px(135))
    campo.nome_acessivel = "Primeira e última célula da tabela"
    campo.grid(row=0, column=1, padx=10)
    campo.bind("<Return>", lambda e: mostrar())
    ui.botao(controles, text="Ver prévia", command=mostrar, width=ui.tamanho_px(112), height=33).grid(row=0, column=2)
    ui.botao(rodape, text="Ler títulos   F2", command=ler, height=36).pack(side="left")
    confirmar = ui.botao(rodape, text="Usar esta área", command=usar, principal=True, height=36)
    confirmar.pack(side="right")
    ui.botao(rodape, text="Cancelar", command=janela.destroy, width=100, height=36).pack(side="right", padx=10)
    entrada.trace_add("write", mudou)
    atual = pai.intervalos.get((caminho, aba), sugestoes[0])
    escolha.set(next((k for k,v in opcoes.items() if v == atual), "Área personalizada"))
    entrada.set(endereco(atual))
    mostrar()
    janela.bind("<F2>", lambda e: ler())
    return janela


def exemplo(pasta):
    """Planilha fictícia com título, duas tabelas e um total que não é venda."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    caminho = pasta / "Duas tabelas.xlsx"
    livro = Workbook()
    aba = livro.active
    aba.title = "Loja"
    aba.merge_cells("A1:D1")
    aba["A1"] = "Loja Horizonte   /   Março de 2025"
    aba["A1"].font = Font(color="184E64", bold=True, size=15)
    aba.row_dimensions[1].height = 28
    for i, linha in enumerate([["ID venda", "Data da venda", "Produto", "Total"],
                               ["001", "05/03/2025", "Lápis", 7.50],
                               ["002", "06/03/2025", "Café", 12],
                               ["Total geral", None, None, 19.50], [], [],
                               ["ID pessoa", "Nome", "Departamento", "Cidade"],
                               ["P01", "Cris Lima", "Compras", "Recife"],
                               ["P02", "Dani Rocha", "Vendas", "Fortaleza"]], 3):
        for j, valor in enumerate(linha, 1):
            c = aba.cell(i, j, valor)
            if i in (3, 9):
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="19385B" if i == 3 else "007366")
            if i == 6:
                c.fill = PatternFill("solid", fgColor="FFE5B0")
            if j == 4 and i in (4, 5, 6):
                c.number_format = '"R$" #,##0.00'
            aba.column_dimensions[c.column_letter].width = 22
        aba.row_dimensions[i].height = 22
    with caminho.open("xb") as arquivo:
        livro.save(arquivo)
    livro.close()
    return caminho
