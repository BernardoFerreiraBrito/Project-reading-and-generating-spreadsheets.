"""Rotinas da Fase 5. A comparação é feita pelos identificadores, nunca pela posição."""
import json
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
import customtkinter as ctk
from scripts import correcoes, perfis, leitura, motor, qualidade, visual as ui
from scripts.painel_local import tabela, frase


def texto(valor):
    return "" if motor.valor_vazio(valor) else str(valor)


def comparar(anterior, atual, chave):
    """Preserva zeros, caixa e espaços nos valores. A chave ignora só espaços externos."""
    def indexar(df, origem):
        if not df.columns.is_unique or chave not in df:
            raise ValueError("Escolha um identificador comum e confira os cabeçalhos.")
        linhas = {}
        for valores in df.itertuples(index=False, name=None):
            linha = dict(zip(df.columns, valores))
            codigo = texto(linha[chave]).strip()
            if not codigo or codigo in linhas:
                raise ValueError(f"A coluna {chave} contém chave vazia ou repetida na base {origem}. "
                                 "Selecione uma coluna única por registro, como a matrícula.")
            linhas[codigo] = linha
        return linhas

    a, b = indexar(anterior, "anterior"), indexar(atual, "atual")
    campos = [c for c in anterior if c != chave and c in atual]
    diferencas = []
    contagens = dict(Incluídos=0, Removidos=0, Alterados=0, Iguais=0)
    for codigo, linha in a.items():
        if codigo not in b:
            diferencas.append(("Removido", codigo, "", "", ""))
            contagens["Removidos"] += 1
            continue
        mudancas = [(c, texto(linha[c]), texto(b[codigo][c])) for c in campos
                    if texto(linha[c]) != texto(b[codigo][c])]
        contagens["Alterados" if mudancas else "Iguais"] += 1
        diferencas.extend(("Alterado", codigo, *item) for item in mudancas)
    for codigo in b:
        if codigo not in a:
            contagens["Incluídos"] += 1
            diferencas.append(("Incluído", codigo, "", "", ""))
    for c in anterior:
        if c not in atual:
            diferencas.append(("Coluna removida", "", c, "", ""))
    for c in atual:
        if c not in anterior:
            diferencas.append(("Coluna nova", "", c, "", ""))
    return contagens, diferencas


def favoritos(nome=None):
    """Separa os atalhos do perfil original para manter compatibilidade."""
    pasta = perfis.PASTA_PERFIS
    caminho = pasta / "favoritos.txt"
    try:
        lista = json.loads(caminho.read_text(encoding="utf8"))
        if not isinstance(lista, list) or not all(isinstance(i, str) for i in lista):
            lista = []
    except (ValueError, OSError):
        lista = []
    if nome is not None:
        if nome in lista:
            lista.remove(nome)
        else:
            lista.insert(0, nome)
        pasta.mkdir(exist_ok=True, parents=True)
        tmp = caminho.with_suffix(".novo")
        tmp.write_text(json.dumps(lista, ensure_ascii=False), encoding="utf8")
        tmp.replace(caminho)
    return lista


def linha(pai):
    area = ctk.CTkFrame(pai, fg_color="transparent")
    area.pack(fill="x", padx=12, pady=6)
    return area


def botao(pai, nome, acao, principal=False):
    item = ui.botao(pai, text=nome, command=acao, principal=principal,
                    height=34, width=ui.tamanho_px(118))
    item.pack(side="left", padx=(0, 8))
    return item


def janela(app, titulo, legenda):
    j = ui.nova_janela(app, titulo, 920, 690)
    ui.texto(j, titulo, 22, negrito=True).pack(anchor="w", padx=21, pady=(16, 7))
    corpo = ctk.CTkScrollableFrame(j, fg_color=ui.PAINEL)
    corpo.pack(fill="both", expand=True, padx=16, pady=(0, 16))
    frase(corpo, legenda, ui.SUAVE)
    return j, corpo


