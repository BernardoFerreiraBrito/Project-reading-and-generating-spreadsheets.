"""Rotinas da Fase 5. A comparação é feita pelos identificadores, nunca pela posição."""
import json
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
import customtkinter as ctk
from scripts import perfis, leitura, motor, visual as ui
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


def pendencias(app):
    if app.dados_limpos is None:
        return messagebox.showinfo("Central", "Use Limpar para calcular as ocorrências.", parent=app)
    j, area = janela(app, "Central de inconsistências",
        "Selecione uma ocorrência, confira a origem e escreva a correção. A alteração vale para a cópia "
        "de trabalho. Cada correção refaz a limpeza e descarta os filtros de exportação.")
    conteudo = ctk.CTkFrame(area, fg_color=ui.PAINEL)
    conteudo.pack(fill="x")
    desfazer = []

    def mostrar():
        for filho in conteudo.winfo_children():
            filho.destroy()
        itens = []
        for (i, c), avisos in app.motivos.items():
            fonte = app.origens_linha.get(i, {})
            itens.append((i, c, (fonte.get("arquivo", "Tabela"), fonte.get("linha", i + 2),
                            c, " · ".join(avisos))))
        frase(conteudo, f"{len(itens)} células para conferir", ui.CIANO, True)
        grade = tabela(conteudo, [("Origem", 208), ("Linha", 70), ("Campo", 156), ("Motivo", 350)],
                       [t[2] for t in itens], 9)
        detalhe = frase(conteudo, "Escolha a linha com as setas ou com o mouse.")
        edicao = linha(conteudo)
        campo = ui.entrada(edicao, placeholder_text="Novo valor")
        campo.pack(side="left", fill="x", expand=True, padx=(0, 10))
        campo.nome_acessivel = "Valor corrigido"

        def selecionado():
            return itens[grade.index(grade.selection()[0])] if grade.selection() else (None, None, None)

        def preencher(*_):
            i, c, info = selecionado()
            if i is None:
                return
            if c not in app.dados:
                detalhe.configure(text="Confira este registro na origem. O aviso envolve vários campos.")
                return
            valor = texto(app.dados.at[i, c])
            detalhe.configure(text=f"{info[0]}  /  linha {info[1]}  /  {c}  /  {valor or '(vazio)'}")
            campo.delete(0, "end")
            campo.insert(0, valor)

        def aplicar(voltar=False):
            if voltar:
                if not desfazer:
                    return
                i, c, novo = desfazer[-1]
            else:
                i, c, _ = selecionado()
                if c not in app.dados:
                    return
                novo = campo.get()
                if not novo and not messagebox.askyesno("Esvaziar", "Deixar esta célula vazia?", parent=j):
                    return
            antes = app.dados.at[i, c]
            if app.corrigir_celula(i, c, novo):
                if voltar:
                    desfazer.pop()
                else:
                    desfazer.append((i, c, antes))
                mostrar()

        grade.bind("<<TreeviewSelect>>", preencher)
        if itens:
            grade.selection_set(grade.get_children()[0])
            botao(edicao, "Corrigir e validar", aplicar, True)
        if desfazer:
            botao(edicao, "Desfazer", lambda: aplicar(True))
        if not itens:
            frase(conteudo, "Nenhuma ocorrência em aberto para as regras escolhidas.", ui.VERDE)
    mostrar()
    return j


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
    opcao("Central de inconsistências", "Confira e corrija as ocorrências por linha de origem.", pendencias)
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
