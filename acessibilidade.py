"""Recursos de acessibilidade e modo iniciante da Fase 1."""

from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from scripts import soltar_arquivos, teclado, visual as ui
from scripts.gerar_dados_teste import criar_dados_vendas

# Dicas curtas para que a pessoa saiba o que fazer em cada etapa.
DICAS = {
    1: "Escolha Excel ou CSV. Para aprender sem usar dados próprios, experimente o exemplo.",
    2: "Na aba Colunas, confira os tipos. Desmarcar um campo não o exclui do Excel.",
    3: "Na aba Limpeza, escolha as correções. O original fica intacto.",
    4: "Abra Relatório para comparar antes e depois. Para salvar a planilha, use Exportar.",
    5: "Relatório mostra o painel local, a cópia para compartilhar e a opção de usar o Power BI.",
}


class Apoio:
    """Reúne os recursos de acesso sem misturá-los com a limpeza da planilha."""

    def preparar_acesso(self):
        # Cada atalho chama a mesma função do botão visível.
        self.modo_iniciante = True
        self.passo_atual = 1
        self.pasta_exemplo = None
        self.aceita_arrastar = False
        self.bind("<F1>", lambda e: self.preferencias())
        self.bind("<F2>", lambda e: self.ler_estado(self))
        self.bind("<F3>", lambda e: self.ler_linha())
        # Com o foco em uma lista, F4 mantém a função de abrir suas opções.
        self.bind("<F4>", self._atalho_perfis)
        self.bind("<Alt-F4>", lambda e: self.destroy())
        self.bind("<F10>", lambda e: self.menu_acoes())
        self.bind("<Control-o>", lambda e: self.selecionar_arquivos())
        self.bind("<Control-e>", lambda e: self.experimentar())
        self.bind("<Control-l>", lambda e: self._trocar_aba("Limpeza"))
        self.bind("<Control-k>", lambda e: self._trocar_aba("Colunas"))
        self.bind("<Control-0>", lambda e: self.alterar_tamanho(0))
        for tecla in ("plus", "equal", "KP_Add"):
            self.bind(f"<Control-{tecla}>", lambda e: self.alterar_tamanho(1))
        for tecla in ("minus", "KP_Subtract"):
            self.bind(f"<Control-{tecla}>", lambda e: self.alterar_tamanho(-1))
        for n in range(1, 6):
            self.bind(f"<Control-Key-{n}>", lambda e, passo=n: self.executar_passo(passo))

    def _atalho_perfis(self, evento):
        if not isinstance(teclado._controle(evento.widget), ctk.CTkOptionMenu):
            self.abrir_rotinas()
            return "break"

    def _ativar_arrastar(self):
        self.aceita_arrastar = soltar_arquivos.ativar(self, self._receber_arquivos)
        if self.aceita_arrastar and self.dados is None:
            self.dica.configure(text="Arraste arquivos XLSX ou CSV para cá ou clique para escolher.")

    def executar_passo(self, numero):
        botao = self.passos[numero - 1]
        if botao.cget("state") == "disabled":
            messagebox.showinfo("Etapa ainda indisponível", DICAS[self.passo_atual], parent=self)
            return
        botao.invoke()

    def experimentar(self):
        """Cria um exemplo fictício em pasta temporária. Não exige uma planilha própria."""
        if self.dados is not None and not messagebox.askyesno(
            "Trocar de planilha?", "Abrir o exemplo substitui a prévia e os ajustes atuais. Continuar?",
            parent=self, default="no",
        ):
            return
        try:
            if self.pasta_exemplo is None:
                self.pasta_exemplo = TemporaryDirectory(prefix="Exemplo_vendas_")
            arquivo = Path(self.pasta_exemplo.name) / "Vendas fictícias.xlsx"
            if not arquivo.is_file():
                criar_dados_vendas().to_excel(arquivo, sheet_name="Vendas", index=False)
            self._receber_arquivos([str(arquivo)])
        except OSError:
            messagebox.showerror("Exemplo indisponível", "Verifique o espaço livre na pasta temporária.", parent=self)

    def ler_estado(self, janela):
        """Abre uma caixa nativa de texto para leitura sob demanda, sem ler células."""
        itens = [teclado.descrever(janela), f"Próximo passo {self.passo_atual}. {DICAS[self.passo_atual]}"]
        if self.dados is not None:
            itens.append("Linhas na base atual " + self.contadores[1].cget("text"))
            itens.append("Colunas na prévia " + self.contadores[2].cget("text"))
        if self.dados_limpos is not None:
            itens.append(f"Ocorrências antes de filtrar {len(self.linhas_problema)}")
        messagebox.showinfo("Leitura da etapa", "\n\n".join(filter(None, itens)), parent=janela)

    def ler_linha(self):
        """Mostra o estado dos campos da linha atual sem expor o seu conteúdo."""
        registros = self.tabela.get_children()
        if not registros:
            messagebox.showinfo("Leitura da prévia", "A prévia ainda não tem linhas.", parent=self)
            return
        item = self.tabela.focus() or registros[0]
        self.tabela.selection_set(item)
        self.tabela.focus(item)
        self.tabela.see(item)
        posicao = self.tabela.index(item) + 1
        campos = self.tabela["columns"]
        resumo = []
        for campo in campos:
            nome = self.tabela.heading(campo, "text")
            valor = self.tabela.set(item, campo)
            estado = "vazio" if valor == "(vazio)" else "preenchido"
            if nome.endswith(("_valido", "_valida", "_repetido")):
                estado = {"Sim": "sim", "Não": "não"}.get(valor, estado)
            resumo.append(f"{nome} — {estado}")
        for inicio in range(0, len(resumo), 12):
            texto = "\n".join(resumo[inicio:inicio+12])
            titulo = f"Linha {posicao} de {len(registros)} da prévia"
            if inicio + 12 < len(resumo):
                if not messagebox.askokcancel(titulo, texto + "\n\nOK para mais campos.", parent=self):
                    break
            else:
                messagebox.showinfo(titulo, texto, parent=self)
        self.tabela.focus_set()

    def menu_acoes(self):
        """O menu nativo oferece as ações principais em uma lista navegável."""
        menu = tk.Menu(self, tearoff=False)
        for i, nome in enumerate(("Selecionar", "Conferir", "Limpar", "Exportar", "Relatório"), 1):
            menu.add_command(label=nome, accelerator=f"Ctrl+{i}", state=self.passos[i-1].cget("state"),
                             command=lambda numero=i: self.executar_passo(numero))
        menu.add_separator()
        for nome, tecla, acao in (
            ("Experimentar com dados fictícios", "Ctrl+E", self.experimentar),
            ("Acessibilidade e ajuda", "F1", self.preferencias),
            ("Ler etapa", "F2", lambda: self.ler_estado(self)),
            ("Ler situação da linha", "F3", self.ler_linha),
            ("Perfis e lotes", "F4", self.abrir_rotinas),
        ):
            menu.add_command(label=nome, accelerator=tecla, command=acao)
        try:
            menu.tk_popup(self.winfo_rootx()+30, self.winfo_rooty()+50, 0)
        finally:
            menu.grab_release()
            menu.destroy()
        return "break"

    def preferencias(self):
        """Atalhos e escolhas de leitura para esta sessão, sem registrar dados em disco."""
        janela = ui.nova_janela(self, "Acessibilidade", 550, 490)
        tema = tk.StringVar(janela, ui.TEMA)
        tamanho = tk.StringVar(janela, f"{ui.TAMANHO}%")
        ajuda = tk.BooleanVar(janela, self.modo_iniciante)

        def aplicar():
            janela.destroy()
            self.aplicar_preferencias(tema.get(), int(tamanho.get()[:-1]), ajuda.get())

        ui.botao(janela, principal=True, text="Aplicar ajustes", height=42,
                 command=aplicar).pack(side="bottom", fill="x", padx=22, pady=(6, 18))
        corpo = ctk.CTkScrollableFrame(janela, fg_color=ui.FUNDO, scrollbar_button_color=ui.BORDA)
        corpo.pack(fill="both", expand=True, padx=(12, 4), pady=(10, 0))
        ui.texto(corpo, "Acessibilidade", 21, negrito=True).pack(anchor="w", padx=8, pady=6)
        ui.texto(corpo, "Escolha como trabalhar nesta sessão.", 13, ui.SUAVE).pack(anchor="w", padx=8)
        opcoes = ui.painel(corpo)
        opcoes.pack(fill="x", padx=7, pady=13)
        opcoes.grid_columnconfigure((0, 1), weight=1)
        for i, (nome, variavel, valores) in enumerate((
            ("Tema", tema, list(ui.PALETAS)),
            ("Tamanho do texto", tamanho, [f"{n}%" for n in ui.TAMANHOS]),
        )):
            ui.texto(opcoes, nome, 13, ui.SUAVE, True).grid(
                row=0, column=i, padx=12, pady=(12, 5), sticky="w")
            menu = ui.menu(opcoes, variable=variavel, values=valores, width=175)
            menu.nome_acessivel = nome
            menu.grid(row=1, column=i, padx=12, sticky="ew")
        ui.caixa(opcoes, variable=ajuda, text="Modo iniciante com uma dica por etapa").grid(
            row=2, column=0, columnspan=2, sticky="w", padx=13, pady=15)
        ui.texto(corpo, "Atalhos do teclado", 15, ui.CIANO, True).pack(anchor="w", padx=8)
        for atalho, tarefa in (
            ("Ctrl + 1 a 5", "Executar uma das cinco etapas"),
            ("Tab / Shift + Tab", "Avançar ou voltar entre os controles"),
            ("Espaço / Enter", "Marcar ou ativar o item em foco"),
            ("F2 / F3", "Ler o foco e a etapa / conferir uma linha"),
            ("F4", "Perfis e lotes ou opções da lista em foco"),
            ("F10", "Abrir o menu de ações"),
            ("Ctrl + E", "Abrir o exemplo fictício de vendas"),
            ("Ctrl + K / Ctrl + L", "Ver colunas ou opções de limpeza"),
            ("Ctrl + / − / 0", "Ampliar, reduzir ou restaurar o texto"),
            ("Esc", "Fechar uma janela de opções"),
        ):
            linha = ctk.CTkFrame(corpo, fg_color="transparent")
            linha.pack(fill="x", padx=8, pady=2)
            ui.texto(linha, atalho, 12, ui.LILAS, True, width=ui.tamanho_px(124),
                     anchor="w").pack(side="left")
            ui.texto(linha, tarefa, 12, wraplength=ui.tamanho_px(315),
                     justify="left").pack(side="left")

    def alterar_tamanho(self, direcao):
        atual = ui.TAMANHOS.index(ui.TAMANHO)
        indice = max(0, min(atual + direcao, len(ui.TAMANHOS)-1)) if direcao else 0
        self.aplicar_preferencias(ui.TEMA, ui.TAMANHOS[indice], self.modo_iniciante)
        return "break"

    def aplicar_preferencias(self, tema, tamanho, iniciante):
        """Redesenha a interface preservando a planilha, o filtro e as escolhas da pessoa."""
        self.modo_iniciante = iniciante
        passo = self.passo_atual
        if tema == ui.TEMA and tamanho == ui.TAMANHO:
            self._destacar_passo(passo)
            return

        # Só os componentes visuais mudam. Os DataFrames permanecem em memória.
        nomes = list(self.colunas_escolhidas)
        selecao = {n: v.get() for n, v in self.colunas_escolhidas.items()}
        regras = {n: v.get() for n, v in self.opcoes_limpeza.items()}
        aba_atual = self.abas_ajustes.get()
        valores = (self.rotulo_arquivo.get(), self.rotulo_aba.get())
        menus = [(item.cget("values"), item.cget("state")) for item in
                 (self.menu_arquivos, self.menu_abas, self.menu_tipo_relatorio)]
        estados = [b.cget("state") for b in self.passos]
        colunas_visiveis = list(self.colunas_visiveis)
        for item in self.winfo_children():
            if isinstance(item, (ctk.CTkFrame, ctk.CTkLabel)):
                item.destroy()
        ui.escolher(tema, tamanho)
        self._montar_interface()
        for n, valor in regras.items():
            self.opcoes_limpeza[n].set(valor)
        for item, (lista, estado) in zip(
            (self.menu_arquivos, self.menu_abas, self.menu_tipo_relatorio), menus
        ):
            item.configure(values=lista, state=estado)
        self.rotulo_arquivo.set(valores[0])
        self.rotulo_aba.set(valores[1])
        if self.dados is not None:
            if len(self.arquivos) > 1 and len(self.arquivos_ativos) == 1:
                self.botao_juntar.grid()
            self._mostrar_selecao_de_colunas(nomes)
            for nome, marcado in selecao.items():
                self.colunas_escolhidas[nome].set(marcado)
            self._mostrar_previa(colunas_visiveis)
        elif self.aceita_arrastar:
            self.dica.configure(text="Arraste arquivos XLSX ou CSV para cá ou clique para escolher.")
        self._trocar_aba(aba_atual)
        for botao, estado in zip(self.passos, estados):
            botao.configure(state=estado)
        self._destacar_passo(passo)
        self.after_idle(lambda: teclado.focar(self.botao_ajuda))