def exportar(j, chave, totais, diferencas):
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill, Font
    destino = filedialog.asksaveasfilename(parent=j, defaultextension=".xlsx",
        initialfile="Comparacao.xlsx", filetypes=[("Excel", "*.xlsx")])
    if not destino:
        return
    try:
        livro = Workbook()
        aba = livro.active
        aba.title = "Mudanças"
        aba.append(["Situação", chave, "Coluna", "Antes", "Depois"])
        for item in diferencas:
            aba.append(item)
        resumo = livro.create_sheet("Registros")
        resumo.append(["Resultado", "Quantidade"])
        for k, v in totais.items():
            resumo.append([k, v])
        for planilha in livro:
            planilha.freeze_panes = "A2"
            planilha.auto_filter.ref = planilha.dimensions
            for coluna in planilha.columns:
                planilha.column_dimensions[coluna[0].column_letter].width = 30
                for celula in coluna:
                    if celula.data_type in ("f", "e"):
                        celula.data_type = "s"
                coluna[0].fill = PatternFill("solid", fgColor="172947")
                coluna[0].font = Font(color="FFFFFF", bold=True)
        with open(destino, "xb") as saida:
            livro.save(saida)
        messagebox.showinfo("Comparação", "Arquivo salvo em " + destino, parent=j)
    except FileExistsError:
        messagebox.showerror("Escolha outro nome", "Para proteger os originais, use um nome novo.", parent=j)
    except Exception as erro:
        messagebox.showerror("Falha ao salvar", str(erro), parent=j)


def conferir_referencia(referencia, atual, chave):
    """A referência exige um ID único. Na base em análise, repetições são avisos."""
    if any(chave not in df or not df.columns.is_unique for df in (referencia,atual)):
        raise ValueError("Escolha uma coluna de identificação comum.")
    comuns = [c for c in referencia if c in atual and c!=chave]
    if not comuns:
        raise ValueError("Não há campos em comum além da chave. Confira as abas escolhidas.")
    esperado = {}
    for linha in referencia.to_dict(orient="records"):
        codigo = texto(linha[chave]).strip()
        if not codigo or codigo in esperado:
            raise ValueError("Na referência, o identificador precisa estar preenchido e ser único.")
        esperado[codigo] = linha
    if not esperado:
        raise ValueError("A referência está vazia.")
    codigos = atual[chave].map(texto).str.strip()
    repetidos = set(codigos[codigos.duplicated()])
    observados = set()
    itens = []
    divergentes = 0
    def equivalente(x):
        import re
        # Uma data ISO à meia-noite e a mesma data sem hora descrevem o mesmo dia.
        return re.sub(r"^(\d{4}-\d{2}-\d{2}) 00:00:00$", r"\1", texto(x))
    for pos,(codigo,valores) in enumerate(zip(codigos,atual.itertuples(index=False,name=None)),1):
        registro = dict(zip(atual.columns,valores))
        antes = len(itens)
        observados.add(codigo)
        if codigo in repetidos and codigo:
            itens.append((f"ID repetido • {pos}",codigo,chave,codigo,codigo))
        if not codigo or codigo not in esperado:
            itens.append((f"Sem referência • {pos}",codigo,chave,"",codigo))
        else:
            for c in comuns:
                a,b = esperado[codigo][c],registro[c]
                if equivalente(a)!=equivalente(b):
                    itens.append((f"Diferença • {pos}",codigo,c,texto(a),texto(b)))
        divergentes += len(itens)>antes
    ausentes = [k for k in esperado if k not in observados]
    itens.extend(("Ausente",k,chave,k,"") for k in ausentes)
    for c in referencia:
        if c not in atual:
            itens.append(("Coluna ausente","",c,"",""))
    for c in atual:
        if c not in referencia:
            itens.append(("Coluna nova","",c,"",""))
    return {"Linhas verificadas":len(atual),"Para revisar":divergentes,
            "IDs ausentes":len(ausentes)},itens


