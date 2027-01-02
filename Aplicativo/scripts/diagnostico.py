"""Revisão das sugestões. O diagnóstico sozinho nunca altera uma célula."""
from tkinter import ttk, messagebox
import customtkinter as ctk
from scripts import aprendizado as ml, visual as ui, perfis
from scripts.inclusao import identificar


def inspecionar(dados, nomes, tipos, memoria):
    achados = ml.estrutura(dados,nomes)
    linhas = []
    for nome in nomes:
        atual = tipos[nome]
        padrao,motivo,vetor = ml.obter(dados[nome],nome,memoria)
        classe,info = achados.get(nome,("", ""))
        sugestao = padrao if (atual=="Texto" and padrao in ml.TIPOS and padrao!="Texto"
                              and not classe and not identificar(nome)) else ""
        if not classe and atual=="Data" and padrao=="Período":
            sugestao = "Texto"
        if sugestao in ("Número","Valor"):
            # A amostra não autoriza a perda de códigos no resto da coluna.
            texto = dados[nome].astype("string").str.strip()
            if texto.str.fullmatch(r"(?:0\d+|\d{16,})",na=False).any():
                sugestao, motivo = "", "confira zeros à esquerda e identificadores"
        observacao = f"igual a {info}" if classe=="cópia" else info or motivo
        if not classe and padrao in {"E-mail","Percentual","Sim/não","Horário","Período","Data e hora"}:
            observacao = f"{padrao} · manter em texto"
            if padrao=="Data e hora" and atual.startswith("Data"):
                observacao = "A hora e o fuso ficam em uma coluna extra"
        elif not classe and motivo=="inteiros também podem ser códigos":
            observacao = "Se forem contagens, escolha Número. Para códigos, mantenha Texto."
        linhas.append((nome,atual,sugestao,observacao,vetor))
    return linhas,achados


def recomendar(dados, nomes, tipos):
    """Simula na cópia. Nenhuma regra entra na limpeza sem a escolha do usuário."""
    amostra = dados.loc[:,nomes].copy(deep=False)
    contagens = ml.aplicar(amostra,nomes,tipos,dict.fromkeys(ml.OPCOES,True))
    return {k:contagens[v] for k,v in ml.OPCOES.items() if contagens.get(v)}


