"""Recursos de acessibilidade e modo iniciante da Fase 1."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from scripts.exemplos_setores import EXEMPLOS
from scripts import soltar_arquivos, teclado, visual as ui
from scripts.gerar_dados_teste import criar_dados_vendas, criar_dados_pessoas, criar_propostas, criar_precos, criar_juros

# A configuração opcional fica fora do ZIP. Trocar a pasta do programa não a apaga.
AJUSTES = Path(os.getenv("LOCALAPPDATA") or Path.home()) / ui.NOME / "acessibilidade.json"


def carregar_ajustes():
    """Aceita somente as três opções de leitura. Um arquivo inválido não impede a abertura."""
    try:
        with AJUSTES.open("rb") as arquivo:
            conteudo = arquivo.read(1025)
        if len(conteudo) > 1024:
            return None
        dados = json.loads(conteudo.decode("utf-8"))
        if (isinstance(dados, dict) and set(dados) == {"tema", "tamanho", "iniciante"}
                and isinstance(dados["tema"], str) and dados["tema"] in ui.PALETAS
                and type(dados["tamanho"]) is int and dados["tamanho"] in ui.TAMANHOS
                and type(dados["iniciante"]) is bool):
            return dados
    except (OSError, ValueError, RecursionError):
        pass
    return None


def guardar_ajustes(tema, tamanho, iniciante, lembrar):
    """Grava sem nomes de arquivo ou dados da prévia. Desmarcar limpa os ajustes salvos."""
    dados = {"tema": tema, "tamanho": tamanho, "iniciante": iniciante} if lembrar else {}
    AJUSTES.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=AJUSTES.parent) as pasta:
        novo = Path(pasta) / "ajustes.json"
        novo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        novo.replace(AJUSTES)


# Dicas curtas para que a pessoa saiba o que fazer em cada etapa.
DICAS = {
    1: "Abra Excel, CSV, TSV, TXT, JSON ou SQLite. Você também pode experimentar com dados fictícios.",
    2: "Na aba Colunas, confira os tipos. Desmarcar um campo não o exclui do Excel.",
    3: "Na aba Limpeza, escolha as correções. O original fica intacto.",
    4: "Abra Relatório para comparar antes e depois. Para salvar a planilha, use Exportar.",
    5: "Relatório mostra o painel dos dados limpos. Escolha o modelo, filtre e salve uma cópia HTML.",
}


class Apoio:
    """Reúne os recursos de acesso sem misturá-los com a limpeza da planilha."""

    def preparar_acesso(self):
        # Cada atalho chama a mesma função do botão visível.
        ajustes = carregar_ajustes()
        self.lembrar_acesso = ajustes is not None
        self.modo_iniciante = ajustes["iniciante"] if ajustes else True
        if ajustes:
            ui.escolher(ajustes["tema"], ajustes["tamanho"])
        self.passo_atual = 1
        self.pasta_exemplo = None
        self.aceita_arrastar = False
        self.bind("<F1>", lambda e: self.preferencias())
        self.bind("<F2>", lambda e: self.ler_estado(self))
        self.bind("<F3>", lambda e: self.ler_linha())
        # Com o foco em uma lista, F4 mantém a função de abrir suas opções.
        self.bind("<F4>", self._atalho_perfis)
        self.bind("<F5>", lambda e: self.abrir_sql())
        self.bind("<F9>", lambda e: self.abrir_assistente())
        self.bind("<F6>", lambda e: self.abrir_atualizacoes())
        self.bind("<F7>", lambda e: self.escolher_intervalo())
        self.bind("<F8>", lambda e: self.abrir_historico())
        self.bind("<Alt-F4>", lambda e: self.destroy())
        self.bind("<F10>", lambda e: self.menu_acoes())
        self.bind("<Control-o>", lambda e: self.selecionar_arquivos())
        self.bind("<Control-e>", lambda e: self.escolher_exemplo())
        self.bind("<Control-l>", lambda e: self._trocar_aba("Limpeza"))
        self.bind("<Control-k>", lambda e: self._trocar_aba("Colunas"))
        self.bind("<Control-0>", lambda e: self.alterar_tamanho(0))
        for tecla in ("plus", "equal", "KP_Add"):
            self.bind(f"<Control-{tecla}>", lambda e: self.alterar_tamanho(1))
        for tecla in ("minus", "KP_Subtract"):
            self.bind(f"<Control-{tecla}>", lambda e: self.alterar_tamanho(-1))
        for n in range(1, 6):
            self.bind(f"<Control-Key-{n}>", lambda e, passo=n: self.executar_passo(passo))

    def abrir_sql(self):
        from scripts.sql_local import abrir
        return abrir(self)

    def abrir_assistente(self):
        if self.dados is None:
            messagebox.showinfo("IA local", "Selecione uma tabela ou abra um exemplo com Ctrl+E.", parent=self)
            return
        from scripts.assistente import abrir
        return abrir(self)

    def _atalho_perfis(self, evento):
        if not isinstance(teclado._controle(evento.widget), ctk.CTkOptionMenu):
            self.abrir_rotinas()
            return "break"

    def _ativar_arrastar(self):
        self.aceita_arrastar = soltar_arquivos.ativar(self, self._receber_arquivos)
        if self.aceita_arrastar and self.dados is None:
            self.dica.configure(text="Arraste Excel, CSV, TSV, TXT, JSON ou SQLite para cá ou clique para escolher.")

    def executar_passo(self, numero):
        botao = self.passos[numero - 1]
        if botao.cget("state") == "disabled":
            messagebox.showinfo("Etapa ainda indisponível", DICAS[self.passo_atual], parent=self)
            return
        botao.invoke()

    def escolher_exemplo(self):
        """Permite testar cada modelo sem navegar por pastas."""
        janela = ui.nova_janela(self, "Dados fictícios", 490, 492)
        ui.texto(janela, "Escolha um exemplo", 20, ui.TEXTO, True).pack(anchor="w", padx=22, pady=(17, 5))
        ui.texto(janela, "Depois, clique em Limpar e em Relatório.", 13, ui.SUAVE).pack(anchor="w", padx=22, pady=(0, 10))
        def usar(tipo):
            janela.destroy()
            self.experimentar(tipo)
        lista = ctk.CTkScrollableFrame(janela, fg_color=ui.FUNDO, scrollbar_button_color=ui.BORDA)
        lista.pack(fill="both", expand=True, padx=(12, 4), pady=(0, 10))
        for tipo in (*EXEMPLOS, "Excel com duas tabelas", "Pessoas", "Financeiro · Compra a prazo", "Financeiro · Histórico de preços",
                     "Financeiro · Juros", "Vendas", "Comparar Excel, CSV, JSON e SQLite", "Comparar TXT e TSV"):
            ui.botao(lista, text=tipo, height=38, command=lambda t=tipo: usar(t)).pack(fill="x", padx=10, pady=5)

    def experimentar(self, tipo="Vendas"):
        """Cria um exemplo fictício em pasta temporária. Não exige uma planilha própria."""
        if self.dados is not None and not messagebox.askyesno(
            "Trocar de planilha?", "Abrir o exemplo substitui a prévia e os ajustes atuais. Continuar?",
            parent=self, default="no",
        ):
            return
        try:
            if self.pasta_exemplo is None:
                self.pasta_exemplo = TemporaryDirectory(prefix="Exemplo_local_")
            if tipo == "Excel com duas tabelas":
                from tempfile import mkdtemp
                from scripts.area_excel import exemplo
                self._receber_arquivos([exemplo(Path(mkdtemp(dir=self.pasta_exemplo.name)))])
                return
            if tipo == "Comparar TXT e TSV":
                from tempfile import mkdtemp
                from scripts.gerar_exemplos_importacao import gerar_textos
                self._receber_arquivos(gerar_textos(mkdtemp(dir=self.pasta_exemplo.name)))
                self.mensagem.set("Confira um arquivo por vez. Após limpar, cada exemplo tem 2 vendas e R$ 19,50.")
                return
            if tipo == "Comparar Excel, CSV, JSON e SQLite":
                from scripts.gerar_exemplos_importacao import gerar
                # Cada demonstração ganha uma pasta nova para não sobrescrever uma cópia anterior.
                from tempfile import mkdtemp
                pasta = mkdtemp(dir=self.pasta_exemplo.name)
                self._receber_arquivos(gerar(pasta))
                self.mensagem.set("Alterne entre os quatro arquivos no menu Arquivo. São cópias da mesma base, então teste uma por vez.")
                return
            exemplos = {**EXEMPLOS, "Pessoas": criar_dados_pessoas, "Vendas": criar_dados_vendas,
                        "Financeiro · Compra a prazo": criar_propostas, "Financeiro · Histórico de preços": criar_precos,
                        "Financeiro · Juros": criar_juros}
            arquivo = Path(self.pasta_exemplo.name) / (tipo + " - Exemplo.xlsx")
            if not arquivo.is_file():
                exemplos[tipo]().to_excel(arquivo, sheet_name=tipo.split(" · ")[0], index=False)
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
            revisao = getattr(self, "revisao_atual", None)
            if revisao is not None:
                itens.append(revisao.explicar(self.origens_linha))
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
            ("Experimentar com dados fictícios", "Ctrl+E", self.escolher_exemplo),
            ("Acessibilidade e ajuda", "F1", self.preferencias),
            ("Ler etapa", "F2", lambda: self.ler_estado(self)),
            ("Ler situação da linha", "F3", self.ler_linha),
            ("Perfis e lotes", "F4", self.abrir_rotinas),
            ("Importar SQL local", "F5", self.abrir_sql),
            ("Sugestões da IA local", "F9", self.abrir_assistente),
            ("Histórico e armazenamento", "F8", self.abrir_historico),
            ("Atualizações", "F6", self.abrir_atualizacoes),
            ("Escolher intervalo do Excel", "F7", self.escolher_intervalo),
        ):
            menu.add_command(label=nome, accelerator=tecla, command=acao)
        try:
            menu.tk_popup(self.winfo_rootx()+30, self.winfo_rooty()+50, 0)
        finally:
            menu.grab_release()
            menu.destroy()
        return "break"

    def preferencias(self):
        """A pessoa decide se quer manter os ajustes para as próximas aberturas."""
        janela = ui.nova_janela(self, "Acessibilidade", 550, 490)
        tema = tk.StringVar(janela, ui.TEMA)
        tamanho = tk.StringVar(janela, f"{ui.TAMANHO}%")
        ajuda = tk.BooleanVar(janela, self.modo_iniciante)
        lembrar = tk.BooleanVar(janela, self.lembrar_acesso)

        def aplicar():
            valores = tema.get(), int(tamanho.get()[:-1]), ajuda.get()
            self._lembrar_ajustes(*valores, lembrar.get(), janela)
            janela.destroy()
            self.aplicar_preferencias(*valores)

        ui.botao(janela, principal=True, text="Aplicar ajustes", height=42,
                 command=aplicar).pack(side="bottom", fill="x", padx=22, pady=(6, 18))
        corpo = ctk.CTkScrollableFrame(janela, fg_color=ui.FUNDO, scrollbar_button_color=ui.BORDA)
        corpo.pack(fill="both", expand=True, padx=(12, 4), pady=(10, 0))
        ui.texto(corpo, "Acessibilidade", 21, negrito=True).pack(anchor="w", padx=8, pady=6)
        ui.texto(corpo, "Use PgUp e PgDn para percorrer esta janela.", 13, ui.SUAVE).pack(anchor="w", padx=8)
        # O foco do Tab passa pelos controles. As páginas também alcançam os textos de ajuda.
        for tecla, direcao in (("Prior", -1), ("Next", 1)):
            janela.bind(f"<{tecla}>", lambda e, d=direcao: corpo.master.yview_scroll(d, "pages"))
        ui.texto(corpo, "Daltonismo claro ou escuro usa azul e âmbar. Os avisos também têm texto. "
                 "F3 lê o estado da linha. F11 abre as ferramentas e os campos opcionais de RH.",
                 13, ui.SUAVE, wraplength=ui.tamanho_px(428), justify="left").pack(anchor="w", padx=8, pady=5)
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
        ui.caixa(opcoes, variable=ajuda, text="Modo iniciante com dicas e brilho suave nos passos").grid(
            row=2, column=0, columnspan=2, sticky="w", padx=13, pady=(15, 5))
        ui.caixa(opcoes, variable=lembrar, text="Lembrar estes ajustes neste computador").grid(
            row=3, column=0, columnspan=2, sticky="w", padx=13, pady=(5, 15))
        ui.texto(corpo, "Armazenamento local", 15, ui.CIANO, True).pack(anchor="w", padx=8, pady=(8, 4))
        ui.texto(corpo, "Na tela principal, pressione F8 para escolher entre Desativado, Manual e Automático.",
                 12, ui.SUAVE, wraplength=ui.tamanho_px(450), justify="left").pack(anchor="w", padx=8, pady=(0, 12))
        ui.texto(corpo, "Atalhos do teclado", 15, ui.CIANO, True).pack(anchor="w", padx=8)
        for atalho, tarefa in (
            ("Ctrl + 1 a 5", "Executar uma das cinco etapas"),
            ("Tab / Shift + Tab", "Avançar ou voltar entre os controles"),
            ("Espaço / Enter", "Marcar ou ativar o item em foco"),
            ("F2 / F3", "Ler o foco e a etapa / conferir uma linha"),
            ("← e →", "Rolar as colunas da prévia"),
            ("F4", "Perfis e lotes ou opções da lista em foco"),
            ("F6", "Atualizações do aplicativo"),
            ("F7", "Escolher intervalo do Excel"),
            ("F5", "Importar uma tabela de SQLite ou PostgreSQL local"),
            ("F9", "Conferir sugestões da IA local"),
            ("F8", "Histórico e preferência de salvamento"),
            ("F10", "Abrir o menu de ações"),
            ("Ctrl + E", "Escolher um exemplo fictício"),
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

    def _lembrar_ajustes(self, tema, tamanho, iniciante, lembrar, janela):
        if not (self.lembrar_acesso or lembrar):
            return
        try:
            guardar_ajustes(tema, tamanho, iniciante, lembrar)
            self.lembrar_acesso = lembrar
        except OSError:
            messagebox.showwarning("Ajustes desta sessão",
                                   "Não consegui atualizar as preferências salvas. "
                                   "As mudanças valem apenas até fechar o aplicativo.", parent=janela)

    def alterar_tamanho(self, direcao):
        atual = ui.TAMANHOS.index(ui.TAMANHO)
        indice = max(0, min(atual + direcao, len(ui.TAMANHOS)-1)) if direcao else 0
        self._lembrar_ajustes(ui.TEMA, ui.TAMANHOS[indice], self.modo_iniciante, self.lembrar_acesso, self)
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
        # A tabela é recriada ao mudar o zoom. Preserve a linha em leitura.
        item = self.tabela.focus()
        linha_atual = self.tabela.index(item) if item else None
        foco_na_previa = self.focus_get() == self.tabela
        horizontal = self.tabela.xview()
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
            registros = self.tabela.get_children()
            if linha_atual is not None and linha_atual < len(registros):
                item = registros[linha_atual]
                self.tabela.focus(item)
                self.tabela.selection_set(item)
                self.tabela.see(item)
            if horizontal:
                self.tabela.xview_moveto(horizontal[0])
        elif self.aceita_arrastar:
            self.dica.configure(text="Arraste Excel, CSV, TSV, TXT, JSON ou SQLite para cá ou clique para escolher.")
        self._trocar_aba(aba_atual)
        for botao, estado in zip(self.passos, estados):
            botao.configure(state=estado)
        self._destacar_passo(passo)
        self.after_idle(lambda: teclado.focar(self.tabela if foco_na_previa else self.botao_ajuda))