def comparar_tela(app):
    if app.dados is None:
        return messagebox.showinfo("Comparar", "Abra primeiro a versão atual da planilha.", parent=app)
    caminho = filedialog.askopenfilename(title="Selecione uma versão anterior ou a base de referência", parent=app, filetypes=leitura.FILTROS)
    if not caminho:
        return
    try:
        abas = ui.processar(app, "Lendo a referência", lambda: leitura.listar_tabelas(caminho))
    except Exception as erro:
        return messagebox.showerror("Arquivo anterior", str(erro), parent=app)
    j, area = janela(app, "Comparar versões", "Anterior  /  " + Path(caminho).name +
        "\nAtual  /  " + ", ".join(app.arquivos_ativos) +
        "\nA comparação considera o texto das colunas comuns. Confira a aba, a base e o identificador único.")
    topo = linha(area)
    aba = ui.menu(topo, values=abas or ["Arquivo inteiro"], width=200)
    aba.pack(side="left", padx=(0, 12))
    bases = {"Atual antes da limpeza": app.dados}
    if app.dados_limpos is not None:
        bases["Atual após limpeza"] = app.dados_limpos
    origem = ui.menu(topo, values=list(bases), width=210)
    origem.pack(side="left", padx=(0, 12))
    opcoes = linha(area)
    painel = ctk.CTkFrame(area, fg_color=ui.PAINEL)
    painel.pack(fill="x")

    def limpar(*_):
        for controle in (*opcoes.winfo_children(), *painel.winfo_children()):
            controle.destroy()

    def ler():
        limpar()
        try:
            nome_aba = aba.get() if abas else ""
            df, _ = ui.processar(app, "Lendo a tabela de referência", lambda: leitura.ler_arquivo(caminho,nome_aba))
            atual = bases[origem.get()]
            # Diferenças são exportáveis. Nunca use as declarações pessoais como chave ou campo.
            from scripts.inclusao import existentes
            if existentes(df) or existentes(atual):
                df = df.drop(columns=existentes(df))
                atual = atual.drop(columns=existentes(atual))
                frase(painel, "Campos autodeclarados excluídos da comparação.", ui.ALERTA)
            campos = [c for c in df if c in atual]
            if not campos:
                raise ValueError("Não há colunas em comum. Confira a aba escolhida.")
        except Exception as erro:
            return messagebox.showerror("Confira as bases", str(erro), parent=j)
        ui.texto(opcoes, "Identificador").pack(side="left", padx=8)
        chave = ui.menu(opcoes, values=campos, width=220)
        chave.pack(side="left", padx=12)

        def mostrar(referencia=False):
            for item in painel.winfo_children():
                item.destroy()
            campo = chave.get()
            try:
                conferir = conferir_referencia if referencia else comparar
                totais, mudancas = ui.processar(app,"Verificando os registros",lambda: conferir(df, atual, campo))
            except ValueError as erro:
                return frase(painel, str(erro), ui.ALERTA)
            frase(painel, "     /     ".join(f"{k}   {v}" for k, v in totais.items()), ui.CIANO, True)
            if referencia:
                frase(painel, "Antes = referência. Depois = base atual. O número após o ponto indica a posição "
                             "do registro atual, começando em 1. Confira as diferenças antes de alterar a cópia.")
            frase(painel, f"{len(mudancas)} diferenças de linha, célula ou coluna. Prévia de até 500. "
                          "O Excel contém todas as diferenças e pode conter dados pessoais.")
            tabela(painel, [("Situação", 133), (campo, 135), ("Campo", 143), ("Antes", 163),
                            ("Depois", 163)], mudancas[:500], 9)
            botao(linha(painel), "Salvar comparação em Excel", lambda: exportar(j, campo, totais, mudancas))
        chave.configure(command=lambda _: [x.destroy() for x in painel.winfo_children()])
        botao(opcoes, "Comparar", mostrar, True)
        botao(opcoes, "Validar com referência", lambda: mostrar(True))

    aba.configure(command=limpar)
    origem.configure(command=limpar)
    botao(topo, "Ler colunas", ler)
    ler()
    return j


def faixa_revisao(pai, revisao, acao):
    """Aviso na tela, sem copiar nomes ou valores para o relatório compartilhável."""
    faixa = ctk.CTkFrame(pai, fg_color=ui.PAINEL, corner_radius=9,
                          border_color=ui.LARANJA, border_width=1)
    faixa.columnconfigure(0, weight=1)
    rotulo = ui.texto(faixa, revisao.titulo + "  ·  Os resultados podem variar.",
                      13, ui.LARANJA, True, anchor="w", justify="left", width=1, wraplength=320)
    rotulo.grid(row=0, column=0, sticky="ew", padx=12, pady=(7, 0))
    detalhe = ui.texto(faixa, revisao.resumo, 12, ui.TEXTO, anchor="w", justify="left", width=1, wraplength=320)
    detalhe.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 7))
    def largura(e):
        limite = max(118, int(rotulo.winfo_width() / faixa._get_widget_scaling()) - 5)
        for label in (rotulo, detalhe):
            if label.cget("wraplength") != limite:
                label.configure(wraplength=limite)
    rotulo.bind("<Configure>", largura, add="+")
    ui.botao(faixa, text="Conferir linhas", command=acao, width=ui.tamanho_px(123),
             height=34).grid(row=0, column=1, rowspan=2, padx=(0, 10), pady=8)
    return faixa


