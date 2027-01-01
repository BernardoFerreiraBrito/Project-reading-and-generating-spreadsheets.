"""Fase 3. Salve as regras, confira uma amostra e processe só os arquivos aprovados."""
from __future__ import annotations

import os
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
import pandas as pd

from scripts import diario, lotes, motor, perfis, teclado, visual as ui
from scripts.gerar_dados_teste import criar_dados_vendas
from scripts.idioma_pt import TEXTOS as T
from scripts.painel_local import frase, tabela


def exemplo(pasta):
    """Simula dois meses com cabeçalhos diferentes. Nunca usa dados externos."""
    vendas = criar_dados_vendas()
    vendas.to_excel(pasta / "01 - Loja.xlsx", index=False, sheet_name="Vendas")
    vendas.rename(columns={"Total": "Preço final"}).to_csv(
        pasta / "02 - Loja.csv", index=False, sep=";", encoding="utf-8-sig")
    (pasta / "Notas.md").write_text("Arquivo de teste fora do lote.", encoding="utf-8")
    return perfis.criar_perfil("Exemplo de vendas",
        {c: motor.sugerir_tipo(c) for c in vendas}, list(vendas),
        dict.fromkeys(perfis.REGRAS, True), "Vendas")


def grupos_de_colunas(itens):
    """Um aceite vale só para os arquivos mostrados com os mesmos cabeçalhos."""
    grupos = {}
    for item in itens:
        if item["estado"] in ("Pronto", "Revisar"):
            grupos.setdefault(tuple(item["colunas"]), []).append(item)
    return list(grupos.values())


def ajustar_grade(grade):
    """Quando há muitas colunas, use a barra horizontal sem espremer os títulos."""
    caixa = grade.master
    barra = caixa.grid_slaves(row=1, column=0)[0]
    caixa.grid_propagate(False)
    caixa.configure(width=1, height=grade.winfo_reqheight() + barra.winfo_reqheight() + 2)
    for codigo in grade["columns"]:
        grade.column(codigo, minwidth=grade.column(codigo, "width"))