def abrir(app):
    from scripts import assistente
    nomes = [c for c,v in app.colunas_escolhidas.items() if v.get() and not identificar(c)]
    if not nomes:
        messagebox.showinfo("Análise local","Marque uma coluna além dos campos autodeclarados.",parent=app)
        return
    try:
        memoria = ml.carregar()
    except (OSError,ValueError) as erro:
        memoria = []
        messagebox.showwarning("Formatos locais",str(erro),parent=app)
    dados = app.dados
    tipos = app.tipos_colunas.copy()
    def diagnosticar():
        linhas,achados=inspecionar(dados,nomes,tipos,memoria)
        potenciais = {c:s or t for c,t,s,o,v in linhas}
        return linhas,achados,recomendar(dados,nomes,potenciais)
    linhas,achados,sugestoes = ui.processar(app,"Conferindo todas as colunas marcadas",diagnosticar)
    regras = {k:v for k,v in sugestoes.items() if not app.opcoes_limpeza[k].get()}
    escolhidas = {}
    pendentes = {c:d for c,d in app.omitir_colunas.items() if c in nomes and achados.get(c)==d}
    antes = dict(pendentes)
    mudancas = {}
    j = ui.nova_janela(app,"Analisar colunas",875,605)
    j.grid_columnconfigure(0,weight=1)
    j.grid_rowconfigure(2,weight=1)
    cabecalho=ctk.CTkFrame(j,fg_color="transparent")
    cabecalho.grid(row=0,column=0,sticky="ew",padx=20,pady=(12,3))
    ui.texto(cabecalho,"Diagnóstico local",21,ui.CIANO,True).pack(side="left")
    ui.texto(cabecalho,ml.modelo_geral.titulo(),13,ui.SUAVE,True,
             wraplength=ui.tamanho_px(420)).pack(side="right")
    ui.texto(j,f"{len(dados)} linhas  ·  {len(nomes)} colunas  ·  Até {ml.LIMITE} exemplos por formato. "
             "A estrutura é conferida em todas as linhas.",
             13,ui.SUAVE,wraplength=ui.tamanho_px(770),justify="left").grid(row=1,column=0,sticky="w",padx=20)
    quadro=ui.painel(j)
    quadro.grid(row=2,column=0,sticky="nsew",padx=16,pady=(10,4))
    quadro.grid_rowconfigure(0,weight=1)
    quadro.grid_columnconfigure(0,weight=1)
    tabela=ttk.Treeview(quadro,columns=("campo","atual","novo","motivo","acao"),show="headings",
                        style="Dados.Treeview",selectmode="browse",height=5)
    for c,t,n in zip(tabela["columns"],("Coluna","Atual","Sugestão","Diagnóstico","Ao limpar"),(152,86,103,250,102)):
        w=int(ui.tamanho_px(n)*app._get_window_scaling())
        tabela.heading(c,text=t)
        tabela.column(c,width=w,minwidth=w,anchor="w")
    for eixo in ["x","y"]:
        barra=ttk.Scrollbar(quadro,orient="horizontal" if eixo=="x" else "vertical",command=getattr(tabela,eixo+"view"))
        barra.grid(row=int(eixo=="x"),column=int(eixo=="y"),sticky="ew" if eixo=="x" else "ns")
        tabela.configure(**{eixo+"scrollcommand":barra.set})
    tabela.grid(row=0,column=0,sticky="nsew",padx=4,pady=4)
    explicacao=ui.texto(j,"",13,ui.SUAVE,wraplength=ui.tamanho_px(775),justify="left")
    explicacao.grid(row=3,column=0,sticky="w",padx=20,pady=(3,6))
    edicao=ctk.CTkFrame(j,fg_color="transparent")
    edicao.grid(row=4,column=0,padx=16,sticky="ew")
    memoria_ui=ctk.CTkFrame(j,fg_color="transparent")
    memoria_ui.grid(row=5,column=0,padx=16,pady=6,sticky="ew")
    rodape=ctk.CTkFrame(j,fg_color="transparent")
    rodape.grid(row=6,column=0,padx=16,pady=(4,12),sticky="ew")
    def atual():
        return linhas[int(tabela.selection()[0])] if tabela.selection() else linhas[0]

    def linha(i):
        c,t,s,o,_=linhas[i]
        acao = "Retirar" if c in pendentes else mudancas.get(c,"Manter")
        valores=(c,t,s or "—",o,acao)
        if tabela.exists(str(i)):
            tabela.item(str(i),values=valores)
        else:
            tabela.insert("","end",iid=str(i),values=valores)

    def atualizar(*args):
        c,t,s,o,v=atual()
        tipo=mudancas.get(c,t)
        menu.set(tipo)
        classe = achados.get(c,("",))[0]
        pode = classe in {"vazia","índice","cópia"} and tipo=="Texto" and not ml.reservado(c)
        retirar.configure(state="normal" if pode else "disabled",
                          text="Manter na cópia" if c in pendentes else "Retirar da cópia")
        ensinar.configure(state="normal" if v and c not in pendentes and tipo in ml.TIPOS and not classe else "disabled")
        mensagem = "Marque a retirada apenas se dispensável." if pode else "Confira o tipo antes de aplicar."
        explicacao.configure(text=f"{str(c)[:55]}  ·  {o}. {mensagem}")
        aplicar.configure(text=f"Aplicar ajustes ({len(mudancas)+len(pendentes)+len(escolhidas)})")
        menu.configure(state="disabled" if ml.reservado(c) else "normal")

    def selecionar(tipo):
        c,t,*_=atual()
        pendentes.pop(c,None)
        if t==tipo:
            mudancas.pop(c,None)
        else:
            mudancas[c]=tipo
        linha(nomes.index(c))
        atualizar()

    def alternar():
        c=atual()[0]
        if c in pendentes:
            pendentes.pop(c)
        else:
            pendentes[c]=achados[c]
        linha(nomes.index(c))
        atualizar()

    def sugerir():
        for i,(c,t,s,o,v) in enumerate(linhas):
            if s and c not in pendentes:
                mudancas[c]=s
                linha(i)
        atualizar()
        if not mudancas:
            explicacao.configure(text="Nenhum novo tipo sugerido. Você ainda pode escolher o tipo de cada coluna.")

    def lembrar():
        c,t,_,_,v=atual()
        alvo=mudancas.get(c,t)
        if not messagebox.askyesno("Ensinar este formato?",
                f"Usar {alvo} como sugestão para colunas parecidas em outras planilhas? "
                "Apenas nesta conta do Windows. O modelo geral fica intacto. "
                "São guardados o tipo e as proporções de formatos, sem nomes ou células. "
                "Vale para futuras análises, mesmo se fechar sem aplicar.",parent=j,default="no"):
            return
        try:
            ml.ensinar([(v,alvo)])
            local.configure(text=f"Preferências locais nesta conta · {len(ml.carregar())}")
            explicacao.configure(text="Formato ensinado. A próxima análise levará essa escolha em conta.")
        except (ValueError,OSError) as erro:
            messagebox.showwarning("Não foi possível aprender",str(erro),parent=j)

    def esquecer():
        if messagebox.askyesno("Esquecer exemplos?", "Apagar os formatos ensinados nesta conta? O modelo geral continuará disponível.",
                               parent=j,default="no"):
            try:
                ml.esquecer()
                local.configure(text="Preferências locais nesta conta · 0")
                explicacao.configure(text="Formatos esquecidos. Abra novamente o diagnóstico para recalcular as sugestões.")
            except (ValueError,OSError) as erro:
                messagebox.showwarning("Formatos locais",str(erro),parent=j)

    def revisar_regras():
        janela=ui.nova_janela(j,"Limpezas sugeridas",550,440)
        ui.texto(janela,"Quais regras deseja ativar?",18,ui.CIANO,True).pack(anchor="w",padx=18,pady=12)
        ui.texto(janela,"Quantidade estimada de células com os tipos sugeridos. Só as regras marcadas serão ativadas. "
                 "A opção de esvaziar substitui erros como #REF! ou #DIV/0! por campos em branco.",
                 13,ui.SUAVE,wraplength=ui.tamanho_px(485),justify="left").pack(anchor="w",padx=18)
        caixas={}
        def concluir():
            escolhidas.clear()
            escolhidas.update({k:True for k,v in caixas.items() if v.get()})
            fechar()
            atualizar()
        def fechar(*args):
            janela.destroy()
            j.grab_set()
        janela.protocol("WM_DELETE_WINDOW",fechar)
        janela.bind("<Escape>",fechar)
        ui.botao(janela,text="Voltar ao diagnóstico",command=concluir,principal=True).pack(side="bottom",pady=12)
        area=ctk.CTkScrollableFrame(janela,fg_color=ui.FUNDO)
        area.pack(fill="both",expand=True,padx=12,pady=7)
        for k,n in regras.items():
            caixas[k]=ui.caixa(area,text=f"{ml.OPCOES[k]}  ·  {n}")
            caixas[k].pack(anchor="w",padx=6,pady=6)
            if k in escolhidas:
                caixas[k].select()

    def confirmar():
        if len(pendentes)>=len(nomes):
            messagebox.showinfo("Seleção","Mantenha pelo menos uma coluna na cópia.",parent=j)
            return
        if not mudancas and not escolhidas and pendentes==antes:
            j.destroy()
            return
        lista=[f"{c} → {t}" for c,t in mudancas.items()] + [f"{c} → retirar da cópia" for c in pendentes]
        lista.extend(f"{c} → manter" for c in antes if c not in pendentes)
        lista.extend("Ativar "+ml.OPCOES[k] for k in escolhidas)
        aviso="\n".join(lista[:12])
        if len(lista)>12:
            aviso+=f"\nMais {len(lista)-12} ajustes indicados na tabela."
        if not messagebox.askokcancel("Confirmar ajustes da cópia",aviso+
                "\n\nA prévia voltará à origem. Confira e clique em Limpar. "
                "Valores incompatíveis com o tipo podem ficar em branco na cópia. O original fica intacto.",
                parent=j,default="cancel"):
            return
        app.omitir_colunas=dict(pendentes)
        opcoes = {("tipo",c):t for c,t in mudancas.items()}
        opcoes.update({("regra",k):True for k in escolhidas})
        assistente.aplicar(app,opcoes)
        j.destroy()

    ui.texto(edicao,"Tipo ao limpar",13,negrito=True).pack(side="left",padx=5)
    menu=ui.menu(edicao,values=sorted(perfis.TIPOS),command=selecionar,width=ui.tamanho_px(122))
    menu.pack(side="left",padx=5)
    retirar=ui.botao(edicao,text="Retirar da cópia",command=alternar)
    retirar.pack(side="left",padx=5)
    ui.botao(edicao,text="Usar tipos sugeridos",command=sugerir).pack(side="right",padx=4)
    ensinar=ui.botao(memoria_ui,text="Ensinar este tipo",command=lembrar)
    ensinar.pack(side="left",padx=4)
    ui.botao(memoria_ui,text="Esquecer formatos",command=esquecer).pack(side="left",padx=4)
    local=ui.texto(memoria_ui,f"Preferências locais nesta conta · {len(memoria)}",12,ui.SUAVE)
    local.pack(side="left",padx=8)
    ui.botao(rodape,text="Fechar",command=j.destroy).pack(side="left",padx=4)
    if regras:
        ui.botao(rodape,text=f"Limpezas sugeridas ({len(regras)})",command=revisar_regras).pack(side="left",padx=4)
    aplicar=ui.botao(rodape,text="Aplicar ajustes",command=confirmar,principal=True)
    aplicar.pack(side="right",padx=4)
    for i in range(len(linhas)):
        linha(i)
    tabela.selection_set("0")
    tabela.focus("0")
    tabela.bind("<<TreeviewSelect>>",atualizar)
    atualizar()
    return j