def pendencias(app, *, indices=None, pai=None, retirar=None):
    """Paginação local. No relatório e na exportação a central fica em modo de consulta."""
    if getattr(app, "ocupado", False):
        return
    if app.dados_limpos is None:
        return messagebox.showinfo("Central", "Use Limpar para calcular as ocorrências.", parent=app)
    consulta = pai is not None
    if not consulta and indices is None and app.dados_exportar is not None:
        indices = app.dados_exportar.index
    instrucao = ("Para corrigir, volte à prévia e clique em Conferir linhas." if consulta else
                 "As correções atualizam a cópia de trabalho e limpam os filtros de exportação. "
                 "O arquivo original permanece intacto.")
    # Mostre o aviso logo no primeiro desenho. Em telas pequenas ou ampliadas
    # a rolagem continua disponível para chegar aos comandos inferiores.
    j = ui.nova_janela(app, "Central de inconsistências", 920, 740)
    carregando = tk.Label(j, text="Carregando avisos…", fg=ui.TEXTO, bg=ui.FUNDO,
                          font=("Segoe UI", -ui.tamanho_px(16), "bold"))
    carregando.place(relx=.5,rely=.5,anchor="center")
    j.update_idletasks()
    ui.texto(j,"Central de inconsistências",22,negrito=True).pack(anchor="w",padx=21,pady=(12,5))
    escala = j._get_window_scaling()
    if (j.winfo_screenheight() - 90 >= 740 * escala and
            j.winfo_screenwidth() - 30 >= 920 * escala and ui.TAMANHO == 100):
        area = ctk.CTkFrame(j,fg_color=ui.PAINEL)
        j.minsize(920,740)
    else:
        area = ctk.CTkScrollableFrame(j,fg_color=ui.PAINEL)
    area.pack(fill="both",expand=True,padx=16,pady=(0,12))
    frase(area,instrucao,ui.SUAVE)
    if pai is not None:
        j.transient(pai)
        def devolver(e):
            if e.widget == j and pai.winfo_exists():
                pai.grab_set()
                pai.focus_set()
        j.bind("<Destroy>", devolver, add="+")
    todos = "Todos os motivos"
    historico = []
    pagina = 0
    tamanho = 100
    indice = None
    itens = []
    lote = []
    grupo = None
    grupos = {}
    modo_lote = None

    def origem(i):
        fonte = app.origens_linha.get(i, {})
        arquivo = app.arquivos_ativos[0] if len(app.arquivos_ativos) == 1 else "Tabela"
        return fonte.get("arquivo", arquivo), fonte.get("linha", i+2)

    def selecionado():
        escolha = grade.selection()
        return lote[grade.index(escolha[0])] if escolha and lote else (None,)*4

    def preencher(*_):
        i,c,aviso,g = selecionado()
        if i is None:
            return
        arq, numero = origem(i)
        detalhe.configure(text=f"{arq}  ·  linha {numero}  ·  {c}\n{aviso}")
        dica.configure(text=qualidade.ORIENTACOES[g][1])
        if not consulta:
            campo.configure(state="normal")
            campo.delete(0, "end")
            if c in app.dados:
                campo.insert(0, texto(app.dados.at[i,c]))
            else:
                campo.configure(state="disabled")

    def exibir(delta=0):
        nonlocal pagina, lote
        ultima = max(0,(len(itens)-1)//tamanho)
        pagina = min(max(pagina+delta,0),ultima)
        lote = itens[pagina*tamanho:(pagina+1)*tamanho]
        status.configure(text=(f"{qualidade.numero(len(itens))} aviso(s) em "
            f"{qualidade.numero(indice.linhas[grupo])} linha(s)  ·  Página {pagina+1} de {ultima+1}"
            if itens else "Nenhuma ocorrência em aberto para as regras escolhidas."))
        anterior.configure(state="normal" if pagina else "disabled")
        proxima.configure(state="normal" if pagina < ultima else "disabled")
        # Um clique substitui somente os registros visíveis. A grade e os filtros ficam.
        grade.delete(*grade.get_children())
        for pos,(i,c,motivo,_) in enumerate(lote):
            grade.insert("", "end", values=(*origem(i),c,motivo), tags=("par",) if pos%2 else ())
        if lote:
            primeiro = grade.get_children()[0]
            grade.selection_set(primeiro)
            grade.focus(primeiro)
            grade.yview_moveto(0)
            preencher()

    def filtrar(nome):
        nonlocal grupo, itens, pagina
        grupo, pagina = grupos.get(nome), 0
        itens = indice.todos if grupo is None else indice.grupos[grupo]
        exibir()
        if modo_lote is not None:
            alternar("Corrigir em lote")

    def atualizar(mensagem=""):
        nonlocal indice, grupos, itens, grupo
        revisao = app.revisao_atual
        if indices is None and revisao.indice is not None:
            indice = revisao.indice
        else:
            # Histórico antigo ou subconjunto do relatório. Calcule apenas uma vez.
            selecao = app.dados_limpos.index if indices is None else indices
            motivos = app.motivos
            indice = ui.processar(app, "Carregando avisos",
                lambda: qualidade.avaliar(motivos, selecao, indexar=True).indice)
            if indices is None:
                revisao.indice = indice
        grupos = {qualidade.ORIENTACOES[g][0]:g for g in indice.grupos}
        if grupo not in indice.grupos:
            grupo = None
        itens = indice.todos if grupo is None else indice.grupos[grupo]
        filtro.configure(values=[todos, *sorted(grupos)])
        filtro.set(todos if grupo is None else qualidade.ORIENTACOES[grupo][0])
        if not consulta:
            voltar.configure(state="normal" if historico else "disabled")
            abas.configure(state="normal" if itens else "disabled")
            abas.set("Por linha")
        retorno.configure(text=mensagem)
        alternar("Por linha")
        exibir()

    def guardar(antes):
        historico.append(antes)
        del historico[:-10]

    def aplicar():
        i,c,_,_ = selecionado()
        if c not in app.dados:
            return
        novo = campo.get()
        if not novo and not messagebox.askyesno("Esvaziar", "Deixar esta célula vazia?", parent=j):
            return
        antes = app.dados
        if app.corrigir_celula(i,c,novo):
            guardar(antes)
            atualizar("Alteração aplicada. Confira os avisos restantes.")

    def desfazer():
        if historico and app.limpar_dados(silencioso=True, restaurar=historico[-1]):
            historico.pop()
            atualizar("Última alteração desfeita.")

    def excluir_do_painel():
        i,_,_,_ = selecionado()
        if i is None:
            return
        arq, numero = origem(i)
        if messagebox.askokcancel("Retirar do painel", f"{arq}  ·  linha {numero}\n"
                "Retirar esta linha inteira somente deste painel e de seus relatórios? "
                "O Excel continua intacto. Use Reincluir para desfazer.", parent=j, default="cancel"):
            j.destroy()
            retirar(i)

    def alternar(aba):
        nonlocal modo_lote
        modo_anterior = modo_lote is not None
        if modo_anterior:
            modo_lote.destroy()
            modo_lote = None
        por_linha.pack_forget()
        if not itens:
            return
        if aba == "Por linha":
            por_linha.pack(fill="x")
            if modo_anterior:
                exibir()
        else:
            anterior.configure(state="disabled")
            proxima.configure(state="disabled")
            status.configure(text=f"{qualidade.numero(len(itens))} aviso(s)  ·  Todas as páginas do filtro")
            modo_lote = ctk.CTkFrame(area,fg_color=ui.PAINEL)
            modo_lote.pack(fill="x")
            _aba_lote(modo_lote, app, j, itens, selecionado(), origem, guardar, atualizar)

    topo = linha(area)
    if not consulta:
        abas = ctk.CTkSegmentedButton(topo, values=["Por linha","Corrigir em lote"],
                    command=alternar, font=ui.fonte(14,True), height=36,
                    fg_color=ui.BORDA, text_color=ui.TEXTO, unselected_color=ui.CAMPO,
                    unselected_hover_color=ui.HOVER, selected_color=ui.ATIVO, selected_hover_color=ui.HOVER)
        abas.nome_acessivel = "Forma de correção"
        abas.pack(side="left",padx=(0,14))
        voltar = botao(topo, "Desfazer", desfazer)
    botao(topo, "Fechar", j.destroy)
    retorno = frase(area,"",ui.VERDE,True)
    nav = linha(area)
    filtro = ui.menu(nav,values=[todos],width=ui.tamanho_px(244),command=filtrar)
    filtro.nome_acessivel = "Filtrar por motivo"
    filtro.pack(side="left",padx=(0,10))
    anterior = botao(nav, "Anterior", lambda: exibir(-1))
    proxima = botao(nav, "Próxima", lambda: exibir(1))
    status = frase(area, "Carregando avisos…", ui.CIANO, True)
    por_linha = ctk.CTkFrame(area,fg_color=ui.PAINEL)
    grade = tabela(por_linha,[("Origem",208),("Linha",70),("Campo",156),("Motivo",350)],[],6)
    grade.bind("<<TreeviewSelect>>", preencher)
    detalhe = frase(por_linha,"Escolha a linha com as setas ou com o mouse.")
    dica = frase(por_linha,"",ui.LARANJA,True)
    edicao = linha(por_linha)
    if not consulta:
        campo = ui.entrada(edicao,placeholder_text="Novo valor")
        campo.pack(side="left",fill="x",expand=True,padx=(0,10))
        campo.nome_acessivel = "Valor corrigido"
        botao(edicao,"Corrigir e validar",aplicar,True)
    elif retirar is not None:
        botao(edicao,"Retirar do painel",excluir_do_painel)
    atualizar()
    carregando.destroy()
    return j


def _aba_lote(area, app, j, itens, selecionado, origem, guardar, atualizar):
    """Valida a cópia antes da confirmação. Mudar a regra invalida a prévia."""
    i, c, motivo, _ = selecionado
    ajustavel = c in app.dados and app.tipos_colunas.get(c) != "CPF"
    estado = {}
    tipos = {nome: app.tipos_colunas[nome] for nome, marcada in app.colunas_escolhidas.items() if marcada.get()}
    dados = app.dados
    limpos, motivos = app.dados_limpos, app.motivos
    totais = tk.BooleanVar(j,False)
    limpar_ilegiveis = tk.BooleanVar(j,False)
    troca = tk.StringVar(j,"")

    def invalidar(*_):
        estado.clear()
        for filho in resultado.winfo_children():
            filho.destroy()
        resumo.configure(text="Aplicar tudo verifica o lote e pede confirmação. Para ver os exemplos primeiro, use Ver prévia.")

    def liberar(e):
        if e.widget == area:
            estado.clear()
            if rastreio:
                troca.trace_remove("write", rastreio)
    # CTkFrame.bind escuta o canvas interno. O descarte é do quadro inteiro.
    tk.Misc.bind(area,"<Destroy>",liberar,add="+")

    def mudar(modo):
        invalidar()
        automatico.pack_forget()
        repetidos.pack_forget()
        (automatico if modo == correcoes.AUTO else repetidos).pack(fill="x")

    def prever():
        invalidar()
        regra, novo, ordem_data, calcular = modo.get(), troca.get(), ordem.get(), totais.get()
        esvaziar = limpar_ilegiveis.get()
        def montar():
            if regra == correcoes.IGUAIS:
                return correcoes.substituir(dados,tipos,itens,selecionado,novo)
            return correcoes.sugerir(dados,limpos,tipos,motivos,itens,ordem=ordem_data,totais=calcular,
                                      limpar_ilegiveis=esvaziar)
        try:
            plano = ui.processar(app,"Preparando as correções",montar)
        except ValueError as erro:
            resumo.configure(text=str(erro))
            return
        if not plano:
            resumo.configure(text=correcoes.orientar(itens,tipos))
            return
        preparado = app.limpar_dados(silencioso=True,alteracoes=plano,simular=True)
        if preparado is None:
            return
        _, teste, revisao, _ = preparado
        if regra == correcoes.IGUAIS and any((i,c) in teste.motivos and
                any(m.startswith(("Data impossível","Data ambígua","Valor não reconhecido","Moeda ausente",
                                  "Salário inválido","E-mail com","Telefone fora")) for m in teste.motivos[i,c])
                for i,c in plano):
            resumo.configure(text="O novo valor ainda apresenta erro. Confira o tipo e o formato da coluna.")
            return
        removidas = len(limpos.index.difference(teste.dados.index))
        n = len(plano)
        alertas = sum(revisao.contagem.values())
        mensagem = (f"{qualidade.numero(n)} célula(s) em {qualidade.numero(len({k[0] for k in plano}))} linha(s). "
                    f"Após a limpeza, a base terá {qualidade.numero(alertas)} aviso(s).")
        vazias = sum(v == "" for v in plano.values())
        if vazias:
            mensagem += f" {qualidade.numero(vazias)} campo(s) ilegível(is) ficarão em branco. Lacunas podem continuar sinalizadas."
        if removidas:
            mensagem += f" A limpeza também removerá {removidas} linha(s) antes presentes."
        resumo.configure(text=mensagem)
        from itertools import islice
        # Mostre o resultado real da validação, inclusive datas formatadas e duplicatas.
        exemplos = [(*origem(idx),col,texto(dados.at[idx,col]) or "(vazio)",
                     (texto(teste.dados.at[idx,col]) or "(vazio)") if idx in teste.dados.index else "(linha removida)")
                    for idx,col in islice(plano,20)]
        frase(resultado,f"Amostra de {len(exemplos)} de {qualidade.numero(n)} alterações. O lote inclui todas as páginas do filtro.")
        tabela(resultado,[("Origem",156),("Linha",72),("Campo",155),("Antes",180),("Depois",180)],exemplos,3)
        estado.update(preparado=preparado,mensagem=mensagem,n=n)

    def aplicar():
        if app.dados is not dados or app.motivos is not motivos:
            invalidar()
            return messagebox.showinfo("Seleção alterada","Reabra a central para atualizar a seleção.",parent=j)
        # O clique direto segue a mesma validação da prévia manual. Alterar
        # qualquer opção descarta o resultado antigo antes de confirmar.
        if not estado:
            prever()
            if not estado:
                return messagebox.showinfo("Conferir o lote",resumo.cget("text"),parent=j)
            j.update_idletasks()
        if not messagebox.askokcancel("Aplicar correções em lote",estado["mensagem"] +
                "\n\nAplicar todas as alterações previstas na cópia de trabalho? "
                "Use Desfazer nesta janela para reverter o lote.",parent=j,default="cancel"):
            return
        n = estado["n"]
        if app._receber_limpeza(*estado["preparado"]):
            guardar(dados)
            atualizar(f"Lote aplicado a {qualidade.numero(n)} célula(s). Desfazer reverte o lote inteiro.")

    faixa = linha(area)
    modo = ui.menu(faixa, values=[correcoes.AUTO,correcoes.IGUAIS] if ajustavel else [correcoes.AUTO],
                   width=ui.tamanho_px(222),command=mudar)
    modo.nome_acessivel = "Regra do lote"
    modo.pack(side="left",padx=(0,12))
    botao(faixa,"Ver prévia",prever)
    botao(faixa,"Aplicar tudo",aplicar,True)
    opcoes = ctk.CTkFrame(area,fg_color=ui.PAINEL)
    opcoes.pack(fill="x")
    automatico = ctk.CTkFrame(opcoes,fg_color=ui.PAINEL)
    frase(automatico,"Corrige formatos de datas e números em todas as páginas do filtro. "
          "CPFs inválidos exigem a conferência do documento.",ui.SUAVE)
    datas = linha(automatico)
    ui.texto(datas,"Datas ambíguas").pack(side="left",padx=(0,12))
    ordem = ui.menu(datas,values=list(correcoes.ORDENS),width=ui.tamanho_px(200),command=invalidar)
    ordem.nome_acessivel = "Ordem das datas ambíguas"
    ordem.pack(side="left")
    if not any(aviso.startswith("Data ambígua") for _,_,aviso,_ in itens):
        datas.pack_forget()
    if all(correcoes._campos_total(tipos)):
        ui.caixa(automatico,text="Preencher totais vazios com quantidade × preço unitário",
                 variable=totais,command=invalidar).pack(anchor="w",padx=14,pady=3)
        frase(automatico,"Marque apenas se não houver descontos, frete ou impostos a acrescentar.",ui.LARANJA)
    if any(correcoes.pode_limpar(tipos.get(col),aviso,col) for _,col,aviso,_ in itens):
        ui.caixa(automatico,text="Deixar em branco campos ilegíveis e marcadores de erro",
                 variable=limpar_ilegiveis,command=invalidar).pack(anchor="w",padx=14,pady=4)
    repetidos = ctk.CTkFrame(opcoes,fg_color=ui.PAINEL)
    rastreio = None
    if ajustavel:
        valor = texto(dados.at[i,c]) or "(vazio)"
        frase(repetidos,f"{c}   ·   {motivo}\nA troca vale apenas para o mesmo campo, motivo e valor de origem.",ui.SUAVE)
        substituir = linha(repetidos)
        ui.texto(substituir,"Trocar "+valor[:32]+" por",wraplength=ui.tamanho_px(290)).pack(side="left",padx=(0,12))
        entrada = ui.entrada(substituir,textvariable=troca)
        entrada.nome_acessivel = "Novo valor para as ocorrências iguais"
        entrada.pack(side="left",fill="x",expand=True)
        rastreio = troca.trace_add("write",invalidar)
    resumo = frase(area,"",ui.LARANJA,True)
    resultado = ctk.CTkFrame(area,fg_color=ui.PAINEL)
    resultado.pack(fill="x")
    mudar(correcoes.AUTO)


def abrir(app):
    j, area = janela(app, "Ferramentas", "Ações para a planilha atual. Use F4 para salvar um perfil ou marcar um favorito.")

    def executar(acao):
        j.destroy()
        acao(app)

    def opcao(nome, descricao, acao):
        quadro = ui.painel(area)
        quadro.pack(fill="x", padx=8, pady=6)
        botao(linha(quadro), nome, lambda: executar(acao))
        frase(quadro, descricao, ui.SUAVE)
    opcao("Comparar versões", "Compare por ID ou valide as linhas com um cadastro de referência.", comparar_tela)
    opcao("Central de inconsistências", "Corrija uma linha ou aplique várias correções de uma vez.", pendencias)
    opcoes_extras(app, opcao)
    salvos = {p["nome"]: p for p in perfis.listar_perfis()}
    for nome in favoritos():
        if nome not in salvos:
            continue
        perfil = salvos[nome]

        def usar(a, p=perfil):
            if a.dados is None:
                return messagebox.showinfo("Favoritos", "Abra uma planilha para usar este perfil.", parent=a)
            if set(p["tipos"]) != set(a.dados.columns) or (p["aba"] and p["aba"] != a.rotulo_aba.get()):
                return messagebox.showwarning("Confira o perfil", "A estrutura ou a aba mudou. "
                                              "Use F4 para comparar as colunas e confirmar.", parent=a)
            a.aplicar_perfil(p, {c: c for c in p["tipos"]})
            a.limpar_dados()

        opcao("★  " + nome, f'{perfil["modelo"]}  ·  Aplicar e limpar com {sum(perfil["regras"].values())} regras', usar)
    return j


def opcoes_extras(app, opcao):
    from scripts import inclusao, monitor, integracao
    opcao("Integração com sistemas", "Leia arquivos de largura fixa ou gere um exemplo de layout JSON.", integracao.abrir)
    ativo = getattr(app, "worker_monitor", None)
    opcao("Automação por pasta" + ("   ·   ativa" if ativo and ativo.is_alive() else ""),
          "Inicie ou pare a limpeza de arquivos novos com um perfil salvo.", monitor.abrir)
    if app.dados is not None and app.rotulo_tipo_relatorio.get() in inclusao.MODELOS:
        opcao("Dados autodeclarados", "Deseja incluir nome social, pronomes ou cor ou raça na cópia?", inclusao.abrir)