class Rotinas:
    def __init__(self, app):
        self.app = app
        self.janela = ui.nova_janela(app, T["titulo"], 890, 706)
        self.janela.protocol("WM_DELETE_WINDOW", self.fechar)
        self.janela.bind("<Escape>", lambda e: self.fechar())
        self.janela.bind("<Alt-F4>", lambda e: self.fechar())
        self.janela.bind("<F2>", self.ler)
        self.ocupado = False
        self.temporario = None
        self.perfil = None
        self.modo = ""
        self.itens = []
        self.resultados = []
        self.inicio()

    def fechar(self):
        if self.ocupado:
            self.cancelar()
            return
        self.janela.destroy()
        if self.temporario is not None:
            self.temporario.cleanup()
            self.temporario = None

    def ler(self, evento=None):
        linhas = [self.titulo, teclado.descrever(self.janela)]
        grade = self.janela.focus_get()
        if isinstance(grade, ttk.Treeview) and grade.selection():
            valores = grade.item(grade.selection()[0], "values")
            linhas.extend(f"{grade.heading(c, 'text')}  {v}" for c, v in zip(grade["columns"], valores))
        messagebox.showinfo(T["titulo"], "\n".join(linhas), parent=self.janela)

    def pagina(self, titulo, detalhe=""):
        """Refaz o conteúdo, mantendo o rodapé acessível em telas pequenas."""
        self.titulo = titulo
        if hasattr(self, "tela"):
            self.tela.destroy()
        self.tela = ctk.CTkFrame(self.janela, fg_color=ui.FUNDO, corner_radius=0)
        self.tela.pack(fill="both", expand=True)
        topo = ctk.CTkFrame(self.tela, fg_color=ui.PAINEL, corner_radius=0)
        topo.pack(fill="x")
        ui.texto(topo, titulo, 19, negrito=True).pack(side="left", padx=20, pady=16)
        if detalhe:
            ui.texto(topo, detalhe, 12, ui.CIANO, True).pack(side="right", padx=20)
        self.corpo = ctk.CTkScrollableFrame(self.tela, fg_color=ui.FUNDO, corner_radius=0,
                                            scrollbar_button_color=ui.BORDA)
        self.rodape = ctk.CTkFrame(self.tela, fg_color=ui.PAINEL, corner_radius=0)
        self.rodape.pack(side="bottom", fill="x")
        self.corpo.pack(fill="both", expand=True, padx=(12, 1), pady=6)

    def acao(self, nome, comando, principal=False):
        botao = ui.botao(self.rodape, text=nome, command=comando, principal=principal,
                         width=ui.tamanho_px(118), height=36)
        botao.pack(side="right" if principal else "left", padx=10, pady=11)
        return botao

    def bloco(self, titulo, cor=None):
        painel = ui.painel(self.corpo)
        painel.pack(fill="x", padx=6, pady=5)
        frase(painel, titulo, cor or ui.CIANO, True)
        return painel

    def inicio(self, selecionado="", aviso=""):
        self.pagina(T["entrada"], T["titulo"])
        frase(self.corpo, aviso or T["explicar"], ui.VERDE if aviso else ui.SUAVE)
        atual = self.bloco(T["atual"])
        a = self.app
        if a.dados is None:
            frase(atual, T["selecionar"], ui.SUAVE)
        else:
            n = sum(v.get() for v in a.colunas_escolhidas.values())
            r = sum(v.get() for v in a.opcoes_limpeza.values())
            frase(atual, f"{a.rotulo_tipo_relatorio.get()}    /    {n} campos marcados    /    {r} regras ativas")
            linha = ctk.CTkFrame(atual, fg_color="transparent")
            linha.pack(fill="x", padx=14, pady=8)
            self.nome = ui.entrada(linha, placeholder_text=T["nome"])
            self.nome.nome_acessivel = "Nome do perfil"
            self.nome.pack(side="left", fill="x", expand=True)
            ui.botao(linha, text=T["salvar"], command=self.salvar, principal=True,
                     width=ui.tamanho_px(136)).pack(side="right", padx=(10, 0))
            self.aba = tk.BooleanVar(master=self.janela, value=False)
            if a.menu_abas.cget("state") == "normal" and not a.escolhendo_separador:
                ui.caixa(atual, text=f"Exigir esta aba ou tabela no lote · {a.rotulo_aba.get()[:38]}",
                         variable=self.aba).pack(anchor="w", padx=15, pady=4)
            frase(atual, T["dados"], ui.SUAVE)

        salvo = self.bloco(T["escolher"], ui.LILAS)
        avisos = []
        try:
            self.perfis = {p["nome"]: p for p in perfis.listar_perfis(avisos=avisos)}
        except OSError:
            self.perfis = {}
            avisos.append("Não foi possível ler a pasta de perfis deste usuário.")
        if self.perfis:
            self.menu = ui.menu(salvo, values=list(self.perfis), command=self.escolher)
            self.menu.nome_acessivel = "Perfil salvo"
            self.menu.pack(fill="x", padx=14, pady=(8, 4))
            self.descricao = frase(salvo, "", ui.SUAVE)
            opcoes = ctk.CTkFrame(salvo, fg_color="transparent")
            opcoes.pack(fill="x", padx=14, pady=(4, 12))
            ui.botao(opcoes, text=T["planilha"], command=self.individual, width=ui.tamanho_px(196),
                     state="normal" if a.dados is not None else "disabled").pack(side="left")
            ui.botao(opcoes, text=T["pasta"], command=self.pasta, principal=True,
                     width=ui.tamanho_px(170)).pack(side="right")
            self.favorito = ui.botao(salvo, text="Favoritar", command=self.alternar_favorito)
            self.favorito.pack(anchor="w", padx=14, pady=(0, 8))
            nome = selecionado if selecionado in self.perfis else next(iter(self.perfis))
            self.menu.set(nome)
            self.escolher(nome)
        else:
            frase(salvo, T["sem"], ui.SUAVE)
        for alerta in avisos:
            frase(salvo, alerta, ui.LARANJA)
        if not self.perfis:
            treino = self.bloco(T["tutorial"], ui.VERDE)
            frase(treino, T["teste"], ui.SUAVE)
            frase(treino, T["conselho"])
            frase(treino, T["resumo"], ui.SUAVE)
        else:
            frase(self.corpo, T["teste"], ui.SUAVE)
        self.acao(T["fechar"], self.fechar)
        self.acao(T["demo"], self.demonstrar, not self.perfis)

    def salvar(self):
        a = self.app
        try:
            perfil = perfis.criar_perfil(
                self.nome.get(), a.tipos_colunas, [c for c, v in a.colunas_escolhidas.items() if v.get()],
                {c: v.get() for c, v in a.opcoes_limpeza.items()}, a.rotulo_tipo_relatorio.get(),
                a.rotulo_aba.get() if self.aba.get() else "")
            perfis.salvar_perfil(perfil)
        except (ValueError, OSError) as erro:
            messagebox.showwarning(T["invalido"], str(erro), parent=self.janela)
            return
        self.inicio(perfil["nome"], T["salvo"] + " • " + perfil["nome"])

    def alternar_favorito(self):
        try:
            diario.favoritos(self.perfil["nome"])
            self.escolher(self.perfil["nome"])
        except OSError:
            messagebox.showerror("Favoritos", "Não consegui gravar o atalho neste perfil.", parent=self.janela)

    def escolher(self, nome):
        self.favorito.configure(text="Remover dos favoritos" if nome in diario.favoritos()
                                else "Favoritar para limpar com um clique em F11")
        self.perfil = self.perfis[nome]
        p = self.perfil
        aba = p["aba"] or "primeira aba ou tabela"
        self.descricao.configure(text=f'{p["modelo"]}    /    {len(p["selecionadas"])} campos marcados'
                                     f'    /    {sum(p["regras"].values())} regras    /    {aba}')

    def individual(self):
        colunas = list(self.app.dados.columns)
        self.modo = "individual"
        item = dict(caminho=Path("Planilha atual"), colunas=colunas, estado="Revisar",
                    amostra=self.app.dados.head(5).copy(), mapa=perfis.sugerir_mapa(self.perfil, colunas))
        self.preparar([item])

    def pasta(self):
        nome = filedialog.askdirectory(parent=self.janela, title=T["selecionar_pasta"], mustexist=True)
        if nome:
            self.inspecionar(Path(nome))

    def demonstrar(self):
        try:
            if self.temporario is not None:
                self.temporario.cleanup()
            self.temporario = TemporaryDirectory(prefix="Exemplo_lote_")
            pasta = Path(self.temporario.name)
            self.perfil = exemplo(pasta)
        except OSError:
            messagebox.showerror(T["titulo"], T["falha"], parent=self.janela)
            return
        self.inspecionar(pasta)

    def inspecionar(self, pasta):
        self.modo = "lote"
        self.trabalhar(T["ler"], lambda **kw: lotes.inspecionar(pasta, self.perfil, **kw), self.preparar)

    def preparar(self, itens):
        if not itens:
            self.inicio()
            messagebox.showinfo(T["titulo"], T["vazia"], parent=self.janela)
            return
        self.itens = itens
        self.grupos = grupos_de_colunas(itens)
        self.indice = 0
        for item in self.itens:
            item["confirmado"] = False
            item["aprovado"] = False
        self.revisar()

    def revisar(self):
        if self.indice >= len(self.grupos):
            self.conferencia()
            return
        self.grupo = self.grupos[self.indice]
        self.pagina(T["conferir"], f"Grupo {self.indice + 1} de {len(self.grupos)}")
        self.acao(T["voltar"], self.inicio)
        if self.modo == "lote":
            self.acao(T["ignorar"], lambda: self.avancar(False))
        self.confirmar = self.acao(T["aplicar" if self.modo == "individual" else "aprovar"],
                                   self.avancar, True)
        p = self.perfil
        nomes = [f'{i}. {item["caminho"].name}' + (" · " + item["tabela"] if item.get("tabela") else "")
                 for i, item in enumerate(self.grupo, 1)]
        total = "1 arquivo" if len(nomes) == 1 else f"{len(nomes)} arquivos"
        frase(self.corpo, f'{p["nome"]}    /    {p["modelo"]}    /    {total} com estas colunas', ui.VERDE, True)
        if self.modo == "individual" and self.app.dados_limpos is not None:
            frase(self.corpo, T["alterar"], ui.LARANJA)
        if len(nomes) > 1:
            frase(self.corpo, "Escolha uma amostra. A confirmação vale para todos os arquivos deste grupo.", ui.SUAVE)
        self.arquivo = ui.menu(self.corpo, values=nomes, command=lambda _: self.atualizar_amostra(),
                               state="normal" if len(nomes) > 1 else "disabled")
        self.arquivo.nome_acessivel = "Arquivo de amostra"
        self.arquivo.pack(fill="x", padx=10, pady=5)
        self.previa = ui.painel(self.corpo)
        self.previa.pack(fill="x", padx=6, pady=4)
        origem = self.grupo[0]
        quadro = self.bloco("Correspondência das colunas", ui.LILAS)
        frase(quadro, "Escolha o campo de origem para cada nome do perfil. As colunas extras permanecem no Excel.", ui.SUAVE)
        grade = ctk.CTkFrame(quadro, fg_color="transparent")
        grade.pack(fill="x", padx=12, pady=5)
        for i, nome in enumerate([T["campo"], T["origem"]]):
            grade.columnconfigure(i, weight=1, uniform="campos")
            ui.texto(grade, nome, 12, ui.SUAVE, True).grid(row=0, column=i, padx=4, sticky="w")
        self.menus = {}
        self.vazio = T["sem_campo"]
        while self.vazio in origem["colunas"]:
            self.vazio += "…"
        # Coloque as mudanças de nome e os campos ausentes primeiro.
        ordem = sorted(p["tipos"], key=lambda c: (c not in p["selecionadas"], origem["mapa"].get(c) == c))
        for i, nome in enumerate(ordem, 1):
            sugerida = origem["mapa"].get(nome, "")
            obrigatoria = nome in p["selecionadas"]
            tipo = p["tipos"][nome] if obrigatoria else T["opcional"]
            cor = ui.LARANJA if sugerida != nome and obrigatoria else ui.TEXTO
            ui.texto(grade, f"{nome}  ·  {tipo}", 13, cor, True, wraplength=ui.tamanho_px(260),
                     justify="left").grid(row=i, column=0, sticky="w", padx=4, pady=3)
            menu = ui.menu(grade, width=60, values=[self.vazio, *origem["colunas"]],
                           command=lambda _: self.atualizar_amostra())
            menu.nome_acessivel = f"Origem para {nome}, {tipo}"
            menu.set(sugerida or self.vazio)
            menu.grid(row=i, column=1, padx=4, pady=3, sticky="ew")
            self.menus[nome] = menu
        regras = [self.app.rotulos_regras[k] for k, v in p["regras"].items() if v]
        frase(quadro, "Regras ativas    •    " + ("  /  ".join(regras) or "Nenhuma"), ui.SUAVE)
        self.atualizar_amostra()

    def mapa(self):
        return {c: "" if m.get() == self.vazio else m.get() for c, m in self.menus.items()}

    def atualizar_amostra(self):
        """Simula até cinco linhas. Totais e duplicatas são revistos no arquivo inteiro."""
        for filho in self.previa.winfo_children():
            filho.destroy()
        indice = int(self.arquivo.get().split(".", 1)[0]) - 1
        item = self.grupo[indice]
        p = self.perfil
        mapa = self.mapa()
        dados = item["amostra"]
        self.confirmar.configure(state="disabled")
        try:
            renomeados = perfis.aplicar_mapa(dados, p, mapa)
            resultado = motor.limpar(renomeados, p["tipos"], p["selecionadas"], p["regras"])
        except (ValueError, KeyError, TypeError, OverflowError) as erro:
            frase(self.previa, T["aguardar"], ui.LARANJA, True)
            frase(self.previa, str(erro), ui.SUAVE)
            campos = list(dados.columns)
            sensiveis = {recebida for nome, recebida in mapa.items() if p["tipos"][nome] == "CPF"}
        else:
            self.confirmar.configure(state="normal")
            dados = resultado.dados
            # Os campos renomeados ficam visíveis primeiro, sem mudar a ordem na saída.
            campos = sorted(p["selecionadas"], key=lambda c: mapa.get(c) == c)
            sensiveis = {c for c in campos if p["tipos"][c] == "CPF"}
            trocas = [f"{a} → {c}" for c, a in mapa.items() if a and a != c]
            frase(self.previa, T["amostra"] + "    /    até 5 linhas", ui.CIANO, True)
            if trocas:
                frase(self.previa, "Confirme a troca    •    " + "    /    ".join(trocas), ui.LARANJA)
            else:
                frase(self.previa, "Os cabeçalhos selecionados correspondem ao perfil.", ui.SUAVE)
        if dados.empty:
            frase(self.previa, "Nenhuma linha visível nesta amostra.", ui.SUAVE)
            return
        def exibir(c, valor):
            if pd.isna(valor) or str(valor) == "":
                return "(vazio)"
            if c in sensiveis or motor.sugerir_tipo(c) == "CPF" or sum(s.isdigit() for s in str(valor)) == 11:
                return "(oculto)"
            return str(valor)[:100]
        linhas = [[exibir(c, v) for c, v in zip(campos, linha)]
                  for linha in dados[campos].itertuples(index=False, name=None)]
        colunas = [(c, max(110, min(230, 10 * len(c) + 28))) for c in campos]
        self.grade = tabela(self.previa, colunas, linhas, min(3, len(linhas)))
        ajustar_grade(self.grade)
        self.grade.nome_acessivel = T["amostra"]

    def avancar(self, aprovado=True):
        mapa = self.mapa()
        if aprovado:
            try:
                perfis.validar_mapa(self.perfil, self.grupo[0]["colunas"], mapa)
                if self.modo == "individual":
                    self.app.aplicar_perfil(self.perfil, mapa)
                    self.fechar()
                    return
            except ValueError as erro:
                messagebox.showwarning(T["incompativel"], str(erro), parent=self.janela)
                return
        for item in self.grupo:
            item.update(mapa=mapa.copy(), confirmado=aprovado, aprovado=aprovado)
        self.indice += 1
        self.revisar()

    def conferencia(self):
        self.pagina(T["validar"], "Última conferência")
        self.acao(T["voltar"], self.inicio)
        if self.grupos:
            self.acao(T["revisar"], lambda: self.preparar(self.itens))
        self.iniciar = self.acao(T["iniciar"], self.processar, True)
        self.soma = frase(self.corpo, "", ui.CIANO, True)
        frase(self.corpo, T["explicar_lote"], ui.SUAVE)
        self.grade = tabela(self.corpo, [("Arquivo", 210), ("Decisão", 128), ("Motivo", 355)], [],
                            min(9, len(self.itens)))
        self.grade.nome_acessivel = "Decisão por arquivo"
        ajustar_grade(self.grade)
        self.recontar()
        if any(item["aprovado"] for item in self.itens):
            ui.botao(self.corpo, text=T["excluir"], command=self.alternar, height=32).pack(
                anchor="w", padx=14, pady=5)
        frase(self.corpo, T["privacidade"], ui.LARANJA)

    def recontar(self):
        quantidade = sum(item["confirmado"] for item in self.itens)
        self.iniciar.configure(state="normal" if quantidade else "disabled")
        self.soma.configure(text=f"Arquivos selecionados    /    {quantidade} de {len(self.itens)}")
        for i, item in enumerate(self.itens):
            estado, motivo = item["estado"], item["motivo"]
            if item["aprovado"]:
                estado = "Incluir" if item["confirmado"] else "Pular"
                motivo = "Colunas confirmadas" if item["confirmado"] else "Removido da seleção"
            elif estado in ("Pronto", "Revisar"):
                estado, motivo = "Pular", "Grupo não confirmado"
            valores = (item["caminho"].name, estado, (item.get("tabela", "") + " · " if item.get("tabela") else "") + motivo)
            if self.grade.exists(str(i)):
                self.grade.item(str(i), values=valores)
            else:
                self.grade.insert("", "end", iid=str(i), values=valores, tags=("par",) if i % 2 else ())

    def alternar(self):
        selecao = self.grade.selection()
        if not selecao:
            messagebox.showinfo(T["titulo"], "Selecione uma linha na tabela antes de continuar.", parent=self.janela)
            return
        for codigo in selecao:
            item = self.itens[int(codigo)]
            if item["aprovado"]:
                item["confirmado"] = not item["confirmado"]
            else:
                messagebox.showinfo(T["titulo"], "Só é possível incluir arquivos com colunas confirmadas.",
                                    parent=self.janela)
                break
        self.recontar()

    def processar(self):
        if not any(item["confirmado"] for item in self.itens):
            return
        pasta = filedialog.askdirectory(title=T["destino"], parent=self.janela, mustexist=True)
        if not pasta:
            return
        self.trabalhar(T["executar"],
            lambda **kw: lotes.executar(self.itens, self.perfil, pasta, motor.processar, **kw),
            self.finalizar)

    def trabalhar(self, titulo, trabalho, ao_terminar):
        """O Python lê os arquivos em outra thread. Só a janela principal toca no Tk."""
        self.pagina(titulo)
        self.ocupado = True
        ui.bloquear(self.app, True)
        fila = SimpleQueue()
        self.parar = Event()
        self.cancelamento = self.acao(T["parar"], self.cancelar)
        self.status = frase(self.corpo, "Preparando arquivos…", ui.CIANO, True)
        barra = ctk.CTkProgressBar(self.corpo, fg_color=ui.BORDA, progress_color=ui.VERDE)
        barra.set(0)
        barra.pack(fill="x", padx=15, pady=12)

        def tarefa():
            try:
                resposta = trabalho(notificar=lambda i, n: fila.put(("progresso", i, n)),
                                    cancelar=self.parar.is_set)
            except Exception:
                # As mensagens de biblioteca podem trazer nomes e dados das células.
                fila.put(("erro", None, None))
            else:
                fila.put(("fim", resposta, None))

        def acompanhar():
            while not fila.empty():
                evento, valor, total = fila.get()
                if evento == "progresso":
                    barra.set(valor / max(total, 1))
                    if not self.parar.is_set():
                        self.status.configure(text=f"{valor} de {total} arquivo(s)")
                    continue
                self.ocupado = False
                ui.bloquear(self.app, False)
                if evento == "erro":
                    self.inicio()
                    messagebox.showerror(T["titulo"], T["falha"], parent=self.janela)
                elif self.parar.is_set() and titulo == T["ler"]:
                    self.inicio(aviso="Conferência cancelada. Nenhum arquivo processado.")
                else:
                    ao_terminar(valor)
                return
            self.janela.after(75, acompanhar)
        Thread(target=tarefa, name="Lote-planilhas").start()
        self.janela.after(75, acompanhar)

    def cancelar(self):
        self.parar.set()
        self.cancelamento.configure(state="disabled")
        self.status.configure(text=T["parando"])

    def finalizar(self, resultados):
        self.resultados = resultados
        self.pagina(T["concluido"])
        self.acao(T["fechar"], self.fechar)
        self.acao("Início", self.inicio)
        concluidos = sum(r["estado"] == "Concluído" for r in resultados)
        alertas = sum(r["ocorrencias"] for r in resultados)
        frase(self.corpo, f"{concluidos} de {len(resultados)} concluídos    /    {alertas} ocorrências", ui.VERDE, True)
        if alertas:
            arquivos = sum(bool(r["ocorrencias"]) for r in resultados)
            frase(self.corpo, f"Confira {arquivos} arquivo(s) com avisos. O resultado pode ficar incompleto. "
                  "Veja a orientação no Resumo e a linha de origem na aba Linhas com problema de cada cópia.",
                  ui.LARANJA, True)
        linhas = [(r["caminho"].name, r["estado"], r["linhas"], r["ocorrencias"], r["motivo"])
                  for r in resultados]
        self.grade = tabela(self.corpo, [("Arquivo", 170), ("Resultado", 105), ("Linhas", 72),
            ("Ocorrências", 116), ("Observação", 260)], linhas, min(10, len(linhas)))
        self.grade.nome_acessivel = T["concluido"]
        ajustar_grade(self.grade)
        detalhe = frase(self.corpo, "Selecione um arquivo para conferir o resultado.", ui.SUAVE)

        def mostrar(evento):
            ids = self.grade.selection()
            if ids:
                r = resultados[self.grade.index(ids[0])]
                detalhe.configure(text=f'{r["saida"] or r["caminho"].name}   /   {r["motivo"]}')
        self.grade.bind("<<TreeviewSelect>>", mostrar)
        resumo = next((r["resumo"] for r in resultados if r["resumo"]), None)
        saida = resumo or next((r["saida"] for r in resultados if r["saida"]), None)
        if saida:
            frase(self.corpo, str(saida.parent), ui.CIANO)
            if resumo:
                frase(self.corpo, "Abra Resumo_do_lote.xlsx para conferir o conjunto e os motivos por arquivo.")
            if hasattr(os, "startfile"):
                self.acao(T["abrir"], lambda: self.abrir_pasta(saida.parent), True)
        if resultados and resultados[0]["aviso_resumo"]:
            frase(self.corpo, resultados[0]["aviso_resumo"], ui.LARANJA)

    def abrir_pasta(self, pasta):
        try:
            os.startfile(str(pasta))
        except OSError:
            messagebox.showerror(T["titulo"], "Confira se a pasta ainda está disponível.", parent=self.janela)
