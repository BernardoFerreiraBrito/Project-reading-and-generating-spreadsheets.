# Fase 5 • Ferramentas, inclusão, automação e relatórios locais
# scripts/rotinas.py cuida da prévia do lote. scripts/motor.py aplica a limpeza.
# scripts/painel_local.py exibe o painel. scripts/indicadores.py faz as contas.
# Este arquivo controla as cinco etapas. Veja também a pasta scripts.
# visual.py cuida de cores e fontes. acessibilidade.py cuida do teclado e da ajuda.
# soltar_arquivos.py recebe os arquivos arrastados para a janela no Windows.
"""Janela local para selecionar, limpar, organizar e exportar planilhas."""

from __future__ import annotations

import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Quando o usuário abre pelo Windows, pode não existir um console para os avisos.
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# Em modo de integração o programa não inicia janela, histórico ou atualizações.
if __name__ == "__main__" and len(sys.argv) > 1:
    from scripts.integracao import executar
    sys.exit(executar(sys.argv[1:]))

import customtkinter as ctk
import pandas as pd

from scripts import visual as ui
from scripts import aprendizado, inclusao, diario, teclado, motor, delimitados, versao, qualidade
from scripts.trabalhos import Historico
from scripts.motor import sugerir_tipo, validar_cpf, formatar_cpf, converter_datas, converter_valor
from scripts import series_sgs as sgs
from scripts.acessibilidade import Apoio, DICAS
from scripts.cenarios import detectar
from scripts.leitura import (EscolherArea, EXTENSOES, FILTROS, TEXTOS, SEPARADORES, ler_arquivo,
                             listar_tabelas, origem_registro)


TIPOS_DE_COLUNA = [
    "Texto",
    "Nome",
    "CPF",
    "Data", "Data BR", "Data Europa", "Data EUA", "Data Excel",
    "Valor",
    "Produto",
    "Vendedor",
    "Cidade",
    "Estado",
    "Número",
]

# Cada modelo sugere um nome de saída. Exportar pessoas preserva a base de vendas.
PASTA_SAIDA = versao.SAIDA
from scripts.setores import ARQUIVOS as ARQUIVOS_SETORES
BASES_RELATORIO = {
    **ARQUIVOS_SETORES,
    "Vendas": "dados_limpos.xlsx",
    "Pessoas": "pessoas_limpos.xlsx",
    "Financeiro": "financeiro_limpos.xlsx",
    "Genérico": "generico_limpos.xlsx",
}
TIPOS_DE_RELATORIO = list(BASES_RELATORIO)


def verificar_destino(destino: Path, tipo: str, originais: list[str]) -> str | None:
    """Devolve um aviso se o destino for um original ou a base de outro painel."""
    destino = destino.resolve()
    if destino in {Path(caminho).resolve() for caminho in originais}:
        return "Escolha um nome novo. O arquivo original nunca será substituído."
    for outro_tipo, nome in BASES_RELATORIO.items():
        if outro_tipo != tipo and destino == (PASTA_SAIDA / nome).resolve():
            return (
                f"O arquivo {nome} está reservado para o painel {outro_tipo}. "
                f"Para {tipo}, use {BASES_RELATORIO[tipo]} "
                "ou escolha outro arquivo."
            )
    return None


