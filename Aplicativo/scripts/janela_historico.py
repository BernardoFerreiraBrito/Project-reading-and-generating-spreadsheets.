"""Preferência de salvamento, abertura e exclusão de trabalhos locais."""
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk

from scripts import visual as ui
from scripts.banco_local import MODOS, ErroBanco


def abrir(app):
    h = app.historico
    janela = ui.nova_janela(app, "Histórico", 780, 582)
    janela.grid_columnconfigure(0, weight=1)
    janela.grid_rowconfigure(5, weight=1)
    ui.texto(janela, "Histórico local", 22, negrito=True).grid(row=0, column=0, sticky="w", padx=22, pady=(16, 8))
    topo = ctk.CTkFrame(janela, fg_color="transparent")
    topo.grid(row=0, column=0, sticky="e", padx=20)
    from scripts.janela_seguranca import abrir as seguranca
    ui.botao(topo, text="Segurança e cópias", width=155, command=lambda:
             seguranca(app, janela, recarregar)).pack(side="left", padx=8)
    local = ui.botao(topo, text="Local do banco", width=136, command=lambda:
        messagebox.showinfo("Banco SQLite", str(h.banco.caminho) + "\n\n" +
        ("O banco já existe." if h.banco.caminho.exists() else
         "O arquivo será criado ao ativar o salvamento.") +
        "\n\nNão publique este arquivo. Ele pode conter os dados completos das planilhas.", parent=janela))
    local.pack(side="left")
    bloco = ui.painel(janela)
    bloco.grid(row=1, column=0, sticky="ew", padx=20, pady=4)
    bloco.grid_columnconfigure(0, weight=1)
    modo = tk.StringVar(janela, h.modo)
    orientacao = tk.StringVar(janela)
    retorno = tk.StringVar(janela, h.aviso)
    textos = {
        MODOS[0]: "Nenhuma nova gravação. Trabalhos anteriores continuam disponíveis até você excluí-los.",
        MODOS[1]: "Você decide quando usar Salvar cópia. Cada cópia fica separada das anteriores.",
        MODOS[2]: "Salva a tabela aberta e atualiza o trabalho ao limpar, exportar ou usar o painel. A pasta de lotes fica de fora.",
    }

    estado = tk.StringVar(janela)

    def recarregar():
        # Uma restauração pode substituir os identificadores de todos os trabalhos.
        h.trabalho = None
        h.aviso = ""
        h.modo = h.banco.modo()
        modo.set(h.modo)
        h.atualizar_rotulo()
        retorno.set("")
        ajustar()
        atualizar()

    def migrar():
        if not messagebox.askyesno("Proteger o histórico anterior?",
                "Feche outras versões do aplicativo antes de prosseguir. O programa vai conferir o histórico, "
                "salvar uma cópia de segurança criptografada na pasta do banco e substituir o arquivo antigo. "
                "O modo de salvamento atual será mantido.\n\n"
                "Versões anteriores não abrirão o arquivo protegido. Para recuperá-lo, use a mesma conta "
                "do Windows neste computador. Confirma a migração?", parent=janela,default="no"):
            return
        try:
            arquivo = h.banco.proteger()
            recarregar()
            messagebox.showinfo("Histórico protegido",f"Modo {h.modo}. A cópia protegida está em\n{arquivo}",parent=janela)
        except ErroBanco as erro:
            mensagem(erro)

    def ajustar(_=None):
        orientacao.set(textos[modo.get()])
        aplicar.configure(state="normal" if (modo.get() != h.modo or h.aviso)
                          and estado.get() != "Histórico sem criptografia" else "disabled")
        salvar.configure(state="normal" if app.dados is not None and h.modo != MODOS[0]
                         and h.modo == modo.get() else "disabled")

    def aplicar_modo():
        novo = modo.get()
        if novo != MODOS[0] and not messagebox.askyesno("Ativar histórico local?",
                f"Modo {novo}\n\n{ textos[novo] }\n\n"
                "O banco pode incluir todas as colunas da tabela, mesmo as desmarcadas, "
                "CPFs, valores originais, ocorrências e filtros. O histórico fica criptografado "
                "pela sua conta do Windows. Use esta conta neste computador para recuperá-lo. "
                "Quem usa sua sessão aberta pode ver seus dados. Excel e HTML comuns ficam sem criptografia.\n\n"
                + ("A tabela aberta também será salva agora. " if novo == MODOS[2] and app.dados is not None else "")
                + "Deseja ativar?", parent=janela, default="no"):
            modo.set(h.modo)
            ajustar()
            return
        try:
            h.configurar(novo)
            if novo == MODOS[2] and app.dados is not None:
                h.automatico("ativacao")
            modo.set(h.modo)
            ajustar()
            atualizar()
            retorno.set(h.aviso or f"Preferência salva. Modo {h.modo}.")
        except ErroBanco as erro:
            mensagem(erro)

    menu = ui.menu(bloco, values=list(MODOS), variable=modo, command=ajustar)
    menu.nome_acessivel = "Modo de salvamento"
    menu.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
    aplicar = ui.botao(bloco, text="Aplicar modo", height=33, command=aplicar_modo)
    aplicar.grid(row=0, column=1, padx=(0, 14), pady=(12, 6))
    ui.texto(bloco, textvariable=orientacao, cor=ui.SUAVE, wraplength=ui.tamanho_px(660),
             justify="left").grid(row=1, column=0, columnspan=2, padx=14, pady=(3, 10), sticky="w")

    nome = tk.StringVar(janela, h.titulo())
    linha = ctk.CTkFrame(janela, fg_color="transparent")
    linha.grid(row=2, column=0, sticky="ew", padx=22, pady=(12, 4))
    campo = ui.entrada(linha, textvariable=nome)
    campo.nome_acessivel = "Nome da cópia"
    campo.pack(side="left", expand=True, fill="x", padx=(0, 10))
    if app.dados is None:
        nome.set("Abra uma tabela para salvar uma cópia.")
        campo.configure(state="disabled")

    def mensagem(erro):
        messagebox.showerror("Histórico local", str(erro), parent=janela)

    def gravar():
        try:
            codigo = h.salvar(nome.get())
            atualizar(codigo)
            retorno.set("Cópia salva neste computador. Você pode reabri-la sem a planilha de origem.")
        except ErroBanco as erro:
            mensagem(erro)

    salvar = ui.botao(linha, text="Salvar cópia", command=gravar, height=33)
    salvar.pack(side="right")
    proteger = ui.botao(janela, text="Proteger histórico", command=migrar, principal=True, height=30)
    ui.texto(janela, textvariable=estado, tamanho=15, cor=ui.CIANO, negrito=True).grid(
        row=3, column=0, padx=22, pady=(12, 0), sticky="w")
    ui.texto(janela, textvariable=retorno, cor=ui.SUAVE, justify="left",
             wraplength=ui.tamanho_px(680)).grid(row=4, column=0, padx=22, pady=(4, 8), sticky="w")
    quadro = ctk.CTkFrame(janela, fg_color=ui.PAINEL)
    quadro.grid(row=5, column=0, padx=22, sticky="nsew")
    quadro.grid_columnconfigure(0, weight=1)
    quadro.grid_rowconfigure(0, weight=1)
    grade = ttk.Treeview(quadro, columns=("nome","modelo","etapa","linhas","quando"),
                         selectmode="browse", show="headings", height=4, style="Dados.Treeview")
    grade.nome_acessivel = "Trabalhos salvos. Escolha com as setas e pressione Enter."
    for campo_id, titulo, largura in zip(grade["columns"], ("Trabalho", "Modelo", "Etapa", "Origem", "Atualizado"),
                                         (190, 105, 105, 90, 158)):
        grade.column(campo_id, width=ui.tamanho_px(largura), minwidth=70)
        grade.heading(campo_id, text=titulo)
    grade.grid(row=0, column=0, sticky="nsew")
    v = ttk.Scrollbar(quadro, orient="vertical", command=grade.yview)
    v.grid(row=0, column=1, sticky="ns")
    x = ttk.Scrollbar(quadro, orient="horizontal", command=grade.xview)
    x.grid(row=1, column=0, sticky="ew")
    grade.configure(xscrollcommand=x.set, yscrollcommand=v.set)

    def selecionado():
        ids = grade.selection()
        return int(ids[0]) if ids else None

    def restaurar(evento=None):
        codigo = selecionado()
        if codigo is None:
            return
        if app.dados is not None and not messagebox.askyesno("Reabrir trabalho?",
                "O trabalho salvo substituirá a prévia atual. Alterações não salvas na tela serão perdidas. Continuar?",
                parent=janela, default="no"):
            return
        try:
            h.abrir(codigo)
            janela.destroy()
        except ErroBanco as erro:
            mensagem(erro)

    def excluir():
        codigo = selecionado()
        if codigo is None:
            return
        titulo = grade.item(str(codigo), "values")[0]
        if not messagebox.askyesno("Excluir a cópia local?", f"Trabalho {titulo}\n\n"
                "A cópia e o histórico de limpeza e relatórios serão excluídos do banco. "
                "Os arquivos de origem, as exportações e a prévia aberta serão mantidos. "
                "Essa exclusão não pode ser desfeita.", parent=janela, default="no"):
            return
        try:
            h.banco.excluir(codigo)
            if codigo == h.trabalho:
                h.trabalho = None
            atualizar()
            retorno.set("Cópia excluída do histórico local.")
        except ErroBanco as erro:
            mensagem(erro)

    def ler(evento=None):
        codigo = selecionado()
        dados = grade.item(str(codigo), "values") if codigo else ()
        messagebox.showinfo("Histórico local", f"Modo {h.modo}\n{textos[h.modo]}\n\n" +
                            (" · ".join(dados) if dados else retorno.get()), parent=janela)

    def atualizar(codigo=None):
        grade.delete(*grade.get_children())
        proteger.grid_remove()
        try:
            situacao = h.banco.situacao()
            estado.set({"Protegido":"Trabalhos salvos   ·   Criptografia do Windows", "Antigo":"Histórico sem criptografia",
                        "Novo":"Trabalhos salvos   ·   Banco ainda não criado"}[situacao])
            if situacao == "Antigo":
                proteger.grid(row=3,column=0,padx=22,pady=(6,0),sticky="e")
                aplicar.configure(state="disabled")
                salvar.configure(state="disabled")
            itens = h.banco.listar()
        except ErroBanco as erro:
            itens = []
            retorno.set(str(erro))
        for i, item in enumerate(itens):
            quando = item["atualizado"]
            data = f"{quando[8:10]}/{quando[5:7]}/{quando[:4]}  {quando[11:16]}"
            grade.insert("", "end", iid=str(item["id"]), tags=("par" if i % 2 else "impar",),
                         values=(item["nome"], item["modelo"], item["etapa"], item["linhas"], data))
        for botao in (reabrir, apagar):
            botao.configure(state="normal" if itens else "disabled")
        if itens:
            indice = str(codigo or itens[0]["id"])
            grade.selection_set(indice)
            grade.focus(indice)
            grade.see(indice)
            retorno.set("Origem indica a quantidade de linhas antes da limpeza. F2 lê a seleção.")
        elif not retorno.get():
            retorno.set("Ainda não há trabalhos salvos neste computador.")

    acoes = ctk.CTkFrame(janela, fg_color="transparent")
    acoes.grid(row=6, column=0, padx=22, pady=(12, 16), sticky="ew")
    reabrir = ui.botao(acoes, text="Reabrir", command=restaurar, principal=True, height=36)
    reabrir.pack(side="left")
    apagar = ui.botao(acoes, text="Excluir cópia", command=excluir, height=36)
    apagar.configure(text_color=ui.LARANJA)
    apagar.pack(side="left", padx=8)
    ui.botao(acoes, text="Fechar", command=janela.destroy, height=36, width=92).pack(side="right")
    grade.tag_configure("par", background=ui.PAR)
    grade.bind("<Double-1>", restaurar)
    grade.bind("<Return>", restaurar)
    janela.bind("<F2>", ler)
    ajustar()
    atualizar()
    return janela
