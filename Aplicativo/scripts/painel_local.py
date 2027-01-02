"""Indicadores e revisão dentro da janela com os dados da seleção."""
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from scripts import personalizar, teclado, visual as ui, modelos, qualidade, periodos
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
        self.alertas = qualidade.avaliar({}, ())
        self.omitidas = set()
        self.resumo = dict(antes=len(app.dados), depois=len(app.dados_limpos),
                           removidas=len(app.excluidas), ocorrencias=len(app.linhas_problema))
        if COLUNA in self.dados.columns:
            self.tipo = "Genérico"
        self.alto = ui.TEMA == "Alto contraste"
        self.padrao = ("Contraste" if self.alto else
                       "Azul e âmbar" if ui.TEMA.startswith("Daltonismo") else "Original")
        if not hasattr(app, "estilos_painel"):
            app.estilos_painel = {}
        self.estilo = app.estilos_painel.setdefault((self.tipo, ui.TEMA), {"paleta": self.padrao})
        self.tema = t = modelos.pintar(modelos.tema(self.tipo, self.alto), self.estilo["paleta"])
        self.janela = ui.nova_janela(app, t["titulo"], 1230, 855)
        self.janela.configure(fg_color=t["fundo"])
        self.estreito = self.janela.winfo_screenwidth() / app._get_window_scaling() < ui.tamanho_px(940)
        self.graficos = tk.BooleanVar(master=self.janela, value=True)
        self.pagina = 0
        self.atalhos = {}
        topo = ctk.CTkFrame(self.janela, fg_color=t["topo"], corner_radius=0)
        topo.pack(fill="x")
        marca = ctk.CTkFrame(topo, width=6, height=28, corner_radius=3, fg_color=t["cores"][0])
        marca.pack(side="left", padx=(18, 10))
        ui.texto(topo, t["titulo"], 21, t["chamada"], True).pack(side="left", pady=12)
        if not self.estreito:
            ui.texto(topo, "    /    Task automation project", 13, t["chamada"]).pack(side="left")
        ui.botao(topo, text="Fechar", width=ui.tamanho_px(86), command=self.janela.destroy).pack(side="right", padx=16)
        self.area = ctk.CTkScrollableFrame(self.janela, fg_color=t["fundo"], corner_radius=0,
                                           scrollbar_button_color=ui.BORDA)
        self.area.pack(fill="both", expand=True, padx=(8, 0))
        lateral = self.tipo == "Vendas" and not self.estreito and ui.TAMANHO == 100
        nav = ctk.CTkFrame(self.area, fg_color="transparent")
        if lateral:
            nav.pack(side="left", fill="y", padx=6, pady=(12, 6))
            ui.texto(nav, "PAINEL", 11, t["suave"], True).pack(anchor="w", padx=8, pady=8)
        else:
            nav.pack(fill="x", padx=6, pady=(8, 2))
        por_linha = 3
        for i, (nome, comando) in enumerate([
            ("Indicadores", self.indicadores), ("Antes e depois", self.revisao),
            ("Cópia sem CPF", self.compartilhar),
        ]):
            nav.columnconfigure(i % por_linha, weight=1, uniform="guias")
            botao = ui.botao(nav, text=nome, command=comando, width=40, height=36)
            if lateral:
                botao.configure(width=133, anchor="w")
                botao.pack(fill="x", pady=4)
            else:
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
            t = self.tema
            foco = "#060D1F"
            botao.configure(fg_color=t["cores"][0] if escolhido else t["papel"],
                             text_color=foco if escolhido else t["texto"],
                             hover_color=t["cores"][1] if escolhido else t["borda"])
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
            if self.alertas.linhas:
                texto.append(self.alertas.explicar(self.app.origens_linha))
            texto.append(periodos.descricao(self.painel))
            texto += [f"{k}  {v}" for k, v in self.painel["cartoes"]] + self.painel["avisos"]
        elif self.secao == "Antes e depois":
            texto.append(self.situacao())
        messagebox.showinfo("Leitura do relatório", "\n\n".join(texto), parent=self.janela)

    def situacao(self):
        r = self.resumo
        return (f"Limpeza completa    •    {r['antes']} linhas na origem    /    {r['depois']} após a limpeza"
                f"    /    {r['removidas']} removidas    /    {r['ocorrencias']} ocorrências")

    def indicadores(self):
        self.abrir("Indicadores")
        t = self.tema
        faixa = ctk.CTkFrame(self.corpo, fg_color=t["papel"], corner_radius=10)
        faixa.pack(fill="x", padx=4, pady=4)
        self.menus = {}
        filtros = [("periodo", "Período")]
        if self.tipo == "Financeiro":
            filtros = [("periodo", "De"), ("ate", "Até")]
        filtros += [("dimensao", "Agrupar por"), ("categoria", "Filtrar grupo")]
        for i, (chave, nome) in enumerate(filtros):
            faixa.columnconfigure(i, weight=1, uniform="filtros")
            if chave == "categoria" and COLUNA in self.dados.columns:
                nome = "Filtrar série"
            ui.texto(faixa, nome, 12, t["suave"], True).grid(row=0, column=i, sticky="w", padx=12, pady=(9, 3))
            item = ui.menu(faixa, width=55, values=["—"], command=lambda v, k=chave: self.atualizar(k))
            if not self.alto:
                item.configure(fg_color="#302238" if self.tipo=="Financeiro" else t["fundo"],
                               button_color="#6D354C" if self.tipo=="Financeiro" else t["borda"],
                               text_color=t["texto"], text_color_disabled=t["suave"],
                               button_hover_color=t["borda"])
            item.nome_acessivel = nome
            item.grid(row=1, column=i, sticky="ew", padx=10, pady=(0, 10))
            self.menus[chave] = item
        acoes = ctk.CTkFrame(faixa, fg_color="transparent")
        acoes.grid(row=2 if self.estreito else 0, column=0 if self.estreito else len(filtros),
                   columnspan=len(filtros) if self.estreito else 1, rowspan=1 if self.estreito else 2, padx=9, pady=6)
        ui.botao(acoes, text="Limpar filtros", command=self.atualizar, width=ui.tamanho_px(110)).pack(side="left", padx=4)
        self.html = ui.botao(acoes, text="Salvar HTML", principal=True, command=self.salvar_relatorio,
                             width=ui.tamanho_px(114))
        self.html.configure(fg_color=t["cores"][0], hover_color=t["cores"][1],
                            text_color="#101421")
        self.html.pack(side="left", padx=4)
        opcoes = ctk.CTkFrame(self.corpo, fg_color=t["papel"], corner_radius=10)
        opcoes.pack(fill="x", padx=4, pady=(0, 4))
        for i, (chave, nome, valores) in enumerate((
                ("frequencia", "Agrupar datas", list(periodos.FREQUENCIAS)), ("moeda", "Moeda", ["Todas"]))):
            ui.texto(opcoes, nome, 12, t["suave"], True).grid(row=0, column=2*i, padx=(10,4), pady=7)
            menu = ui.menu(opcoes, width=ui.tamanho_px(126), values=valores, command=lambda v, k=chave: self.atualizar(k))
            menu.nome_acessivel = nome
            menu.grid(row=0, column=2*i+1, sticky="ew", padx=(0,8), pady=6)
            self.menus[chave] = menu
        opcoes.columnconfigure(4, weight=1)
        self.faixa_periodo = ui.texto(opcoes, "", 12, t["texto"], True, width=1, wraplength=ui.tamanho_px(270))
        self.faixa_periodo.grid(row=1 if self.estreito or ui.TAMANHO > 100 else 0,
                                 column=0 if self.estreito or ui.TAMANHO > 100 else 4,
                                 columnspan=5 if self.estreito or ui.TAMANHO > 100 else 1, sticky="ew", padx=8, pady=3)
        self.faixa = ctk.CTkFrame(self.corpo, fg_color="transparent")
        self.faixa.pack(fill="x", padx=6, pady=(5, 0))
        ui.caixa(self.faixa, text="Gráficos", variable=self.graficos,
                 text_color=t["texto"], command=self.desenhar).pack(side="right", padx=8)
        ui.botao(self.faixa, text="Salvar PDF", command=self.salvar_pdf, width=ui.tamanho_px(106)).pack(side="right", padx=5)
        ui.botao(self.faixa, text="Personalizar", command=lambda: personalizar.editar(self),
                 width=ui.tamanho_px(116)).pack(side="right", padx=5)
        self.contagem = ui.texto(self.faixa, "", 12, t["suave"], True)
        self.contagem.pack(side="left", padx=5)
        self.resultado = ctk.CTkFrame(self.corpo, fg_color="transparent")
        self.resultado.pack(fill="x")
        historico = getattr(self.app, "historico", None)
        anterior = historico.painel if historico else None
        filtros = anterior["filtros"] if anterior and anterior["modelo"] == self.tipo else {}
        self.atualizar(iniciais=filtros)

    def atualizar(self, alterado=None, iniciais=None):
        filtros = {k: m.get() for k, m in self.menus.items()} if alterado else (iniciais or {})
        if alterado == "frequencia":
            filtros.update(periodo="Todos", ate="Mesmo mês")
        if filtros.get("ate") == "Mesmo período":
            filtros["ate"] = "Mesmo mês"
        if alterado == "dimensao":
            filtros.pop("categoria", None)
        self.painel = None
        try:
            # Só os cálculos passam pela thread de trabalho. O recorte usa o índice
            # da tabela original, inclusive depois de ordenar e exportar o Excel.
            tipos = self.app.tipos_colunas.copy()
            motivos = self.app.motivos
            dados, modelo = self.dados, self.tipo
            if self.omitidas:
                dados = dados.drop(index=list(self.omitidas), errors="ignore")
            def calcular():
                selecao = []
                p = analisar(dados, modelo, tipos=tipos, ao_filtrar=selecao.append, **filtros)
                return p, qualidade.avaliar(motivos, selecao[0], dados.columns)
            p, self.alertas = ui.processar(self.app, "Calculando o relatório", calcular,
                detalhe="Aplicando os filtros e conferindo as linhas usadas nos indicadores.")
        except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
            for item in self.resultado.winfo_children():
                item.destroy()
            self.html.configure(state="disabled")
            self.contagem.configure(text="Confira os tipos das colunas.")
            frase(self.resultado, "Não foi possível calcular este painel. Confira datas e valores ou "
                  "selecione outro modelo de relatório.", ui.LARANJA)
            return
        if alterado == "moeda" and filtros.get("periodo", "Todos") not in ("Todos", p["periodo"]):
            messagebox.showinfo("Período indisponível", "Essa moeda não tem registros no período escolhido. "
                                "O painel mostra todos os períodos disponíveis. Confira o filtro.", parent=self.janela)
        if self.omitidas:
            p["avisos"].insert(0, f"{len(self.omitidas)} linha(s) retirada(s) manualmente da base deste painel. "
                               "A planilha permanece intacta.")
        self.completo = p
        self.painel = personalizar.aplicar(p, self.estilo)
        for chave, lista, opcao in [("periodo", "periodos", ["Todos"]),
                                     ("dimensao", "dimensoes", []), ("categoria", "categorias", ["Todas"])]:
            menu = self.menus[chave]
            menu.configure(values=opcao + p[lista] or ["—"], state="normal" if p[lista] else "disabled")
            menu.set(p[chave] or "—")
        self.menus["frequencia"].configure(state="normal" if any(m!="Sem data" for m in p["periodos"]) else "disabled")
        self.menus["frequencia"].set(p["frequencia"])
        moedas = p.get("moedas", [])
        self.menus["moeda"].configure(values=["Todas", *moedas], state="normal" if moedas else "disabled")
        self.menus["moeda"].set(p["moeda"])
        self.faixa_periodo.configure(text=periodos.descricao(p))
        if "ate" in self.menus:
            meses = [m for m in p["periodos"] if m != "Sem data" and m >= p["periodo"]]
            menu = self.menus["ate"]
            mesmo = "Mesmo mês" if p["frequencia"]=="Mensal" else "Mesmo período"
            menu.configure(values=[mesmo, *meses], state="normal" if meses and p["periodo"] != "Todos" else "disabled")
            menu.set(mesmo if p.get("ate","Mesmo mês")=="Mesmo mês" else p["ate"])
        origem = "Excel exportado" if self.app.dados_exportar is not None else "Dados limpos"
        self.contagem.configure(text=f"{origem}    /    {p['linhas']} de {len(self.dados)} linhas")
        self.html.configure(state="normal")
        self.desenhar()
        if not self.omitidas and getattr(self.app, "historico", None):
            self.app.historico.registrar(p)

    def desenhar(self):
        p = self.painel
        if not p:
            return
        for item in self.resultado.winfo_children():
            item.destroy()
        t = self.tema
        self.faixa_aviso = None
        if self.omitidas:
            ui.botao(self.resultado, text=f"Reincluir {len(self.omitidas)} linha(s) no painel",
                     command=self.reincluir).pack(anchor="w", padx=4, pady=5)
        if p.get("moeda")=="Todas" and len(p.get("moedas", ()))>1:
            aviso = ui.painel(self.resultado)
            aviso.pack(fill="x", padx=4, pady=4)
            frase(aviso, "Escolha uma moeda acima. Valores de moedas diferentes ficam separados.", ui.LARANJA, True)
        if self.alertas.linhas:
            # Aviso de trabalho, visível só na janela. O arquivo mantém o painel limpo.
            from scripts import diario
            self.faixa_aviso = diario.faixa_revisao(self.resultado, self.alertas,
                lambda: diario.pendencias(self.app, indices=self.alertas.linhas, pai=self.janela,
                                          retirar=self.retirar))
            self.faixa_aviso.pack(fill="x", padx=4, pady=5)
        cards = ctk.CTkFrame(self.resultado, fg_color="transparent")
        cards.pack(fill="x", pady=(3, 2))
        n = 2 if self.estreito else 4
        for i, (nome, valor) in enumerate(p["cartoes"]):
            valor = periodos.cartao(nome, valor, p.get("abreviar",True))
            cards.columnconfigure(i % n, weight=1, uniform="cartoes")
            cor = t["cores"][i % 4]
            bloco = self.tipo == "Pessoas" and not self.alto and p["paleta"] == "Original"
            if bloco:
                cor = modelos.BLOCOS_PESSOAS[i % 4]
            caixa = ctk.CTkFrame(cards, fg_color=cor if bloco else t["papel"], border_width=1,
                                 border_color=cor if bloco else t["borda"], corner_radius=10)
            caixa.grid(row=i // n, column=i % n, padx=4, pady=4, sticky="nsew")
            if not bloco:
                ctk.CTkFrame(caixa, width=4, height=36, fg_color=cor).pack(side="left", padx=(9, 0))
            ui.texto(caixa, nome, 12, "#FFFFFF" if bloco else t["suave"], True).pack(anchor="w", padx=13, pady=(9, 0))
            ui.texto(caixa, valor, 22 if len(valor) < 14 else 16, "#FFFFFF" if bloco else cor, True,
                     wraplength=ui.tamanho_px(185)).pack(anchor="w", padx=13, pady=(0, 9))
        if periodos.legenda(p):
            ui.texto(self.resultado,periodos.legenda(p) + "   ·   F2 mostra os valores completos", 12,
                     t["suave"], wraplength=ui.tamanho_px(520)).pack(anchor="w",padx=8,pady=2)
        series = p["series"]
        if self.graficos.get() and not p.get("sgs"):
            grupos = ctk.CTkFrame(self.resultado, fg_color="transparent")
            grupos.pack(fill="x", pady=3)
            colunas = 1 if self.estreito else (3 if len(series) >= 3 and ui.TAMANHO == 100 else 2)
            if colunas == 3 and len(series) == 4:
                colunas = 2
            colunas = min(colunas, len(series) or 1)
            for i, serie in enumerate(series):
                pos = i
                if self.tipo == "Pessoas" and colunas == 3 and len(series) >= 3:
                    pos = {1:2, 2:1, 3:5, 5:3}.get(i, i) if len(series) == 6 else {1:2, 2:1}.get(i, i)
                grupos.columnconfigure(pos % colunas, weight=1, uniform="grupos")
                estilo = modelos.pintar(modelos.estilo_serie(self.tipo, i, serie, self.alto), p["paleta"])
                quadro = ctk.CTkFrame(grupos, fg_color=estilo["papel"], corner_radius=11, border_width=1,
                                      border_color=estilo["borda"])
                quadro.grid(row=pos // colunas, column=pos % colunas, sticky="nsew", padx=4, pady=4)
                frase(quadro, serie["titulo"], estilo["texto"], True)
                escala = quadro._get_widget_scaling() * ui.TAMANHO / 100
                tela = tk.Canvas(quadro, width=1, height=round(169*escala), bg=estilo["papel"], highlightthickness=0)
                tela.pack(fill="x", padx=14, pady=(0, 10))
                modelos.exibir(tela, serie, estilo, i, escala)
        if p.get("detalhe") and p["detalhe"]["linhas"]:
            detalhe = p["detalhe"]
            bloco = ui.painel(self.resultado)
            bloco.pack(fill="x", padx=4, pady=4)
            frase(bloco, "Comparação de preços", ui.TEXTO, True)
            tabela(bloco, list(zip(detalhe["colunas"], (220, 115, 115, 115, 98, 180))),
                   detalhe["linhas"], min(6, len(detalhe["linhas"])))
        # O resumo da limpeza fica na revisão. Aqui só entram avisos da seleção.
        if p["avisos"] or not p["linhas"]:
            info = ctk.CTkFrame(self.resultado, fg_color=t["papel"], corner_radius=10)
            info.pack(fill="x", padx=4, pady=4)
            for aviso in p["avisos"]:
                frase(info, aviso, t["suave"])
            if not p["linhas"]:
                frase(info, "Sem linhas para esta seleção. Experimente limpar os filtros.", t["texto"])
        if not p.get("detalhe"):
            grupos = ctk.CTkFrame(self.resultado, fg_color="transparent")
            grupos.pack(fill="x", pady=4)
            n = 1 if self.estreito else 2
            for i, serie in enumerate(series):
                grupos.columnconfigure(i % n, weight=1, uniform="grupos")
                quadro = ui.painel(grupos)
                quadro.grid(row=i // n, column=i % n, sticky="nsew", padx=4, pady=3)
                cor = (ui.CIANO, ui.LILAS)[i%2]
                frase(quadro, serie["titulo"], cor, True)
                if p.get("sgs"):
                    linhas = [(d, formatar_medida(v)) for d, v in serie["itens"]]
                    if self.graficos.get():
                        self.evolucao(quadro, serie["itens"], cor)
                else:
                    linhas = [(k, formatar(v, serie["moeda"])) for k, v in serie["itens"]]
                cabecalho = "Data" if p.get("sgs") else "Grupo"
                grade = tabela(quadro, [(cabecalho, 172), ("Resultado", 144)], linhas, min(6, len(linhas)))
                grade.nome_acessivel = serie["titulo"]
        frase(self.resultado, "Os filtros alteram os indicadores, o HTML e o PDF.", t["suave"])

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

    def retirar(self, indice):
        if self.completo["linhas"] <= 1:
            return messagebox.showinfo("Última linha", "Amplie os filtros antes de retirar a última linha da seleção.",
                                       parent=self.janela)
        self.omitidas.add(indice)
        self.atualizar("linhas")

    def reincluir(self):
        self.omitidas.clear()
        self.atualizar("linhas")

    def aviso_ao_salvar(self):
        if not self.alertas.linhas:
            return ""
        return (self.alertas.titulo + ". Os indicadores podem ficar incompletos.\n" +
                self.alertas.resumo + "\nUse Conferir linhas para revisar antes de salvar.\n\n")

    def salvar_pdf(self):
        if not self.painel:
            return
        if messagebox.askokcancel("Revisar antes de salvar",
                self.aviso_ao_salvar() + "O PDF lista os valores dos grupos em gráficos e tabelas. Confira nomes e filtros. "
                "A cópia não tem senha.", parent=self.janela, default="cancel"):
            from scripts import relatorio_pdf
            try:
                self.salvar("pdf", lambda caminho: relatorio_pdf.salvar(caminho, self.painel))
            except ImportError:
                messagebox.showerror("PDF", "Atualize as dependências do aplicativo para incluir ReportLab.", parent=self.janela)

    def salvar_relatorio(self):
        if not messagebox.askokcancel(
            "Revisar antes de salvar",
            self.aviso_ao_salvar() + "O HTML inclui indicadores, grupos e filtros. "
            "Alguns grupos podem identificar pessoas, como vendedores. Confira os nomes antes de compartilhar.\n\n"
            "O arquivo inclui somente os indicadores e gráficos escolhidos.",
            parent=self.janela, default="cancel",
        ):
            return
        self.salvar("html", lambda caminho: salvar_html(caminho, self.painel))

    def salvar(self, extensao, funcao):
        nome = "Resumo" if extensao in ("html", "pdf") else "Copia_para_revisar"
        arquivo = filedialog.asksaveasfilename(parent=self.janela, title="Escolha um nome novo",
            initialfile=f"{nome}_{self.tipo}.{extensao}", defaultextension=f".{extensao}",
            filetypes=[(extensao.upper(), f"*.{extensao}")])
        if not arquivo:
            return
        try:
            detalhe = self.aviso_ao_salvar().strip() if extensao in ("html", "pdf") else ""
            ui.processar(self.app, f"Gerando o arquivo {extensao.upper()}",
                         lambda: funcao(Path(arquivo)),
                         detalhe=detalhe or "Preparando uma nova cópia no local escolhido.")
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
