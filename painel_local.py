"""Fase 2 • Indicadores e revisão dentro da janela, mesmo sem Power BI."""
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from scripts import teclado, visual as ui
from scripts.compartilhar import preparar_copia, salvar_copia
from scripts.indicadores import analisar, formatar
from scripts.relatorio_html import salvar_html
from scripts.revisao import base_painel, comparar
from scripts.series_sgs import COLUNA, formatar_medida


def tabela(pai, colunas, linhas, altura=6):
    """A tabela deixa os números disponíveis mesmo sem o gráfico ou as cores."""
    caixa = tk.Frame(pai, bg=ui.PAINEL)
    caixa.pack(fill="x", padx=12, pady=(4, 10))
    caixa.columnconfigure(0, weight=1)
    ids = [f"c{i}" for i in range(len(colunas))]
    grade = ttk.Treeview(caixa, columns=ids, show="headings", height=altura, style="Dados.Treeview")
    grade.tag_configure("par", background=ui.PAR)
    for chave, (nome, largura) in zip(ids, colunas):
        grade.heading(chave, text=nome, anchor="w")
        grade.column(chave, width=round(ui.tamanho_px(largura) * pai._get_widget_scaling()), minwidth=64)
    for i, linha in enumerate(linhas):
        grade.insert("", "end", values=linha, tags=("par",) if i % 2 else ())
    vertical = ttk.Scrollbar(caixa, orient="vertical", command=grade.yview)
    horizontal = ttk.Scrollbar(caixa, orient="horizontal", command=grade.xview)
    grade.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    grade.grid(row=0, column=0, sticky="ew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    return grade


def frase(pai, texto, cor=None, titulo=False):
    """Adapta o texto à largura da janela, inclusive com ampliação."""
    fundo = pai.cget("fg_color")
    escala = pai._get_widget_scaling()
    fonte = ("Segoe UI", -round(ui.tamanho_px(15 if titulo else 13) * escala),
             "bold" if titulo else "normal")
    item = tk.Label(pai, text=texto, font=fonte, fg=cor or ui.TEXTO, justify="left",
                    bg=ui.FUNDO if fundo == "transparent" else fundo,
                    anchor="w", width=1, wraplength=ui.tamanho_px(480))
    item.pack(fill="x", padx=14, pady=(7 if titulo else 2, 4))
    def ajustar(evento):
        largura = evento.width - 6
        if largura > 60 and largura != int(item.cget("wraplength")):
            item.configure(wraplength=largura)
    item.bind("<Configure>", ajustar, add="+")
    return item


class Painel:
    """Mantém os filtros separados dos dados limpos e da planilha exportada."""

    def __init__(self, app):
        self.app = app
        self.tipo = app.rotulo_tipo_relatorio.get()
        self.dados = base_painel(app)
        self.resumo = dict(antes=len(app.dados), depois=len(app.dados_limpos),
                           removidas=len(app.excluidas), ocorrencias=len(app.linhas_problema))
        self.janela = ui.nova_janela(app, f"Relatório de {self.tipo}", 1040, 785)
        self.estreito = self.janela.winfo_screenwidth() / app._get_window_scaling() < ui.tamanho_px(940)
        self.graficos = tk.BooleanVar(master=self.janela, value=True)
        self.pagina = 0
        self.atalhos = {}
        topo = ctk.CTkFrame(self.janela, fg_color=ui.PAINEL, corner_radius=0)
        topo.pack(fill="x")
        ui.texto(topo, f"Relatório   /   {self.tipo}", 18, ui.TEXTO, True).pack(side="left", padx=20, pady=12)
        ui.botao(topo, text="Fechar", width=ui.tamanho_px(86), command=self.janela.destroy).pack(side="right", padx=16)
        self.area = ctk.CTkScrollableFrame(self.janela, fg_color=ui.FUNDO, corner_radius=0,
                                           scrollbar_button_color=ui.BORDA)
        self.area.pack(fill="both", expand=True, padx=(8, 0))
        nav = ctk.CTkFrame(self.area, fg_color="transparent")
        nav.pack(fill="x", padx=6, pady=(12, 6))
        por_linha = 2 if self.estreito else 4
        for i, (nome, comando) in enumerate([
            ("Indicadores", self.indicadores), ("Antes e depois", self.revisao),
            ("Cópia sem CPF", self.compartilhar), ("Power BI", self.power_bi),
        ]):
            nav.columnconfigure(i % por_linha, weight=1, uniform="guias")
            botao = ui.botao(nav, text=nome, command=comando, width=40, height=36)
            botao.grid(row=i // por_linha, column=i % por_linha, sticky="ew", padx=4, pady=2)
            self.atalhos[nome] = botao
        self.corpo = ctk.CTkFrame(self.area, fg_color="transparent")
        self.corpo.pack(fill="x", padx=6, pady=(0, 16))
        self.janela.bind("<F2>", self.ler)
        self.indicadores()

    def abrir(self, secao):
        self.secao = secao
        for nome, botao in self.atalhos.items():
            escolhido = nome == secao
            botao.configure(fg_color=ui.CIANO if escolhido else ui.CAMPO,
                             text_color=ui.TINTA if escolhido else ui.TEXTO,
                             hover_color=ui.VERDE if escolhido else ui.HOVER)
        for filho in self.corpo.winfo_children():
            filho.destroy()
        self.area.master.yview_moveto(0)

    def ler(self, evento=None):
        # F2 usa uma caixa de texto nativa. Não lê CPFs ou valores brutos automaticamente.
        texto = [self.secao, teclado.descrever(self.janela)]
        grade = self.janela.focus_get()
        if isinstance(grade, ttk.Treeview) and grade.selection():
            valores = grade.item(grade.selection()[0], "values")
            texto += [f"{grade.heading(c, 'text')}  {v}" for c, v in zip(grade["columns"], valores)]
        elif self.secao == "Indicadores" and self.painel:
            texto += [f"{k}  {v}" for k, v in self.painel["cartoes"]] + self.painel["avisos"]
        else:
            texto.append(self.situacao())
        messagebox.showinfo("Leitura do relatório", "\n\n".join(texto), parent=self.janela)

    def situacao(self):
        r = self.resumo
        return (f"Limpeza completa    •    {r['antes']} linhas na origem    /    {r['depois']} após a limpeza"
                f"    /    {r['removidas']} removidas    /    {r['ocorrencias']} ocorrências")

    def power_bi(self):
        if COLUNA in self.dados.columns and self.tipo == "Genérico":
            if not messagebox.askyesno("Confira as séries no Power BI",
                    "O modelo genérico pode somar indicadores diferentes. Para manter as séries "
                    "separadas, use o relatório local ou o HTML. Quer continuar com o modelo genérico?",
                    parent=self.janela, default="no"):
                return
        if self.app.caminho_exportado is None or not self.app.caminho_exportado.is_file():
            messagebox.showinfo("Power BI Desktop", "Salve o Excel pelo botão Exportar. Em seguida, "
                                "volte a Relatório e escolha Power BI. Você já pode usar os indicadores locais.",
                                parent=self.janela)
            return
        self.janela.destroy()
        self.app.abrir_relatorio()

    def indicadores(self):
        self.abrir("Indicadores")
        faixa = ui.painel(self.corpo)
        faixa.pack(fill="x", padx=4, pady=4)
        self.menus = {}
        for i, (chave, nome) in enumerate([("periodo", "Período"), ("dimensao", "Agrupar por"),
                                           ("categoria", "Filtrar grupo")]):
            faixa.columnconfigure(i, weight=1, uniform="filtros")
            if chave == "categoria" and COLUNA in self.dados.columns:
                nome = "Filtrar série"
            ui.texto(faixa, nome, 12, ui.SUAVE, True).grid(row=0, column=i, sticky="w", padx=12, pady=(9, 3))
            item = ui.menu(faixa, width=55, values=["—"], command=lambda v, k=chave: self.atualizar(k))
            item.nome_acessivel = nome
            item.grid(row=1, column=i, sticky="ew", padx=10, pady=(0, 10))
            self.menus[chave] = item
        acoes = ctk.CTkFrame(faixa, fg_color="transparent")
        acoes.grid(row=2 if self.estreito else 0, column=0 if self.estreito else 3,
                   columnspan=3 if self.estreito else 1, rowspan=1 if self.estreito else 2, padx=9, pady=6)
        ui.botao(acoes, text="Limpar filtros", command=self.atualizar, width=ui.tamanho_px(110)).pack(side="left", padx=4)
        self.html = ui.botao(acoes, text="Salvar HTML", principal=True, command=self.salvar_relatorio,
                             width=ui.tamanho_px(114))
        self.html.pack(side="left", padx=4)
        self.faixa = ctk.CTkFrame(self.corpo, fg_color="transparent")
        self.faixa.pack(fill="x", padx=6, pady=(5, 0))
        ui.caixa(self.faixa, text="Gráficos", variable=self.graficos,
                 command=self.desenhar).pack(side="right", padx=8)
        self.contagem = ui.texto(self.faixa, "", 12, ui.SUAVE, True)
        self.contagem.pack(side="left", padx=5)
        self.resultado = ctk.CTkFrame(self.corpo, fg_color="transparent")
        self.resultado.pack(fill="x")
        self.atualizar()

    def atualizar(self, alterado=None):
        filtros = {k: m.get() for k, m in self.menus.items()} if alterado else {}
        if alterado == "dimensao":
            filtros.pop("categoria", None)
        self.painel = None
        try:
            p = analisar(self.dados, self.tipo, tipos=self.app.tipos_colunas, **filtros)
        except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
            for item in self.resultado.winfo_children():
                item.destroy()
            self.html.configure(state="disabled")
            self.contagem.configure(text="Confira os tipos das colunas.")
            frase(self.resultado, "Não foi possível calcular este painel. Confira datas e valores ou "
                  "selecione outro modelo de relatório.", ui.LARANJA)
            return
        self.painel = p
        for chave, lista, opcao in [("periodo", "periodos", ["Todos"]),
                                     ("dimensao", "dimensoes", []), ("categoria", "categorias", ["Todas"])]:
            menu = self.menus[chave]
            menu.configure(values=opcao + p[lista] or ["—"], state="normal" if p[lista] else "disabled")
            menu.set(p[chave] or "—")
        origem = "Excel exportado" if self.app.dados_exportar is not None else "Dados limpos"
        self.contagem.configure(text=f"{origem}    /    {p['linhas']} de {len(self.dados)} linhas")
        self.html.configure(state="normal")
        self.desenhar()

    def desenhar(self):
        p = self.painel
        if not p:
            return
        for item in self.resultado.winfo_children():
            item.destroy()
        cores = (ui.CIANO, ui.VERDE, ui.LILAS, ui.LARANJA)
        cards = ctk.CTkFrame(self.resultado, fg_color="transparent")
        cards.pack(fill="x", pady=(4, 2))
        n = 2 if self.estreito else 4
        for i, (nome, valor) in enumerate(p["cartoes"]):
            cards.columnconfigure(i % n, weight=1, uniform="cartoes")
            caixa = ui.painel(cards)
            caixa.grid(row=i // n, column=i % n, padx=4, pady=4, sticky="nsew")
            ui.texto(caixa, nome, 13, ui.SUAVE, True).pack(anchor="w", padx=15, pady=(10, 1))
            ui.texto(caixa, valor, 22 if len(valor) < 14 else 16, cores[i], True,
                     wraplength=ui.tamanho_px(194)).pack(anchor="w", padx=15, pady=(0, 10))
        info = ui.painel(self.resultado)
        info.pack(fill="x", padx=4, pady=4)
        frase(info, self.situacao(), ui.VERDE)
        for aviso in p["avisos"]:
            frase(info, aviso, ui.SUAVE)
        if not p["linhas"]:
            frase(info, "Sem linhas para esta seleção. Experimente limpar os filtros.", ui.LARANJA)
        grupos = ctk.CTkFrame(self.resultado, fg_color="transparent")
        grupos.pack(fill="x", pady=4)
        por_linha = 1 if self.estreito else 2
        for i, serie in enumerate(p["series"]):
            grupos.columnconfigure(i % por_linha, weight=1, uniform="grupos")
            quadro = ui.painel(grupos)
            quadro.grid(row=i // por_linha, column=i % por_linha,
                        sticky="nsew", padx=4, pady=3)
            cor = cores[2 * (i % 2)]
            frase(quadro, serie["titulo"], cor, True)
            if p.get("sgs"):
                linhas = [(d, formatar_medida(v)) for d, v in serie["itens"]]
                self.evolucao(quadro, serie["itens"], cor)
            else:
                linhas = [(k, formatar(v, serie["moeda"])) for k, v in serie["itens"]]
                if self.graficos.get():
                    self.barras(quadro, serie, cor)
            cabecalho = "Data" if p.get("sgs") else "Grupo"
            grade = tabela(quadro, [(cabecalho, 172), ("Resultado", 144)], linhas, min(6, len(linhas)))
            grade.nome_acessivel = serie["titulo"]
        frase(self.resultado, "Os filtros acima alteram apenas os indicadores e o HTML. "
              "A revisão considera a limpeza completa. O Power BI usa o Excel exportado.", ui.SUAVE)

    def evolucao(self, pai, itens, cor):
        """Desenha a série inteira em uma escala própria. A tabela guarda cada data."""
        pontos = [(datetime.strptime(d, "%d/%m/%Y").date(), v) for d, v in itens if d != "Sem data"]
        validos = [(d, v) for d, v in pontos if v is not None]
        if not validos:
            frase(pai, "Sem pares de data e valor válidos para o gráfico.", ui.LARANJA)
            return
        inicio, fim = pontos[0][0], pontos[-1][0]
        data, ultimo = validos[-1]
        frase(pai, f"{len(itens)} registros   •   {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}", ui.SUAVE)
        frase(pai, f"Último valor disponível   {formatar_medida(ultimo)} em {data:%d/%m/%Y}", cor)
        if not self.graficos.get():
            return
        menor, maior = min(v for _, v in validos), max(v for _, v in validos)
        frase(pai, f"Mínimo {formatar_medida(menor)}    /    Máximo {formatar_medida(maior)}", ui.SUAVE)
        tela = tk.Canvas(pai, height=ui.tamanho_px(114), width=1, bg=ui.PAINEL, highlightthickness=0)
        tela.pack(fill="x", padx=14, pady=6)

        def desenhar(evento):
            tela.delete("all")
            largura, altura = max(1, evento.width - 14), max(1, evento.height - 14)
            for parte in (0, .5, 1):
                y = 7 + parte * altura
                tela.create_line(7, y, 7 + largura, y, fill=ui.BORDA, dash=(4, 4))
            anterior = None
            for dia, medida in pontos:
                if medida is None:
                    anterior = None
                    continue
                x = 7 + largura * ((dia - inicio).days / (fim - inicio).days if inicio != fim else .5)
                y = 7 + altura * ((maior - medida) / (maior - menor) if maior != menor else .5)
                if anterior:
                    tela.create_line(*anterior, x, y, fill=cor, width=2)
                if not anterior or dia == data:
                    tela.create_oval(x - 3, y - 3, x + 3, y + 3, fill=cor, outline=cor)
                anterior = (x, y)
        tela.bind("<Configure>", desenhar)

    def barras(self, pai, serie, cor):
        # Módulo define o comprimento. O sinal permanece explícito, inclusive para estornos.
        itens = serie["itens"]
        maximo = max(abs(v) for _, v in itens) or 1
        k, v = max(itens, key=lambda par: abs(par[1]))
        nota = " O tamanho ignora o sinal." if any(v < 0 for _, v in itens) else ""
        if len(itens) > 5:
            nota += " Veja todos os grupos na tabela."
        frase(pai, f"Maior valor em módulo • {k} ({formatar(v, serie['moeda'])}).{nota}"
              if any(v < 0 for _, v in itens) else f"Maior valor • {k} ({formatar(v, serie['moeda'])}).{nota}", ui.SUAVE)
        for nome, valor in itens[:5]:
            linha = ctk.CTkFrame(pai, fg_color="transparent")
            linha.pack(fill="x", padx=14, pady=3)
            texto = nome if len(nome) <= 15 else nome[:14] + "…"
            ui.texto(linha, texto, 12, width=ui.tamanho_px(112), anchor="w").pack(side="left")
            ui.texto(linha, formatar(valor, serie["moeda"]), 12, negrito=True,
                     width=ui.tamanho_px(115), anchor="e").pack(side="right")
            barra = ctk.CTkProgressBar(linha, height=9, width=24, progress_color=cor, fg_color=ui.BORDA)
            barra.set(abs(valor) / maximo)
            barra.pack(fill="x", expand=True, padx=6, pady=5)


    def salvar_relatorio(self):
        if not messagebox.askokcancel(
            "Revisar antes de salvar",
            "O HTML inclui indicadores, grupos, filtros e contagens da limpeza. "
            "Alguns grupos podem identificar pessoas, como vendedores. Confira os nomes antes de compartilhar.\n\n"
            "Para criar um PDF, abra o HTML salvo no navegador e use Ctrl + P.",
            parent=self.janela, default="cancel",
        ):
            return
        self.salvar("html", lambda caminho: salvar_html(caminho, self.painel, self.resumo))

    def salvar(self, extensao, funcao):
        nome = "Resumo" if extensao == "html" else "Copia_para_revisar"
        arquivo = filedialog.asksaveasfilename(parent=self.janela, title="Escolha um nome novo",
            initialfile=f"{nome}_{self.tipo}.{extensao}", defaultextension=f".{extensao}",
            filetypes=[(extensao.upper(), f"*.{extensao}")])
        if not arquivo:
            return
        try:
            funcao(Path(arquivo))
        except FileExistsError:
            messagebox.showwarning("Escolha um nome novo", "Já existe um arquivo com esse nome. "
                                   "O arquivo anterior foi preservado.", parent=self.janela)
        except (OSError, ValueError, TypeError) as erro:
            messagebox.showerror("Não consegui gravar", f"Revise o destino e a extensão.\n{erro}",
                                 parent=self.janela)
        else:
            messagebox.showinfo("Arquivo criado", f"Salvo neste computador em\n{arquivo}", parent=self.janela)

    def revisao(self):
        self.abrir("Antes e depois")
        frase(self.corpo, self.situacao(), ui.VERDE, True)
        frase(self.corpo, "A comparação considera as colunas marcadas e a remoção de linhas inteiras, "
              "antes de qualquer filtro. As aspas mostram os espaços do texto. CPFs identificados ficam ocultos.", ui.SUAVE)
        opcoes = ui.painel(self.corpo)
        opcoes.pack(fill="x", padx=4, pady=8)
        frase(opcoes, "Desfazer uma regra na planilha inteira", ui.CIANO, True)
        self.regras = {nome: chave for chave, nome in self.app.rotulos_regras.items()
                       if self.app.opcoes_limpeza[chave].get()}
        if self.regras:
            linha = ctk.CTkFrame(opcoes, fg_color="transparent")
            linha.pack(fill="x", padx=12, pady=9)
            self.regra = ui.menu(linha, width=120, values=list(self.regras))
            self.regra.nome_acessivel = "Regra para desfazer"
            self.regra.pack(side="left", fill="x", expand=True)
            ui.botao(linha, text="Desfazer regra", command=self.desfazer, width=ui.tamanho_px(142)).pack(
                side="right", padx=(10, 0))
        else:
            frase(opcoes, "Todas as regras estão desmarcadas. Para reativá-las, volte à aba Limpeza.")
        if self.app.resumo_limpeza.get("datas_invalidas"):
            frase(self.corpo, "Data impossível ou desconhecida permanece pendente. O texto original fica "
                  "na cópia e a venda fica fora dos meses válidos. Confira a origem antes de corrigir.", ui.LARANJA)
        navegacao = ctk.CTkFrame(self.corpo, fg_color="transparent")
        navegacao.pack(fill="x", padx=12, pady=7)
        limite = len(self.app.dados)
        inicio = self.pagina * 25
        fim = min(inicio + 25, limite)
        ui.botao(navegacao, text="Anterior", width=ui.tamanho_px(95),
                 command=lambda: self.mover(-1), state="normal" if inicio else "disabled").pack(side="left")
        ui.botao(navegacao, text="Próximas", width=ui.tamanho_px(95),
                 command=lambda: self.mover(1), state="normal" if fim < limite else "disabled").pack(side="right")
        ui.texto(navegacao, f"Registros {min(inicio + 1, fim)} a {fim} de {limite}", 13, ui.SUAVE).pack(pady=4)
        linhas = list(comparar(self.app, inicio))
        if linhas:
            self.grade = tabela(self.corpo, [("Linha fonte", 108), ("Coluna", 135), ("Antes", 167),
                ("Depois", 167), ("Motivo ou pendência", 300)], linhas, min(11, len(linhas)))
            self.grade.nome_acessivel = "Alterações e pendências da limpeza"
            detalhe = frase(self.corpo, "Selecione uma alteração para ler o detalhe completo.", ui.SUAVE)
            def descrever(evento):
                selecao = self.grade.selection()
                if selecao:
                    valores = self.grade.item(selecao[0], "values")
                    detalhe.configure(text="   /   ".join(valores))
            self.grade.bind("<<TreeviewSelect>>", descrever)
        else:
            frase(self.corpo, "Não houve alterações ou pendências nestes registros.", ui.VERDE)

    def mover(self, direcao):
        self.pagina += direcao
        self.revisao()

    def desfazer(self):
        regra = self.regra.get()
        if messagebox.askyesno("Recalcular a partir do original?",
                f"Desmarcar “{regra}” e repetir a limpeza?\n\nO Excel já salvo permanece intacto. "
                "Filtros e ajustes da exportação atual serão descartados na tela. "
                "Para reativar a regra, marque-a na aba Limpeza.", parent=self.janela, default="no"):
            self.janela.destroy()
            self.app.opcoes_limpeza[self.regras[regra]].set(False)
            self.app.limpar_dados()

    def compartilhar(self):
        self.abrir("Cópia sem CPF")
        frase(self.corpo, "Confira os campos antes de salvar", ui.CIANO, True)
        frase(self.corpo, "A cópia usa os nomes de origem e as colunas marcadas. Mantém as linhas da "
              "exportação, se houver, e ignora os filtros dos indicadores. Guarda somente a aba Dados, "
              "sem o histórico de problemas ou as colunas de CPF identificadas.", ui.SUAVE)
        frase(self.corpo, "Nomes, e-mails e outros dados pessoais podem permanecer. Revise também os "
              "textos livres. Sequências de 11 dígitos, inclusive telefones, podem aparecer como [oculto].", ui.LARANJA)
        try:
            copia = preparar_copia(self.dados, self.app.tipos_colunas)
        except ValueError as erro:
            frase(self.corpo, str(erro), ui.LARANJA)
            return
        quadro = ui.painel(self.corpo)
        quadro.pack(fill="x", padx=4, pady=8)
        frase(quadro, f"{len(copia)} linhas   /   Selecione os campos da cópia", ui.VERDE, True)
        campos = {}
        for nome in copia.columns:
            marcado = tk.BooleanVar(master=self.janela, value=True)
            campos[nome] = marcado
            ui.caixa(quadro, text=nome, variable=marcado).pack(anchor="w", padx=15, pady=4)

        def gravar():
            escolhidos = [c for c, estado in campos.items() if estado.get()]
            if not escolhidos:
                messagebox.showinfo("Selecione um campo", "Marque pelo menos uma coluna.", parent=self.janela)
                return
            texto = f"{len(copia)} linhas. Campos incluídos\n\n" + "\n".join(escolhidos)
            if messagebox.askokcancel("Conferir a cópia", texto + "\n\nSalvar uma nova planilha?",
                                     parent=self.janela, default="cancel"):
                self.salvar("xlsx", lambda caminho: salvar_copia(caminho, copia[escolhidos]))

        ui.botao(self.corpo, text="Revisar e salvar cópia", command=gravar, principal=True,
                 height=38).pack(fill="x", padx=10, pady=8)