class AplicativoPlanilhas(Apoio, ctk.CTk):
    """Interface inicial para escolher arquivos, abas e colunas."""

    def __init__(self) -> None:
        super().__init__()
        ui.escolher()
        self.title(ui.NOME)
        escala = self._get_window_scaling()
        largura = min(1320, int((self.winfo_screenwidth() - 36) / escala))
        altura = min(835, int((self.winfo_screenheight() - 100) / escala))
        self.geometry(f"{largura}x{altura}")
        self.minsize(min(960, largura), min(570, altura))

        self.ocupado = False
        self.motivos = {}
        self.faixa_aviso = None
        self.arquivos: list[str] = []
        # Se duas fontes têm várias tabelas, cada arquivo lembra a sua escolha.
        self.tabelas_escolhidas: dict[str, str] = {}
        self.separadores: dict[str, str] = {}
        self.escolhendo_separador = False
        self.intervalos = {}  # Uma escolha por arquivo e por aba na seleção atual.
        self.arquivos_ativos: list[str] = []
        self.dados: pd.DataFrame | None = None
        self.dados_limpos: pd.DataFrame | None = None
        self.dados_exportar: pd.DataFrame | None = None
        # Guarda arquivo e número da linha de origem após juntar arquivos.
        self.origens_linha: dict[object, dict[str, object]] = {}
        self.colunas_escolhidas: dict[str, tk.BooleanVar] = {}
        self.tipos_colunas: dict[str, str] = {}
        self.opcoes_limpeza: dict[str, tk.BooleanVar] = {}
        self.linhas_problema: list[dict[str, object]] = []
        self.resumo_limpeza: dict[str, int] = {}
        self.caminho_exportado: Path | None = None
        self.rotulo_arquivo = tk.StringVar(value="")
        self.rotulo_aba = tk.StringVar(value="")
        self.rotulo_tipo_relatorio = tk.StringVar(value="Genérico")
        self.mensagem = tk.StringVar(value="Seus arquivos ficam neste computador. A limpeza é feita em uma cópia.")
        self.texto_previa = "Até 100 linhas"
        self.colunas_visiveis = []
        self.historico = Historico(self)
        self.preparar_acesso()
        self.bind("<F11>", lambda e: diario.abrir(self))
        self.protocol("WM_DELETE_WINDOW", self.fechar_aplicativo)
        self.bind("<Alt-F4>", lambda e: self.fechar_aplicativo())
        self._montar_interface()
        teclado.preparar(self)
        # A área de soltar arquivos só existe quando a tela terminou de ser montada.
        self.after_idle(self._ativar_arrastar)
        from scripts import atualizar
        self.after(1700, lambda: atualizar.iniciar(self))

    def fechar_aplicativo(self):
        if self.ocupado:
            self.bell()
            return
        if getattr(self, "worker_monitor", None) and self.worker_monitor.is_alive():
            self.monitor.parar.set()
            self.mensagem.set("Finalizando o arquivo atual antes de fechar…")
            self.after(250, self.fechar_aplicativo)
            return
        self.destroy()

    def _montar_interface(self) -> None:
        """Os cinco passos permanecem na mesma ordem em qualquer tamanho de janela."""
        self.configure(fg_color=ui.FUNDO)
        if sys.platform == "win32":
            self.after(300, lambda: self.iconbitmap(str(ui.RECURSOS / "aplicativo.ico")))
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=24, pady=(17, 16))
        ui.icone(topo, "marca", ui.FUNDO).pack(side="left")
        marca = ui.texto(topo, ui.NOME, 21, negrito=True)
        marca.pack(side="left", padx=12)
        self.botao_ajuda = ui.botao(topo, text="Acessibilidade   F1",
                                   command=self.preferencias, width=ui.tamanho_px(156), height=36)
        self.botao_ajuda.pack(side="right")
        self.botao_perfis = ui.botao(topo, text="Perfis e lotes   F4", width=ui.tamanho_px(148),
                                     height=36, command=self.abrir_rotinas)
        self.botao_perfis.pack(side="right", padx=(0, 10))
        self.botao_atualizar = ui.botao(topo, text="Atualizações   F6", height=36,
                                       width=ui.tamanho_px(145), command=self.abrir_atualizacoes)
        self.botao_atualizar.pack(side="right", padx=(0, 10))
        local = ui.texto(topo, "   ●   Modo local   ", 12, ui.VERDE, True,
                         fg_color=ui.SUCESSO, corner_radius=14)

        def ajustar_topo(evento):
            # Em tela estreita, mantenha todos os atalhos visíveis.
            espaco = evento.width / self._get_window_scaling() * 100 / ui.TAMANHO
            marca.configure(text=ui.NOME if espaco > 816 else "Task" if espaco > 620 else "")
            if espaco > 985 and not local.winfo_manager():
                local.pack(side="right", ipady=5, padx=8)
            elif espaco <= 985 and local.winfo_manager():
                local.pack_forget()
            for botao, nome, tecla in ((self.botao_ajuda, "Acessibilidade", "F1"),
                                       (self.botao_perfis, "Perfis e lotes", "F4"),
                                       (self.botao_atualizar, "Atualizações", "F6")):
                reduzido = espaco < 600
                botao.configure(text=tecla if reduzido else f"{nome}   {tecla}",
                                width=ui.tamanho_px(57 if reduzido else 156))
        topo.bind("<Configure>", ajustar_topo, add="+")

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=19, pady=(0, 10))
        acoes = [
            ("Selecionar", self.selecionar_arquivos),
            ("Conferir", self.conferir),
            ("Limpar", self.limpar_dados),
            ("Exportar", self.abrir_organizacao_exportacao),
            ("Relatório", self.abrir_painel),
        ]
        self.passos = []
        for i, (nome, acao) in enumerate(acoes):
            barra.grid_columnconfigure(i, weight=1, uniform="passos")
            botao = ctk.CTkButton(
                barra, text=f"0{i + 1}    {nome}", command=acao, height=44, width=90,
                font=ui.fonte(14, True), corner_radius=10, border_width=1,
                text_color_disabled=ui.SUAVE, state="disabled" if i else "normal",
            )
            botao.grid(row=0, column=i, sticky="ew", padx=5)
            self.passos.append(botao)
        (self.botao_selecionar, self.botao_conferir, self.botao_limpar,
         self.botao_exportar, self.botao_relatorio) = self.passos
        self.dica_etapa = ui.texto(self, cor=ui.LILAS, negrito=True,
                                   anchor="w", justify="left", wraplength=870)
        self.dica_etapa.pack(fill="x", padx=26, pady=(0, 10))
        self._destacar_passo(1)

        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.pack(side="bottom", fill="x", padx=25, pady=(10, 13))
        self.botao_historico = ui.botao(rodape, text="Histórico   F8", command=self.abrir_historico,
                                       height=32, width=ui.tamanho_px(204))
        self.botao_historico.pack(side="right", padx=(12, 0))
        self.historico.atualizar_rotulo()
        ui.botao(rodape, text="IA local   F9", command=self.abrir_assistente, height=32,
                 width=ui.tamanho_px(105)).pack(side="right", padx=(9, 0))
        ui.botao(rodape, text="Ferramentas   F11", command=lambda: diario.abrir(self), height=32,
                 width=ui.tamanho_px(149)).pack(side="right", padx=(9, 0))
        ui.botao(rodape, text="SQL   F5", command=self.abrir_sql, height=32,
                 width=ui.tamanho_px(85)).pack(side="right", padx=(9, 0))
        ui.texto(rodape, "●", 13, ui.CIANO).pack(side="left", padx=(0, 8))
        aviso = ui.texto(rodape, cor=ui.SUAVE, textvariable=self.mensagem,
                         anchor="w", justify="left", wraplength=850)
        aviso.pack(side="left", fill="x", expand=True)
        rodape.bind("<Configure>", lambda e: aviso.configure(
            wraplength=max(175, int(e.width / self._get_window_scaling()) - 80 - ui.tamanho_px(560))))

        area = self.area_trabalho = ctk.CTkFrame(self, fg_color="transparent")
        area.pack(fill="both", expand=True, padx=24)
        # Reserve a largura da barra lateral e entregue todo o restante à tabela.
        # Isso também funciona quando trocamos o tema de uma janela já aberta.
        esquerda = ctk.CTkFrame(area, width=ui.tamanho_px(322), height=1, fg_color="transparent")
        esquerda.pack(side="left", fill="y", padx=(0, 16))
        esquerda.grid_propagate(False)
        esquerda.grid_columnconfigure(0, weight=1)
        esquerda.grid_rowconfigure(1, weight=1)
        direita = ctk.CTkFrame(area, fg_color="transparent", width=160, height=100)
        direita.pack(side="left", fill="both", expand=True)
        direita.grid_propagate(False)
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(1, weight=1)
        self._montar_fonte(esquerda)
        self._montar_ajustes(esquerda)
        self._montar_indicadores(direita)
        self._montar_tabela(direita)

    def _destacar_passo(self, numero: int) -> None:
        """O ciano indica a próxima ação. O texto continua visível em todos os passos."""
        self.passo_atual = numero
        if self.modo_iniciante:
            self.dica_etapa.configure(text=f"Passo {numero} de 5    ·    {DICAS[numero]}")
        else:
            self.dica_etapa.configure(text=f"Passo {numero} de 5    ·    F10 abre o menu de ações")
        for i, botao in enumerate(self.passos, start=1):
            if i == numero:
                cores = (ui.CIANO, ui.CIANO, ui.TINTA, ui.VERDE)
            elif i < numero:
                cores = (ui.SUCESSO, ui.BORDA, ui.VERDE, ui.HOVER)
            else:
                cores = (ui.PAINEL, ui.BORDA, ui.TEXTO, ui.CAMPO)
            botao.configure(fg_color=cores[0], border_color=cores[1],
                            text_color=cores[2], hover_color=cores[3])
        ui.destacar(self, numero)

    def _mostrar_intervalo(self):
        caminho = self._caminho_atual()
        if caminho and Path(caminho).suffix.lower() == ".xlsx":
            self.botao_intervalo.pack(side="right")
        else:
            self.botao_intervalo.pack_forget()

    def _montar_fonte(self, pai) -> None:
        fonte = ui.painel(pai)
        fonte.grid(row=0, column=0, sticky="ew", pady=(0, 13))
        fonte.grid_columnconfigure(0, weight=1)
        cabecalho = ctk.CTkFrame(fonte, fg_color="transparent")
        cabecalho.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(10, 8))
        ui.texto(cabecalho, "Fonte de dados", 16, negrito=True).pack(side="left")
        self.botao_intervalo = ui.botao(cabecalho, text="Área   F7", width=ui.tamanho_px(85),
                                       height=28, command=self.escolher_intervalo)
        self._mostrar_intervalo()
        self.rotulo_arquivo.set("Nenhum arquivo selecionado")
        self.rotulo_aba.set("Nenhuma seleção")
        self.menu_arquivos = ui.menu(fonte, variable=self.rotulo_arquivo, state="disabled",
                                    values=[""], command=self._ao_mudar_arquivo)
        self.menu_abas = ui.menu(fonte, variable=self.rotulo_aba, state="disabled",
                                values=[""], command=self._ao_mudar_aba)
        self.menu_tipo_relatorio = ui.menu(
            fonte, variable=self.rotulo_tipo_relatorio, values=TIPOS_DE_RELATORIO,
            state="disabled", command=self._alterar_relatorio,
        )
        linhas = []
        for i, (nome, menu) in enumerate((
            ("Arquivo", self.menu_arquivos), ("Aba ou tabela", self.menu_abas),
            ("Modelo de relatório", self.menu_tipo_relatorio),
        )):
            rotulo = ui.texto(fonte, nome, 12, ui.SUAVE, True)
            if menu is self.menu_abas:
                self.legenda_abas = rotulo
            linhas.append((rotulo, menu, nome))
        compacto = None

        def ajustar_fonte(evento=None):
            # Numa tela baixa, colocamos cada rótulo ao lado do seu menu.
            # Assim a lista de colunas continua acessível mesmo com zoom.
            nonlocal compacto
            altura = evento.height if evento else pai.winfo_height()
            reduzir = altura < 490 * self._get_window_scaling()
            if reduzir == compacto:
                return
            compacto = reduzir
            fonte.grid_columnconfigure(0, weight=0 if reduzir else 1)
            fonte.grid_columnconfigure(1, weight=1 if reduzir else 0)
            for i, (rotulo, menu, nome) in enumerate(linhas):
                rotulo.configure(text="Separador" if i == 1 and self.escolhendo_separador
                                  else "Modelo" if reduzir and i == 2 else nome)
                rotulo.grid(row=2*i+1, column=0, sticky="w", padx=(15, 6), pady=(0, 8))
                menu.grid(row=2*i+(1 if reduzir else 2), column=int(reduzir), sticky="ew",
                          padx=(0 if reduzir else 15, 15), pady=(0, 8 if reduzir else 10))

        ajustar_fonte()
        pai.bind("<Configure>", ajustar_fonte, add="+")
        self.botao_juntar = ui.botao(fonte, text="Juntar arquivos compatíveis",
                                     command=self.juntar_arquivos_compativeis, height=31)
        self.botao_juntar.grid(row=7, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 12))
        self.botao_juntar.grid_remove()

    def _montar_ajustes(self, pai) -> None:
        painel = ui.painel(pai)
        painel.grid(row=1, column=0, sticky="nsew")
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_rowconfigure(1, weight=1)
        self.abas_ajustes = ctk.CTkSegmentedButton(
            painel, values=["Colunas", "Limpeza"], command=self._trocar_aba,
            fg_color=ui.FUNDO, selected_color=ui.ABA, selected_hover_color=ui.HOVER,
            unselected_color=ui.FUNDO, unselected_hover_color=ui.CAMPO, text_color=ui.TEXTO,
            font=ui.fonte(13, True), height=37, corner_radius=10, dynamic_resizing=False,
        )
        self.abas_ajustes.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 7))
        def lista():
            return ctk.CTkScrollableFrame(
                painel, fg_color=ui.PAINEL, width=100, height=20, corner_radius=0,
                scrollbar_button_color=ui.SUAVE, scrollbar_button_hover_color=ui.CIANO,
            )
        self.lista_colunas = lista()
        self.lista_opcoes_limpeza = lista()
        self.lista_colunas.grid_columnconfigure(0, weight=1)
        ui.texto(self.lista_colunas, "Selecione um arquivo para ver as colunas.",
                 cor=ui.SUAVE, wraplength=230).grid(pady=10)
        self._montar_opcoes_limpeza()
        self._trocar_aba("Limpeza")

    def _trocar_aba(self, nome: str) -> None:
        self.abas_ajustes.set(nome)
        for titulo, lista in (("Colunas", self.lista_colunas), ("Limpeza", self.lista_opcoes_limpeza)):
            if titulo == nome:
                lista.grid(row=1, column=0, sticky="nsew", padx=(13, 7), pady=(0, 12))
            else:
                lista.grid_forget()

    def _montar_indicadores(self, pai) -> None:
        faixa = ctk.CTkFrame(pai, fg_color="transparent")
        faixa.grid(row=0, column=0, sticky="ew", pady=(0, 13))
        self.contadores = []
        for i, (nome, imagem, cor) in enumerate((
            ("Arquivos", "arquivos", ui.CIANO), ("Linhas", "linhas", ui.LILAS),
            ("Colunas", "colunas", ui.VERDE), ("Ocorrências", "alertas", ui.LARANJA),
        )):
            faixa.grid_columnconfigure(i, weight=1, uniform="resumo")
            bloco = ui.painel(faixa, width=1, height=82)
            bloco.grid(row=0, column=i, sticky="ew", padx=(0 if not i else 5, 0 if i == 3 else 5))
            bloco.grid_propagate(False)
            bloco.grid_rowconfigure((0, 1), weight=1)
            bloco.grid_columnconfigure(0, weight=1)
            ui.texto(bloco, nome, 12, ui.SUAVE, True).grid(
                row=0, column=0, sticky="sw", padx=(14, 0), pady=(3, 0))
            valor = ui.texto(bloco, "—", 23, cor, True)
            valor.grid(row=1, column=0, sticky="nw", padx=(14, 0), pady=(0, 8))
            icone = ui.icone(bloco, imagem)
            def ajustar(evento, desenho=icone):
                if evento.width > ui.tamanho_px(154) * self._get_window_scaling():
                    desenho.grid(row=0, column=1, rowspan=2, padx=(2, 13))
                else:
                    desenho.grid_remove()
            bloco.bind("<Configure>", ajustar, add="+")
            self.contadores.append(valor)

    def _montar_tabela(self, pai) -> None:
        painel = ui.painel(pai)
        painel.grid(row=1, column=0, sticky="nsew")
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_rowconfigure(2, weight=1)
        faixa = ctk.CTkFrame(painel, fg_color="transparent")
        faixa.grid(row=0, column=0, sticky="ew", padx=18, pady=(15, 14))
        ui.texto(faixa, "Prévia dos dados", 17, negrito=True).pack(side="left")
        self.legenda = ui.texto(faixa, "Até 100 linhas", 12, ui.SUAVE)
        self.legenda.pack(side="left", padx=13)
        self.situacao = ui.texto(faixa, "   Aguardando arquivo   ", 12, ui.LILAS, True,
                                 fg_color=ui.NOTA, corner_radius=8)
        self.situacao.pack(side="right", ipady=4)
        def ajustar_legenda(evento):
            if evento.width < ui.tamanho_px(470) * self._get_window_scaling():
                self.legenda.pack_forget()
            elif not self.legenda.winfo_manager():
                self.legenda.pack(side="left", padx=13)
        faixa.bind("<Configure>", ajustar_legenda, add="+")
        ctk.CTkFrame(painel, fg_color=ui.BORDA, height=1).grid(row=1, column=0, sticky="ew", padx=1)
        self.area_aviso = ctk.CTkFrame(painel, fg_color="transparent", height=1)
        self.area_aviso.grid(row=1, column=0, sticky="ew", padx=10)
        self.faixa_aviso = None
        self.quadro_tabela = tk.Frame(painel, bg=ui.PAINEL)
        quadro = self.quadro_tabela
        quadro.grid_columnconfigure(0, weight=1)
        quadro.grid_rowconfigure(0, weight=1)
        ui.configurar_tabela(self)
        self.tabela = ttk.Treeview(quadro, show="headings", style="Dados.Treeview", height=1)
        self.tabela.tag_configure("par", background=ui.PAR)
        self.tabela.tag_configure("impar", background=ui.PAINEL)
        self.tabela.tag_configure("pendencia", foreground=ui.ALERTA)
        cores = dict(fg_color=ui.PAINEL, button_color=ui.SUAVE, button_hover_color=ui.CIANO)
        vertical = ctk.CTkScrollbar(quadro, orientation="vertical", command=self.tabela.yview, **cores)
        horizontal = ctk.CTkScrollbar(quadro, orientation="horizontal", command=self.tabela.xview, **cores)
        self.tabela.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tabela.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.inicio = ctk.CTkFrame(painel, fg_color=ui.PAINEL)
        self.inicio.grid(row=2, column=0, sticky="nsew", padx=12, pady=12)
        convite = ctk.CTkFrame(self.inicio, fg_color=ui.PAINEL)
        convite.place(relx=0.5, rely=0.48, anchor="center")
        desenho = ui.icone(convite, "importar")
        desenho.pack()
        self.chamada = ui.texto(convite, "Escolha sua fonte de dados", 21, negrito=True)
        self.chamada.pack(pady=(7, 6))
        self.dica = ui.texto(convite, "Clique para abrir Excel, CSV, TSV, TXT, JSON ou SQLite.",
                              14, ui.SUAVE, wraplength=450)
        self.dica.pack()
        for item in convite.winfo_children():
            item.configure(cursor="hand2")
            item.bind("<Button-1>", lambda e: self._acao_inicial())
        self.exemplo = ui.botao(convite, text="Experimentar com dados fictícios",
                                 command=self.escolher_exemplo, height=37, width=ui.tamanho_px(250))
        self.exemplo.pack(pady=(17, 0))
        def adaptar_convite(evento):
            escala = self._get_window_scaling()
            if evento.height < ui.tamanho_px(312) * escala:
                desenho.pack_forget()
            elif not desenho.winfo_manager():
                desenho.pack(before=self.chamada)
            largura = max(210, min(580, int(evento.width / escala) - 24))
            self.dica.configure(wraplength=largura)
            self.chamada.configure(wraplength=largura)
        self.inicio.bind("<Configure>", adaptar_convite, add="+")

    def _acao_inicial(self):
        if self.dados is not None and self.colunas_escolhidas:
            self._trocar_aba("Colunas")
        else:
            self.selecionar_arquivos()

    def _montar_opcoes_limpeza(self) -> None:
        """As regras valem para as colunas marcadas na aba ao lado."""
        rotulos = {
            "revisar_rh": "Revisão de RH por matrícula",
            "remover_vazias": "Remover linhas vazias",
            "remover_duplicadas": "Remover linhas duplicadas",
            "tirar_espacos": "Remover espaços extras",
            "padronizar_nomes": "Padronizar nomes e categorias",
            "tratar_cpf": "Validar CPFs e recuperar zeros iniciais",
            "padronizar_datas": "Padronizar datas e marcar inválidas",
            "converter_valores": "Converter valores em números",
            "revisar_campos": "Avisar sobre lacunas e inconsistências",
            **aprendizado.OPCOES,
        }
        self.omitir_colunas = getattr(self, "omitir_colunas", {})
        self.rotulos_regras = rotulos
        ui.botao(self.lista_opcoes_limpeza, text="Analisar colunas · IA", command=self.analisar_colunas,
                 height=32).pack(fill="x", padx=4, pady=4)
        for chave, rotulo in rotulos.items():
            padrao = chave not in aprendizado.OPCOES and chave != "revisar_rh"
            marcado = tk.BooleanVar(value=padrao or chave == "detectar_padroes")
            self.opcoes_limpeza[chave] = marcado
            controle = ui.caixa(self.lista_opcoes_limpeza, text=rotulo, variable=marcado,
                     command=self._explicar_rh if chave == "revisar_rh" else self._alterar_regras
                     )
            controle.pack(anchor="w", padx=4, pady=4)
            if chave == "revisar_rh":
                self.caixa_rh = controle
            elif chave == "remover_vazias":
                self.caixa_vazias = controle
        self.incluir_rh = ui.botao(self.lista_opcoes_limpeza, text="Incluir dados autodeclarados?",
                                   command=lambda: inclusao.abrir(self), height=32)
        self._mostrar_rh()

    def analisar_colunas(self):
        if self.dados is None or not any(v.get() for v in self.colunas_escolhidas.values()):
            messagebox.showinfo("Analisar colunas", "Abra um arquivo e marque as colunas que deseja analisar.", parent=self)
            return
        from scripts import diagnostico
        return diagnostico.abrir(self)

    def _mostrar_rh(self):
        if self.dados is not None and self.rotulo_tipo_relatorio.get() in inclusao.MODELOS:
            self.incluir_rh.pack(before=self.caixa_vazias, anchor="w", padx=4, pady=6)
        else:
            self.incluir_rh.pack_forget()
        if self.dados is not None and motor.rh.aplicavel(self.dados.columns):
            self.caixa_rh.pack(before=self.caixa_vazias, anchor="w", padx=4, pady=4)
        else:
            self.caixa_rh.pack_forget()

    def _explicar_rh(self):
        opcao = self.opcoes_limpeza["revisar_rh"]
        if opcao.get():
            aceitar = messagebox.askokcancel(
                "Aplicar revisão de RH?",
                "Para equipes com matrícula. Padroniza telefone, e-mail, UF e categorias. "
                "Pode completar zeros à esquerda do CPF quando os dígitos conferem. "
                "Se a regra correspondente estiver ativa, separa CPFs e datas inválidos, "
                "nascimentos futuros ou com mais de 120 anos e salários sem valor positivo. "
                "E-mails inválidos também ficam em branco na cópia. Confira os originais em Linhas com problema.\n\n"
                "Só consolida matrículas quando todas as colunas ficam equivalentes. "
                "Se houver conflito, mantém os registros para revisão.", parent=self, default="cancel")
            if not aceitar:
                opcao.set(False)
                return
        self._alterar_regras()

    def _alterar_relatorio(self, tipo):
        self._mostrar_rh()
        self.historico.painel = None
        # A seleção e os filtros da última exportação continuam valendo.
        proximo = "Clique em Relatório." if self.dados_limpos is not None else "Confira as colunas e clique em Limpar."
        self.mensagem.set(f"Modelo {tipo} escolhido. {proximo}")

    def _alterar_regras(self):
        if self.dados_limpos is not None:
            self._invalidar_limpeza()
            self.conferir()
            self.mensagem.set("Opções alteradas. Clique em Limpar para aplicar as novas regras.")

    def _invalidar_limpeza(self):
        self.historico.painel = None
        self.dados_limpos = self.dados_exportar = self.caminho_exportado = None
        self.linhas_problema = []
        self.motivos = {}
        self.excluidas = {}
        self.resumo_limpeza = {}
        self.botao_exportar.configure(state="disabled")
        self.botao_relatorio.configure(state="disabled")

    def _ao_mudar_tipo(self, coluna: str, tipo: str) -> None:
        self.tipos_colunas[coluna] = tipo
        self.omitir_colunas.pop(coluna, None)
        self._alterar_regras()

    _valor_vazio = staticmethod(motor.valor_vazio)

    def corrigir_celula(self, indice, coluna, valor):
        if not self.dados.index.is_unique or indice not in self.dados.index or coluna not in self.dados:
            return False
        return self.limpar_dados(silencioso=True, alteracoes={(indice,coluna):valor})

    def limpar_dados(self, silencioso=False, *, alteracoes=None, restaurar=None, simular=False):
        """O lote é calculado uma vez. Só a confirmação publica a cópia na tela."""
        if self.dados is None:
            messagebox.showinfo("Selecione um arquivo", "Selecione e confira uma planilha antes de limpar.")
            return

        colunas_marcadas = [
            nome for nome, marcada in self.colunas_escolhidas.items() if marcada.get()
        ]
        if not colunas_marcadas:
            messagebox.showinfo("Escolha colunas", "Marque pelo menos uma coluna antes de limpar.")
            return

        if getattr(self,"ocupado",False):
            return
        # A mesma função é chamada na limpeza individual e no processamento de uma pasta.
        regras = {chave: opcao.get() for chave, opcao in self.opcoes_limpeza.items()}
        if regras.get("revisar_rh") and not motor.rh.aplicavel(colunas_marcadas):
            messagebox.showwarning("Revisão de RH", "Marque Matrícula e pelo menos uma coluna de cargo, departamento, salário ou admissão.")
            return
        try:
            from scripts import correcoes
            dados = self.dados if restaurar is None else restaurar
            tipos = self.tipos_colunas.copy()
            origens, fontes = self.origens_linha, list(self.arquivos_ativos)
            omitir = getattr(self,"omitir_colunas",{}).copy()
            def limpar_e_conferir(etapa):
                base = correcoes.preparar(dados, alteracoes) if alteracoes is not None else dados
                try:
                    memoria = aprendizado.carregar() if regras.get("detectar_padroes") else []
                except (ValueError, OSError):
                    memoria = []
                resultado = motor.limpar(base, tipos, colunas_marcadas, regras, origens, fontes,
                                         etapa=etapa, memoria=memoria)
                aprendizado.retirar(base, resultado, colunas_marcadas, omitir)
                etapa("Organizando os avisos")
                revisao = qualidade.avaliar(resultado.motivos, resultado.dados.index, indexar=True)
                return base, resultado, revisao, colunas_marcadas
            preparado = ui.processar(self, "Validando as correções" if simular else "Limpando os dados",
                                     limpar_e_conferir, com_progresso=True)
        except Exception as erro:
            self._mostrar_erro("Confira os tipos e as regras antes de limpar", erro)
            return
        if simular:
            return preparado
        return self._receber_limpeza(*preparado, silencioso=silencioso)

    def _receber_limpeza(self, base, resultado, revisao, colunas_marcadas, *, silencioso=True):
        self.dados = base
        self.dados_exportar = self.caminho_exportado = None
        self.dados_limpos = limpos = resultado.dados
        self.resumo_limpeza = resultado.resumo
        if self.dados.attrs.get("areas_usadas"):
            self.resumo_limpeza["Áreas do Excel"] = self.dados.attrs["areas_usadas"]
        self.linhas_problema = resultado.problemas
        self.excluidas = resultado.excluidas
        self.motivos = resultado.motivos
        self.revisao_atual = revisao
        linhas_vazias_removidas = resultado.resumo["linhas_vazias_removidas"]
        duplicadas_removidas = resultado.resumo["linhas_duplicadas_removidas"]
        invalidos_cpf = resultado.resumo["cpfs_invalidos"]
        restaurados = resultado.resumo.get("cpfs_zeros_restaurados",0)
        datas_invalidas = resultado.resumo["datas_invalidas"]
        valores_invalidos = resultado.resumo["valores_invalidos"]
        colunas_previa = [c for c in colunas_marcadas if c in limpos]
        for coluna in colunas_marcadas:
            for sufixo in ("_valido", "_valida", "_moeda"):
                coluna_status = f"{coluna}{sufixo}"
                if coluna_status in limpos.columns:
                    colunas_previa.append(coluna_status)
        self._mostrar_previa(colunas_previa, revisao=revisao)

        from scripts import moedas
        siglas = set() if silencioso else {v for c in colunas_marcadas if c+"_moeda" in limpos
                  for v in limpos[c+"_moeda"].dropna().unique() if v in moedas.ACEITAS}
        aviso_moedas = ("Moedas distintas. Use o filtro Moeda no relatório para analisar cada uma. "
                        "O programa não converte câmbio.\n" if len(siglas)>1 else "")
        detalhes = "".join(f"{k} · {v}\n" for k,v in resultado.resumo.items()
                           if k.startswith("Colunas ") or k in aprendizado.OPCOES.values())
        resumo = (
            f"Limpeza concluída para {', '.join(self.arquivos_ativos)}.\n\n"
            f"Linhas vazias removidas: {linhas_vazias_removidas}\n"
            f"Linhas duplicadas removidas: {duplicadas_removidas}\n"
            f"CPFs inválidos: {invalidos_cpf} | Zeros recuperados em {restaurados} CPF(s)\n"
            f"Datas para revisar: {datas_invalidas} | Valores não reconhecidos: {valores_invalidos}\n"
            f"Ocorrências para conferir no F11: {len(self.linhas_problema)}\n"
            + ("Datas ambíguas? Ajuste o tipo em Colunas para Data BR, Data Europa ou Data EUA.\n" if datas_invalidas else "")
            + (f"Cabeçalhos repetidos removidos: {resultado.resumo['cabecalhos_removidos']}\n"
               if resultado.resumo.get("cabecalhos_removidos") else "")
            + detalhes + aviso_moedas + "O arquivo original continua intacto."
        )
        self.mensagem.set(
            f"Limpeza concluída. {linhas_vazias_removidas} linhas vazias e "
            f"{duplicadas_removidas} duplicadas removidas. {len(self.linhas_problema)} ocorrências. F11 para revisar."
        )
        self.botao_exportar.configure(state="normal")
        self.botao_relatorio.configure(state="normal")
        if hasattr(self, "historico"):
            self.historico.automatico("limpeza")
        if not silencioso:
            if revisao.linhas:
                messagebox.showinfo("Limpeza concluída com avisos",
                    (f"Zeros iniciais recuperados em {restaurados} CPF(s).\n" if restaurados else "") +
                    detalhes + aviso_moedas + revisao.explicar(self.origens_linha) + "\n\nVocê pode continuar. Para localizar cada aviso, "
                    "clique em Conferir linhas na prévia. O original está preservado.",
                    icon="warning", parent=self)
            else:
                messagebox.showinfo("Resumo da limpeza", resumo + "\n" + revisao.titulo)
        return True

    def abrir_historico(self):
        from scripts.janela_historico import abrir
        return abrir(self)

    def abrir_atualizacoes(self):
        return versao.abrir(self)

    def escolher_intervalo(self, sugestoes=None):
        from scripts import area_excel
        caminho = self._caminho_atual()
        if not caminho or Path(caminho).suffix.lower() != ".xlsx":
            messagebox.showinfo("Área da tabela", "Selecione um arquivo Excel e uma aba antes de usar F7.", parent=self)
            return
        try:
            return area_excel.abrir(self, caminho, self.rotulo_aba.get(), sugestoes)
        except Exception as erro:
            self._mostrar_erro("Não consegui mostrar as tabelas", erro)

    def abrir_rotinas(self):
        """O perfil guarda escolhas. A conferência vem antes de alterar a prévia."""
        from scripts.rotinas import Rotinas
        return Rotinas(self)

    def aplicar_perfil(self, perfil, mapa):
        """Usa a correspondência aprovada na cópia em memória, sem gravar no disco."""
        from scripts.perfis import aplicar_mapa

        novos = aplicar_mapa(self.dados, perfil, mapa)
        self._invalidar_limpeza()
        self.dados = novos
        self.omitir_colunas = {}
        self.tipos_colunas = {nome: perfil["tipos"].get(nome, sugerir_tipo(nome))
                              for nome in novos.columns}
        self._mostrar_selecao_de_colunas(list(novos.columns))
        for nome, caixa in self.colunas_escolhidas.items():
            caixa.set(nome in perfil["selecionadas"] or nome == sgs.COLUNA)
        for chave, valor in perfil["regras"].items():
            self.opcoes_limpeza[chave].set(valor)
        self.rotulo_tipo_relatorio.set(perfil["modelo"])
        self._mostrar_rh()
        self.conferir()
        self.mensagem.set(f"Perfil {perfil['nome']} aplicado à prévia. Confira os dados e clique em Limpar.")

    def abrir_painel(self):
        """O painel local funciona mesmo sem salvar a planilha em disco."""
        from scripts.painel_local import Painel
        if self.dados_limpos is not None:
            return Painel(self)

    def juntar_arquivos_compativeis(self) -> None:
        """Empilha arquivos que possuem os mesmos nomes de coluna."""
        if self.ocupado:
            return
        if self.dados is None or len(self.arquivos) < 2:
            messagebox.showinfo(
                "Selecione vários arquivos",
                "Selecione pelo menos dois arquivos antes de juntar.",
            )
            return

        if sgs.TODAS in self.menu_arquivos.cget("values"):
            self.rotulo_arquivo.set(sgs.TODAS)
            self._carregar_arquivo_atual()
            return
        colunas_esperadas = list(self.dados.columns)
        quadros: list[pd.DataFrame] = []
        origens: dict[int, dict[str, object]] = {}
        incluidos: list[str] = []
        ignorados: list[str] = []
        proximo_indice = 0

        arquivos = list(self.arquivos)
        tabelas, intervalos, separadores = self.tabelas_escolhidas.copy(), self.intervalos.copy(), self.separadores.copy()
        atual = tabelas.get(self._caminho_atual(), "")
        def juntar(notificar):
            nonlocal proximo_indice
            for posicao, caminho in enumerate(arquivos, 1):
                notificar(posicao, len(arquivos))
                try:
                    escolhida = tabelas.get(caminho)
                    quadro, _ = ler_arquivo(caminho, atual if escolhida is None else escolhida,
                                            permitir_primeira=escolhida is None,
                                            separador=separadores.get(caminho), conferir_areas=True,
                                            intervalo=intervalos.get((caminho, escolhida)))
                except Exception as erro:
                    ignorados.append(f"{Path(caminho).name} (falha ao ler: {erro})")
                    continue

                if set(quadro.columns) != set(colunas_esperadas):
                    ignorados.append(f"{Path(caminho).name} (colunas diferentes)")
                    continue

                nome_origem = Path(caminho).name
                # A ordem das chaves de um objeto JSON pode variar. Alinhe pelos nomes.
                if "intervalo" in quadro.attrs:
                    from scripts.area_excel import endereco
                    quadro.attrs["areas_usadas"] = f"{nome_origem} · {quadro.attrs['tabela']} · {endereco(quadro.attrs['intervalo'])}"
                quadros.append(quadro.loc[:, colunas_esperadas])
                incluidos.append(nome_origem)
                for linha in range(len(quadro)):
                    origens[proximo_indice + linha] = origem_registro(
                        caminho, quadro.attrs["tabela"], linha, quadro.attrs.get("linhas_fisicas", ()))
                proximo_indice += len(quadro)

            return pd.concat(quadros, ignore_index=True) if len(quadros)>=2 else None
        try:
            unidos = ui.processar(self,"Juntando arquivos", juntar, com_progresso=True,
                                  detalhe="Conferindo se as colunas são compatíveis antes de unir as linhas.")
        except Exception as erro:
            self._mostrar_erro("Não consegui juntar os arquivos",erro)
            return
        if len(quadros) < 2:
            detalhe = "\n".join(ignorados) if ignorados else "Nenhum arquivo compatível foi encontrado."
            messagebox.showinfo(
                "Não foi possível juntar",
                "Preciso de pelo menos dois arquivos com as mesmas colunas.\n\n"
                f"{detalhe}",
            )
            return

        self._invalidar_limpeza()
        self.dados = unidos
        areas = [q.attrs["areas_usadas"] for q in quadros if "areas_usadas" in q.attrs]
        if areas:
            self.dados.attrs["areas_usadas"] = " / ".join(areas)
        self.dados_limpos = None
        self.dados_exportar = None
        self.caminho_exportado = None
        self.botao_relatorio.configure(state="disabled")
        self.origens_linha = origens
        self.arquivos_ativos = incluidos
        self.linhas_problema = []
        self.resumo_limpeza = {}
        self.botao_exportar.configure(state="disabled")
        self.tipos_colunas = {
            coluna: self.tipos_colunas.get(coluna, sugerir_tipo(str(coluna)))
            for coluna in self.dados.columns
        }
        self._mostrar_selecao_de_colunas(list(self.dados.columns))
        self._mostrar_previa(list(self.dados.columns))

        mensagem = (
            f"Arquivos juntados: {', '.join(incluidos)}. "
            f"Total: {len(self.dados)} linhas."
        )
        if ignorados:
            mensagem += " Ignorados: " + "; ".join(ignorados)
        self.mensagem.set(mensagem)
        self.historico.automatico("importacao")
        messagebox.showinfo("Arquivos juntados", mensagem)

    def abrir_organizacao_exportacao(self) -> None:
        """Abre as opções de filtro, ordenação, nomes e ordem das colunas."""
        if self.dados_limpos is None:
            messagebox.showinfo(
                "Limpe os dados primeiro",
                "Clique em Limpar antes de organizar e exportar.",
            )
            return

        usar_recorte = self.historico.reaberto and self.dados_exportar is not None
        if usar_recorte:
            # Preserve a mesma seleção de linhas e os nomes que o usuário conferiu.
            copia = self.dados_exportar.copy(deep=True)
            nomes_originais = self.nomes_originais.copy()
            tipos = {c: self.tipos_colunas[orig] for c, orig in nomes_originais.items()
                     if orig in self.tipos_colunas}
        else:
            copia = self.dados_limpos.copy(deep=True)
            tipos = self.tipos_colunas.copy()
            nomes_originais = {nome: nome for nome in copia.columns}
        reservadas = [c for c in copia if inclusao.identificar(nomes_originais.get(c, c)) or inclusao.identificar(c)]
        if reservadas:
            incluir = messagebox.askyesnocancel("Dados de RH", "Incluir no Excel os campos " +
                ", ".join(reservadas) + "?\n\nSim inclui os campos em um arquivo legível. "
                "Não exporta sem eles. Cancelar volta à prévia. Confira a finalidade e o acesso ao arquivo.",
                parent=self, default="no")
            if incluir is None:
                return
            if not incluir:
                copia = copia.drop(columns=reservadas)
                for nome in reservadas:
                    nomes_originais.pop(nome, None)
                    tipos.pop(nome, None)
                if not len(copia.columns):
                    return messagebox.showinfo("Exportar", "Não sobraram colunas para salvar.", parent=self)
        janela = ui.nova_janela(self, "Organizar e exportar", 760, 616)
        ui.botao(janela, principal=True, text="Salvar arquivo novo",
                 command=lambda: salvar_arquivo(), height=42).pack(
            side="bottom", fill="x", padx=21, pady=(8, 16))
        ajustes = ctk.CTkScrollableFrame(
            janela, fg_color=ui.FUNDO, scrollbar_button_color=ui.BORDA, corner_radius=0)
        ajustes.pack(fill="both", expand=True, padx=(12, 3), pady=(9, 0))
        colunas = list(copia.columns)
        sem_coluna = "(sem coluna)"
        sem_ordenacao = "(sem ordenação)"
        opcoes_coluna = colunas or [sem_coluna]

        ui.texto(ajustes, "Organizar e exportar", 21, negrito=True).pack(
            anchor="w", padx=10, pady=(6, 3))
        ui.texto(ajustes, f"Modelo {self.rotulo_tipo_relatorio.get()}  •  "
                 "Estes ajustes só valem para a cópia.", 13, ui.SUAVE).pack(
            anchor="w", padx=10, pady=(0, 6))
        ui.texto(ajustes, "Antes de compartilhar, revise todas as abas. O Excel inclui colunas "
                 "desmarcadas e pode conter CPFs, valores originais e problemas de linhas filtradas.",
                 13, ui.LARANJA, True, wraplength=ui.tamanho_px(666), justify="left").pack(
            anchor="w", padx=10, pady=(0, 5))

        if usar_recorte:
            ui.texto(ajustes, f"Histórico com {len(copia)} linhas da última exportação. "
                     "Para usar a tabela completa, volte e clique em Limpar.",
                     13, ui.CIANO, True, wraplength=ui.tamanho_px(666), justify="left").pack(
                anchor="w", padx=10, pady=(0, 5))
        revisao = qualidade.avaliar(self.motivos, copia.index)
        if revisao.linhas:
            diario.faixa_revisao(ajustes, revisao, lambda: diario.pendencias(
                self, indices=revisao.linhas, pai=janela)).pack(fill="x", padx=10, pady=6)
            ui.texto(ajustes, "Avisos da tabela antes de aplicar o filtro abaixo.", 12, ui.SUAVE).pack(
                anchor="w", padx=10, pady=(0, 6))
        quadro_ordem = ui.painel(ajustes)
        quadro_ordem.pack(fill="x", padx=6, pady=5)
        ctk.CTkLabel(quadro_ordem, text="Ordenação", font=ui.fonte(14, True), text_color=ui.CIANO).grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 4)
        )
        coluna_ordenar = tk.StringVar(value=sem_ordenacao)
        menu_ordenar = ui.menu(
            quadro_ordem,
            variable=coluna_ordenar,
            values=[sem_ordenacao, *opcoes_coluna],
            width=230,
        )
        menu_ordenar.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        menu_ordenar.nome_acessivel = "Ordenar pela coluna"
        sentido = tk.StringVar(value="Crescente")
        menu_sentido = ui.menu(
            quadro_ordem,
            variable=sentido,
            values=["Crescente", "Decrescente"],
            width=150,
        )
        menu_sentido.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))
        menu_sentido.nome_acessivel = "Ordem"

        quadro_filtro = ui.painel(ajustes)
        quadro_filtro.pack(fill="x", padx=6, pady=5)
        ctk.CTkLabel(quadro_filtro, text="Filtro", font=ui.fonte(14, True), text_color=ui.CIANO).grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 4)
        )
        coluna_filtrar = tk.StringVar(value=sem_coluna)
        menu_filtro = ui.menu(
            quadro_filtro,
            variable=coluna_filtrar,
            values=[sem_coluna, *opcoes_coluna],
            width=210,
        )
        menu_filtro.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        menu_filtro.nome_acessivel = "Filtrar pela coluna"
        operador_filtro = tk.StringVar(value="Contém")
        menu_filtrar = ui.menu(
            quadro_filtro,
            variable=operador_filtro,
            values=["Contém", "Igual a"],
            width=130,
        )
        menu_filtrar.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))
        menu_filtrar.nome_acessivel = "Condição do filtro"
        texto_filtro = ui.entrada(quadro_filtro, placeholder_text="Texto para procurar", width=230)
        texto_filtro.grid(row=1, column=2, sticky="ew", padx=10, pady=(0, 10))
        quadro_filtro.grid_columnconfigure(2, weight=1)

        quadro_colunas = ui.painel(ajustes)
        quadro_colunas.pack(fill="x", padx=6, pady=5)
        ctk.CTkLabel(
            quadro_colunas, text="Renomear e reordenar colunas", font=ui.fonte(14, True), text_color=ui.CIANO
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4), columnspan=3)
        coluna_editar = tk.StringVar(value=opcoes_coluna[0])
        menu_editar = ui.menu(
            quadro_colunas,
            variable=coluna_editar,
            values=opcoes_coluna,
            width=210,
        )
        menu_editar.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))
        menu_editar.nome_acessivel = "Coluna para renomear ou mover"
        nome_novo = ui.entrada(quadro_colunas, placeholder_text="Novo nome da coluna", width=230)
        nome_novo.grid(row=1, column=1, sticky="ew", padx=10, pady=(0, 8))
        posicao = ui.entrada(quadro_colunas, placeholder_text="Posição (1, 2, 3...)", width=170)
        posicao.grid(row=2, column=1, sticky="ew", padx=10, pady=(0, 10))
        quadro_colunas.grid_columnconfigure(1, weight=1)

        def atualizar_menus(nome_atual: str | None = None) -> None:
            """Atualiza as listas depois que uma coluna muda de nome."""
            nomes = list(copia.columns)
            menu_ordenar.configure(values=[sem_ordenacao, *(nomes or [sem_coluna])])
            menu_filtro.configure(values=[sem_coluna, *(nomes or [])])
            menu_editar.configure(values=nomes or [sem_coluna])
            if nome_atual:
                coluna_editar.set(nome_atual)
                if coluna_ordenar.get() != sem_ordenacao and coluna_ordenar.get() not in nomes:
                    coluna_ordenar.set(nome_atual)
                if coluna_filtrar.get() != sem_coluna and coluna_filtrar.get() not in nomes:
                    coluna_filtrar.set(nome_atual)

        def renomear_coluna() -> None:
            """Aplica um nome novo, desde que não esteja vazio ou repetido."""
            atual = coluna_editar.get()
            novo = nome_novo.get().strip()
            if atual not in copia.columns:
                return
            if not novo:
                messagebox.showwarning("Nome vazio", "Digite um nome para a coluna.", parent=janela)
                return
            if novo != atual and novo in copia.columns:
                messagebox.showwarning(
                    "Nome já existe", "Escolha um nome diferente das outras colunas.", parent=janela
                )
                return
            # Mantenha a unidade e a validação ligadas ao campo renomeado.
            alteracoes = {atual: novo}
            for final in ("_moeda", "_valida", "_valido", "_repetido"):
                if atual + final in copia.columns:
                    if novo != atual and novo + final in copia.columns:
                        messagebox.showwarning("Nome já existe", "Uma coluna de apoio já usa esse nome.", parent=janela)
                        return
                    alteracoes[atual + final] = novo + final
            copia.rename(columns=alteracoes, inplace=True)
            for origem, destino in alteracoes.items():
                if origem in nomes_originais:
                    nomes_originais[destino] = nomes_originais.pop(origem)
                if origem in tipos:
                    tipos[destino] = tipos.pop(origem)
            atualizar_menus(novo)
            nome_novo.delete(0, "end")

        def mover_coluna() -> None:
            """Move a coluna selecionada para a posição numérica informada."""
            nonlocal copia
            atual = coluna_editar.get()
            try:
                destino = int(posicao.get()) - 1
            except ValueError:
                messagebox.showwarning(
                    "Posição inválida", "Digite a posição como um número inteiro.", parent=janela
                )
                return
            nomes = list(copia.columns)
            if atual not in nomes or not 0 <= destino < len(nomes):
                messagebox.showwarning(
                    "Posição inválida",
                    f"A posição precisa estar entre 1 e {len(nomes)}.",
                    parent=janela,
                )
                return
            nomes.remove(atual)
            nomes.insert(destino, atual)
            copia = copia.loc[:, nomes]
            atualizar_menus(atual)
            posicao.delete(0, "end")

        ui.botao(
            quadro_colunas, text="Renomear", command=renomear_coluna, width=120
        ).grid(row=1, column=2, sticky="w", padx=10, pady=(0, 8))
        ui.botao(
            quadro_colunas, text="Mover para posição", command=mover_coluna, width=150
        ).grid(row=2, column=2, sticky="w", padx=10, pady=(0, 10))

        def salvar_arquivo() -> None:
            """Filtra, ordena e grava os dados, resumo e problemas em novo Excel."""
            dados_finais = copia.copy(deep=True)
            coluna_filtro = coluna_filtrar.get()
            termo = texto_filtro.get().strip()
            if coluna_filtro != sem_coluna and termo:
                texto_coluna = dados_finais[coluna_filtro].astype("string").fillna("").str.casefold()
                if operador_filtro.get() == "Contém":
                    mascara = texto_coluna.str.contains(termo.casefold(), regex=False)
                elif tipos.get(coluna_filtro) in {"Valor", "Número"} and converter_valor(termo) is not None:
                    mascara = dados_finais[coluna_filtro].map(converter_valor).eq(converter_valor(termo))
                else:
                    mascara = texto_coluna.eq(termo.casefold())
                dados_finais = dados_finais.loc[mascara].copy()

            coluna_sort = coluna_ordenar.get()
            if coluna_sort in dados_finais.columns:
                chave = dados_finais[coluna_sort]
                tipo = tipos.get(coluna_sort, "Texto")
                if tipo in motor.TIPOS_DATA:
                    chave = converter_datas(chave)
                elif tipo in {"Valor", "Número"}:
                    chave = pd.to_numeric(chave.map(converter_valor), errors="coerce")
                coluna_auxiliar = "__ordem_temporaria__"
                while coluna_auxiliar in dados_finais.columns:
                    coluna_auxiliar += "_"
                dados_finais[coluna_auxiliar] = chave
                dados_finais = dados_finais.sort_values(
                    coluna_auxiliar,
                    ascending=sentido.get() == "Crescente",
                    na_position="last",
                ).drop(columns=coluna_auxiliar)

            revisao_final = qualidade.avaliar(self.motivos, dados_finais.index)
            aviso_final = (revisao_final.titulo + ". " + revisao_final.resumo if revisao_final.linhas
                           else "O programa vai reabrir a cópia e conferir os valores gravados.")
            # Respeita a escolha manual feita no menu antes da exportação.
            tipo = self.rotulo_tipo_relatorio.get()
            nome_base = BASES_RELATORIO[tipo]
            caminho_saida = filedialog.asksaveasfilename(
                parent=janela,
                title=f"Salvar planilha limpa — {tipo}",
                **versao.pasta_inicial(PASTA_SAIDA),
                initialfile=nome_base,
                defaultextension=".xlsx",
                filetypes=[("Pasta de trabalho do Excel", "*.xlsx")],
            )
            if not caminho_saida:
                return

            destino = Path(caminho_saida).resolve()
            aviso = verificar_destino(destino, tipo, self.arquivos)
            # O histórico conserva apenas nomes, sem guardar os caminhos das fontes.
            if self.historico.reaberto and destino.exists() and destino.name.casefold() in {
                    Path(nome).name.casefold() for nome in self.arquivos_ativos}:
                aviso = "Esse nome coincide com uma origem salva. Escolha outro nome para a cópia."
            if aviso:
                messagebox.showerror("Destino não permitido", aviso, parent=janela)
                return

            ordenacao = coluna_sort if coluna_sort in dados_finais else "sem ordenação"
            filtro = (f"{coluna_filtro}: {operador_filtro.get()} {termo}"
                      if coluna_filtro != sem_coluna and termo else "sem filtro")
            try:
                # O diálogo de gravação individual já confirma a substituição de uma cópia.
                if usar_recorte:
                    filtro = "Recorte do histórico · " + filtro
                avisos_excel = [p for p in self.linhas_problema if not inclusao.identificar(p["coluna"])]
                resumo, fontes = self.resumo_limpeza, list(self.arquivos_ativos)
                ui.processar(self, "Salvando e conferindo o Excel",
                    lambda etapa: motor.salvar_excel(destino, dados_finais, resumo, avisos_excel, tipos, fontes,
                                               ordenacao, filtro, substituir=True, etapa=etapa), com_progresso=True,
                    detalhe=f"Preparando {qualidade.numero(len(dados_finais))} linhas. " + aviso_final)
            except Exception as erro:
                self._mostrar_erro("Não consegui salvar o arquivo novo", erro)
                return

            self.dados_exportar = dados_finais
            self.nomes_originais = nomes_originais
            self.caminho_exportado = destino
            self.botao_relatorio.configure(state="normal")
            self._mostrar_previa(list(dados_finais.columns))
            self.mensagem.set(
                f"{len(dados_finais)} linhas exportadas e conferidas no Excel. As ocorrências são anteriores ao filtro. "
                "Abra Relatório para conferir os indicadores das linhas exportadas."
            )
            janela.destroy()
            self.historico.automatico("exportacao")
            orientacao = f"Clique em Relatório para gerar o painel de {tipo} com este arquivo."
            messagebox.showinfo(
                "Exportação concluída",
                f"Arquivo criado:\n{destino}\n\n"
                f"{len(dados_finais)} linhas exportadas e "
                f"{len(avisos_excel)} avisos registrados antes dos filtros.\n\n"
                + (revisao_final.explicar(self.origens_linha) + "\n\n" if revisao_final.linhas else "")
                + orientacao,
            )

    def _aplicar_estilo_excel(self, caminho: Path) -> None:
        motor.aplicar_estilo_excel(caminho, self.tipos_colunas, self.arquivos_ativos)

    @staticmethod
    def _sugerir_tipo_relatorio(colunas: list[str]) -> str:
        """Sugere um modelo a partir dos cabeçalhos, com opção de correção manual."""
        return detectar(colunas)

    def selecionar_arquivos(self) -> None:
        """Abre o seletor do Windows e aceita vários arquivos de uma vez."""
        if self.ocupado:
            return
        caminhos = filedialog.askopenfilenames(
            title="Selecione um ou mais arquivos de dados",
            filetypes=FILTROS,
        )
        self._receber_arquivos(caminhos)

    def _receber_arquivos(self, caminhos) -> None:
        """O botão, o exemplo e o gesto de soltar arquivos usam a mesma validação."""
        if self.ocupado or not caminhos:
            return
        caminhos = list(dict.fromkeys(str(caminho) for caminho in caminhos))
        if any(Path(c).absolute() == self.historico.banco.caminho.absolute() for c in caminhos):
            messagebox.showinfo("Histórico local", "Use F8 para reabrir os trabalhos do próprio programa.", parent=self)
            return
        invalidos = [
            caminho
            for caminho in caminhos
            if Path(caminho).suffix.lower() not in EXTENSOES or not Path(caminho).is_file()
        ]
        if invalidos:
            messagebox.showerror("Não consegui abrir a seleção",
                                 "Use arquivos locais .xlsx, .csv, .tsv, .txt, .json, .sqlite, .sqlite3 ou .db. "
                                 "Para SQL, selecione um banco SQLite. Scripts .sql não são executados.", parent=self)
            return

        self.tabelas_escolhidas.clear()
        self.separadores.clear()
        self.intervalos.clear()
        self.arquivos = list(caminhos)
        opcoes = [
            f"{indice + 1}. {Path(caminho).name}"
            for indice, caminho in enumerate(self.arquivos)
        ]
        # Para CSVs do SGS a opção inicial reúne todos os códigos selecionados.
        # Ainda é possível escolher um único arquivo no mesmo menu.
        if len(caminhos) > 1 and all(sgs.codigo_sgs(p) for p in caminhos):
            opcoes.insert(0, sgs.TODAS)
        self.menu_arquivos.configure(values=opcoes, state="normal")
        self.rotulo_arquivo.set(opcoes[0])
        self._carregar_arquivo_atual()

    def _caminho_atual(self) -> str | None:
        """Converte o texto do menu no caminho completo do arquivo ativo."""
        if not self.arquivos:
            return None
        try:
            indice = int(self.rotulo_arquivo.get().split(".", maxsplit=1)[0]) - 1
            return self.arquivos[indice]
        except (ValueError, IndexError):
            return self.arquivos[0]

    def _ao_mudar_arquivo(self, _rotulo: str) -> None:
        self._carregar_arquivo_atual()

    def _carregar_arquivo_atual(self) -> None:
        """O seletor só abre os dados da aba ou tabela escolhida."""
        caminho = self._caminho_atual()
        if caminho is None:
            return
        self._mostrar_intervalo()
        # Um texto tem uma única tabela. Use o mesmo espaço para mostrar o separador.
        self.escolhendo_separador = (Path(caminho).suffix.lower() in TEXTOS and
                                     not all(sgs.codigo_sgs(p) for p in self.arquivos))
        self.legenda_abas.configure(text="Separador" if self.escolhendo_separador else "Aba ou tabela")
        self.menu_abas.configure(values=[""], state="disabled")
        self.rotulo_aba.set("Nenhuma seleção")
        try:
            abas = [] if Path(caminho).suffix.lower() in TEXTOS else ui.processar(
                self, "Procurando tabelas", lambda: listar_tabelas(caminho))
            if abas:
                previa = self.tabelas_escolhidas.get(caminho)
                self.menu_abas.configure(values=abas, state="normal")
                self.rotulo_aba.set(previa if previa in abas else abas[0])
            elif self.escolhendo_separador:
                self.menu_abas.configure(values=list(SEPARADORES), state="normal")
                anterior = self.separadores.get(caminho)
                self.rotulo_aba.set(next(k for k, v in SEPARADORES.items() if v == anterior))
            else:
                self.rotulo_aba.set("CSV · tabela única")
            self._ler_planilha_atual()
        except Exception as erro:
            self._falha_de_leitura("Não consegui abrir esse arquivo", erro)

    def _ao_mudar_aba(self, _aba: str) -> None:
        self._ler_planilha_atual()

    @staticmethod
    def _detectar_csv(caminho: str) -> tuple[str, str]:
        from scripts.leitura import detectar_csv
        return detectar_csv(caminho)

    def _ler_planilha_atual(self) -> None:
        """Lê o arquivo mantendo os valores em texto para preservar CPFs e códigos."""
        caminho = self._caminho_atual()
        if caminho is None:
            return
        try:
            conjunto = self.rotulo_arquivo.get() == sgs.TODAS
            fontes = self.arquivos if conjunto else [caminho]
            origem_sgs = sgs.codigo_sgs(caminho) and all(sgs.codigo_sgs(p) for p in self.arquivos)
            aba = self.rotulo_aba.get()
            sep = SEPARADORES.get(aba) if self.escolhendo_separador else None
            area = self.intervalos.get((caminho, aba))
            detectar_separador = self._detectar_csv
            def ler():
                if origem_sgs:
                    tabela, origens = sgs.ler_series(fontes, detectar_separador)
                    return tabela, origens, f"Banco Central | {len(fontes)} arquivo(s) | {len(tabela)} observações"
                tabela, descricao = ler_arquivo(caminho, aba, separador=sep, intervalo=area, conferir_areas=True)
                fisicas = tabela.attrs.get("linhas_fisicas", ())
                nome = tabela.attrs.get("tabela", "")
                if len(fisicas) == len(tabela):
                    arquivo = Path(caminho).name
                    linhas = {i: {"arquivo": arquivo, "linha": n} for i,n in zip(tabela.index, fisicas)}
                else:
                    linhas = {i: origem_registro(caminho, nome, int(i), fisicas) for i in tabela.index}
                return tabela, linhas, descricao
            dados, origens, detalhe = ui.processar(self, "Lendo os arquivos" if conjunto else "Lendo a tabela",
                ler, detalhe="Preparando a prévia e identificando as colunas.")
            if not origem_sgs:
                if area is not None:
                    dados.attrs["areas_usadas"] = f"{Path(caminho).name} · {detalhe}"
                if self.escolhendo_separador:
                    if sep is None:
                        self.separadores.pop(caminho, None)
                    else:
                        self.separadores[caminho] = sep
                self.tabelas_escolhidas[caminho] = dados.attrs["tabela"]

            self._assumir_tabela(dados, fontes, origens, detalhe, conjunto)
        except EscolherArea as erro:
            self._limpar_previa()
            self.mensagem.set("Confira onde a tabela começa e termina. Use Área ou F7 para escolher.")
            self.escolher_intervalo(erro.sugestoes)
        except delimitados.Ambiguo as erro:
            # Mostre os cabeçalhos possíveis e aguarde a escolha. Nada é limpo aqui.
            opcoes = []
            for nome, sep in SEPARADORES.items():
                if sep not in erro.opcoes:
                    continue
                try:
                    amostra, _, _ = delimitados.ler(caminho, limite=1, separador=sep)
                    colunas = "  ·  ".join(str(c) for c in amostra.iloc[0])[:100]
                    opcoes.append(f"{nome} → {colunas}")
                except (IndexError, ValueError):
                    continue
            aviso = "Mais de uma divisão é possível. Escolha no menu Separador e confira a prévia."
            self._falha_de_leitura("Escolha o separador", ValueError(aviso + "\n\n" + "\n".join(opcoes)))
            self.mensagem.set(aviso)
        except Exception as erro:
            self._falha_de_leitura("Não consegui ler os dados", erro)

    def _assumir_tabela(self, dados, fontes, origens, detalhe, conjunto=False):
        """Leituras por arquivo ou conexão seguem os mesmos passos de conferência."""
        self.dados = dados
        self.omitir_colunas = {}
        self.opcoes_limpeza["revisar_rh"].set(False)
        self._mostrar_rh()
        self.dados_limpos = None
        self.dados_exportar = None
        self.caminho_exportado = None
        self.arquivos_ativos = [Path(p).name for p in fontes]
        self.origens_linha = origens
        self.motivos = {}
        self.excluidas = {}
        self.linhas_problema = []
        self.resumo_limpeza = {}
        self.botao_exportar.configure(state="disabled")
        self.botao_relatorio.configure(state="disabled")
        if len(self.arquivos) > 1 and not conjunto:
            self.botao_juntar.grid()
        else:
            self.botao_juntar.grid_remove()
        self.tipos_colunas = {coluna: sugerir_tipo(str(coluna)) for coluna in dados.columns}
        nomes_colunas = list(dados.columns)
        self.rotulo_tipo_relatorio.set(self._sugerir_tipo_relatorio(nomes_colunas))
        self.menu_tipo_relatorio.configure(
            state="normal" if nomes_colunas else "disabled"
        )
        self._mostrar_selecao_de_colunas(nomes_colunas)
        self.botao_conferir.configure(state="normal")
        self.botao_limpar.configure(state="normal" if nomes_colunas else "disabled")
        sugestao = ("Na aba Limpeza, veja a opção Revisão de RH por matrícula."
                    if motor.rh.aplicavel(nomes_colunas) else "Use Analisar colunas · IA para revisar formatos e colunas sem uso.")
        self._mostrar_rh()
        if self.rotulo_tipo_relatorio.get() in inclusao.MODELOS:
            sugestao = "Deseja incluir nome social, pronomes ou cor ou raça? Veja Limpeza ou F11."
        self.mensagem.set(f"{detalhe}. {sugestao}")
        self._mostrar_previa(list(dados.columns))
        self.historico.automatico("importacao")

    def _limpar_previa(self):
        """Impede o uso de dados do arquivo anterior se a nova leitura falhar."""
        self._invalidar_limpeza()
        self.dados = None
        self._mostrar_rh()
        self.arquivos_ativos = []
        self._mostrar_selecao_de_colunas([])
        self._mostrar_previa([])
        self.botao_juntar.grid_remove()
        for botao in (self.botao_conferir, self.botao_limpar, self.menu_tipo_relatorio):
            botao.configure(state="disabled")

    def _falha_de_leitura(self, titulo, erro):
        self._limpar_previa()
        self.mensagem.set("Falha de leitura. Escolha outra aba, tabela ou arquivo.")
        self._mostrar_erro(titulo, erro)

    def _mostrar_selecao_de_colunas(self, colunas: list[str]) -> None:
        """A caixa inclui o campo na prévia e na limpeza. O menu corrige o tipo."""
        for item in self.lista_colunas.winfo_children():
            item.destroy()
        self.colunas_escolhidas.clear()
        self._trocar_aba("Colunas")
        self.lista_colunas._parent_canvas.yview_moveto(0)
        if not colunas:
            ui.texto(self.lista_colunas, "O arquivo não tem cabeçalhos de coluna.",
                     cor=ui.SUAVE, wraplength=220).grid(pady=10)
            return

        ui.botao(self.lista_colunas,text="Analisar colunas · IA", command=self.analisar_colunas,
                 height=32).grid(row=0,column=0,columnspan=2,sticky="ew",padx=4,pady=5)
        for i, coluna in enumerate(colunas, 1):
            marcada = tk.BooleanVar(value=True)
            self.colunas_escolhidas[coluna] = marcada
            caixa = ui.caixa(self.lista_colunas, text=str(coluna), variable=marcada,
                             command=self._alternar_coluna)
            caixa.grid(row=i, column=0, sticky="ew", padx=(4, 6), pady=4)
            # Dê mais espaço ao nome da coluna quando o mouse estiver sobre ele.
            caixa.bind("<Enter>", lambda e, nome=coluna: self.legenda.configure(
                text=str(nome)[:34]))
            caixa.bind("<Leave>", lambda e: self.legenda.configure(text=self.texto_previa))
            seletor = ui.menu(
                self.lista_colunas, values=TIPOS_DE_COLUNA, width=ui.tamanho_px(105), height=27,
                command=lambda tipo, nome=coluna: self._ao_mudar_tipo(nome, tipo),
            )
            seletor.set(self.tipos_colunas[coluna])
            seletor.nome_acessivel = f"Tipo da coluna {coluna}"
            seletor.grid(row=i, column=1, sticky="e", padx=(0, 3), pady=4)
            if coluna == sgs.COLUNA and all(sgs.codigo_sgs(p) for p in self.arquivos):
                # A série é a chave para evitar que valores diferentes sejam somados.
                caixa.configure(state="disabled")
                seletor.configure(state="disabled")

    def _alternar_coluna(self) -> None:
        for c in list(self.omitir_colunas):
            if not self.colunas_escolhidas[c].get():
                del self.omitir_colunas[c]
        self._invalidar_limpeza()
        self.conferir()

    def conferir(self) -> None:
        """Confere a seleção sem apagar os resultados de uma limpeza já feita."""
        if self.dados is None:
            messagebox.showinfo("Selecione um arquivo", "Clique em Selecionar para abrir a planilha.")
            return
        colunas = [nome for nome, marcada in self.colunas_escolhidas.items() if marcada.get()]
        self.botao_limpar.configure(state="normal" if colunas else "disabled")
        if self.dados_exportar is not None:
            self._mostrar_previa(list(self.dados_exportar.columns))
            self.mensagem.set("A prévia mostra a cópia que você exportou.")
            return
        self._mostrar_previa(colunas)
        if not colunas:
            self.mensagem.set("Marque pelo menos uma coluna para exibir a prévia.")
            return
        if self.dados_limpos is None:
            self._destacar_passo(3)
            self.mensagem.set("Confira os tipos na aba Colunas e escolha as regras na aba Limpeza.")
        else:
            self.mensagem.set("Você está vendo os dados limpos. Clique em Exportar para salvar a cópia.")

    def _limpar_tabela(self) -> None:
        for item in self.tabela.get_children():
            self.tabela.delete(item)
        self.tabela.configure(columns=())

    def _mostrar_previa(self, colunas: list[str], *, revisao=None) -> None:
        """Mostra no máximo 100 linhas e usa o total real nos indicadores."""
        self._limpar_tabela()
        if self.dados_exportar is not None:
            dados = self.dados_exportar
            situacao, passo = "Exportado", 5
        elif self.dados_limpos is not None:
            dados = self.dados_limpos
            situacao, passo = "Dados limpos", 4
        else:
            dados = self.dados
            situacao, passo = "Original", 2
        colunas = list(dict.fromkeys(c for c in colunas if dados is not None and c in dados.columns))
        self.colunas_visiveis = colunas
        if self.faixa_aviso is not None:
            self.faixa_aviso.destroy()
            self.faixa_aviso = None
        self.revisao_atual = revisao or qualidade.avaliar(self.motivos, dados.index if passo >= 4 else ())
        if self.revisao_atual.linhas:
            self.faixa_aviso = diario.faixa_revisao(self.area_aviso, self.revisao_atual,
                lambda: diario.pendencias(self, indices=self.revisao_atual.linhas if self.dados_exportar is not None else None))
            self.faixa_aviso.pack(fill="x")
        self.area_aviso.configure(height=1)
        valores = (
            len(self.arquivos_ativos), len(dados) if dados is not None else None, len(colunas),
            sum(self.revisao_atual.contagem.values()) if self.dados_limpos is not None else None,
        )
        for contador, valor in zip(self.contadores, valores):
            numero = "—" if valor is None else f"{valor:,}".replace(",", ".")
            contador.configure(text=numero, font=ui.fonte(23 if len(numero) <= 6 else 16, True))
        self._destacar_passo(passo if colunas or self.colunas_escolhidas else 1)
        if not colunas:
            self.quadro_tabela.grid_remove()
            self.inicio.grid()
            self.chamada.configure(text="Escolha as colunas" if self.colunas_escolhidas else "Selecione uma planilha")
            self.dica.configure(text="Marque as colunas na lista à esquerda." if self.colunas_escolhidas
                                else "Clique aqui para abrir um arquivo de dados.")
            self.situacao.configure(text="   Sem dados   ", text_color=ui.LILAS, fg_color=ui.NOTA)
            self.texto_previa = "Até 100 linhas"
            self.legenda.configure(text=self.texto_previa)
            return

        self.inicio.grid_remove()
        self.quadro_tabela.grid(row=2, column=0, sticky="nsew", padx=9, pady=(7, 10))
        self.situacao.configure(text=f"   {situacao}   ", text_color=ui.VERDE if passo >= 4 else ui.CIANO,
                                 fg_color=ui.SUCESSO if passo >= 4 else ui.ATIVO)
        self.texto_previa = f"{min(len(dados), 100)} de {len(dados)} linhas"
        self.legenda.configure(text=self.texto_previa)
        previa = dados.head(100).loc[:, colunas]
        # Identificadores internos evitam conflitos com cabeçalhos como '#1' ou '0'.
        ids = [f"c{i}" for i in range(len(colunas))]
        self.tabela.configure(columns=ids)
        escala = self._get_window_scaling()
        for codigo, nome in zip(ids, colunas):
            tamanho = max(len(str(nome)) + 2, max((len(str(v)) for v in previa[nome]), default=0))
            largura = max(94, min(265, tamanho * 8 + 24))
            self.tabela.heading(codigo, text=str(nome), anchor="w")
            self.tabela.column(codigo, width=int(ui.tamanho_px(largura) * escala), minwidth=int(ui.tamanho_px(min(largura, 180)) * escala), stretch=True)
        for i, linha in enumerate(previa.itertuples(index=False, name=None)):
            textos = ["(vazio)" if self._valor_vazio(valor) else str(valor) for valor in linha]
            # O texto do aviso comunica o problema mesmo sem perceber a cor.
            for j, nome in enumerate(colunas):
                if str(nome).endswith(("_valido", "_valida", "_repetido")):
                    textos[j] = {"True": "Sim", "False": "Não"}.get(textos[j], textos[j])
            tags = ["par" if i % 2 else "impar"]
            if previa.index[i] in self.revisao_atual.linhas or any((str(nome).endswith(("_valida", "_valido")) and str(v) == "False")
                   for nome, v in zip(colunas, linha)):
                tags.append("pendencia")
            self.tabela.insert("", "end", values=textos, tags=tags)

    @staticmethod
    def _mostrar_erro(titulo: str, erro: Exception) -> None:
        """Exibe uma explicação curta e preserva o detalhe técnico para diagnóstico."""
        if isinstance(erro, ValueError) and not isinstance(erro, (UnicodeError, pd.errors.ParserError)):
            messagebox.showerror(titulo, str(erro))
            return
        if isinstance(erro, (pd.errors.ParserError, UnicodeError, pd.errors.EmptyDataError)):
            messagebox.showerror(titulo, "Confira o arquivo de texto. Use cabeçalhos, o mesmo separador em todas as linhas e UTF-8 ou Latin-1.")
            return
        mensagem = f"{type(erro).__name__}: {erro}"
        messagebox.showerror(
            titulo,
            f"Confira se o arquivo não está aberto em outro programa.\n\nDetalhe: {mensagem}",
        )


if __name__ == "__main__":
    janela = AplicativoPlanilhas()
    janela.mainloop()
