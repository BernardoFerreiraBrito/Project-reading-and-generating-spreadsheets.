"""Janela local para selecionar, limpar, organizar e exportar planilhas."""

from __future__ import annotations

import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
import pandas as pd

from scripts import visual as ui
from scripts.montar_paineis import gerar_relatorio


TIPOS_DE_COLUNA = [
    "Texto",
    "Nome",
    "CPF",
    "Data",
    "Valor",
    "Produto",
    "Vendedor",
    "Cidade",
    "Estado",
    "Número",
]

# Cada painel lê uma planilha própria. Exportar pessoas preserva a base de vendas.
PASTA_SAIDA = Path(__file__).resolve().parent / "dados" / "saida"
BASES_RELATORIO = {
    "Vendas": "dados_limpos.xlsx",
    "Pessoas": "pessoas_limpos.xlsx",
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
                f"Para {tipo}, salve em dados/saida/{BASES_RELATORIO[tipo]} "
                "ou escolha outro arquivo."
            )
    return None


def sugerir_tipo(nome_coluna: str) -> str:
    """Sugere um tipo com base em palavras comuns no cabeçalho."""
    nome = nome_coluna.casefold().replace("_", " ")
    if "cpf" in nome or "documento" in nome:
        return "CPF"
    if any(palavra in nome for palavra in ("data", "date", "nascimento")):
        return "Data"
    if any(palavra in nome for palavra in ("valor", "total", "preço", "preco", "faturamento", "receita")):
        return "Valor"
    if "produto" in nome or "item" in nome:
        return "Produto"
    if "vendedor" in nome or "seller" in nome:
        return "Vendedor"
    if "cidade" in nome or "município" in nome or "municipio" in nome:
        return "Cidade"
    if "estado" in nome or nome.strip() in {"uf", "sigla uf"}:
        return "Estado"
    if "nome" in nome or "name" in nome:
        return "Nome"
    if "quantidade" in nome or nome.strip() in {"qtd", "quant"}:
        return "Número"
    return "Texto"


def validar_cpf(valor: object) -> bool:
    """Confere os dígitos verificadores sem transformar CPF em número."""
    digitos = "".join(caractere for caractere in str(valor) if caractere.isdigit())
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False

    def calcular(base: str, pesos: range) -> str:
        soma = sum(int(digito) * peso for digito, peso in zip(base, pesos))
        resto = soma % 11
        return str(0 if resto < 2 else 11 - resto)

    primeiro = calcular(digitos[:9], range(10, 1, -1))
    segundo = calcular(digitos[:9] + primeiro, range(11, 1, -1))
    return digitos[-2:] == primeiro + segundo


def formatar_cpf(valor: object) -> str:
    """Mantém o CPF como texto e aplica a pontuação quando há 11 dígitos."""
    digitos = "".join(caractere for caractere in str(valor) if caractere.isdigit())
    if len(digitos) == 11:
        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"
    return digitos


def converter_datas(coluna: pd.Series) -> pd.Series:
    """Lê datas brasileiras e datas ISO sem trocar o dia pelo mês."""
    texto = coluna.astype("string").str.strip()
    # Exemplo: em 2025-01-12 o mês é janeiro, mesmo no Windows em português.
    iso = texto.str.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", na=False)
    locais = pd.to_datetime(
        texto.mask(iso | texto.eq("")), errors="coerce", dayfirst=True, format="mixed"
    )
    if iso.any():
        locais.loc[iso] = pd.to_datetime(texto.loc[iso], errors="coerce", format="ISO8601")
    return locais


def converter_valor(valor: object) -> float | None:
    """Converte valores brasileiros como 'R$ 1.234,56' em número decimal."""
    texto = str(valor).strip().replace("R$", "").replace(" ", "")
    if not texto:
        return None
    negativo_parenteses = texto.startswith("(") and texto.endswith(")")
    texto = texto.strip("()")
    # Se houver vírgula, ela representa os centavos no formato brasileiro.
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        numero = float(texto)
    except ValueError:
        return None
    return -numero if negativo_parenteses else numero


class AplicativoPlanilhas(ctk.CTk):
    """Interface inicial para escolher arquivos, abas e colunas."""

    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title(ui.NOME)
        escala = self._get_window_scaling()
        largura = min(1320, int((self.winfo_screenwidth() - 36) / escala))
        altura = min(835, int((self.winfo_screenheight() - 100) / escala))
        self.geometry(f"{largura}x{altura}")
        self.minsize(min(960, largura), min(570, altura))

        self.arquivos: list[str] = []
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
        self._montar_interface()

    def _montar_interface(self) -> None:
        """Os cinco passos permanecem na mesma ordem em qualquer tamanho de janela."""
        self.configure(fg_color=ui.FUNDO)
        self.after(300, lambda: self.iconbitmap(str(ui.RECURSOS / "aplicativo.ico")))
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=24, pady=(17, 16))
        ui.icone(topo, "marca", ui.FUNDO).pack(side="left")
        ui.texto(topo, ui.NOME, 23, negrito=True).pack(side="left", padx=12)
        ui.texto(topo, "   ●   Modo local   ", 12, ui.VERDE, True,
                 fg_color="#103332", corner_radius=14).pack(side="right", ipady=5)
        ui.texto(topo, "Excel   /   CSV   /   Power BI", 13, ui.SUAVE).pack(side="right", padx=18)

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=19, pady=(0, 17))
        acoes = [
            ("Selecionar", self.selecionar_arquivos),
            ("Conferir", self.conferir),
            ("Limpar", self.limpar_dados),
            ("Exportar", self.abrir_organizacao_exportacao),
            ("Relatório", self.abrir_relatorio),
        ]
        self.passos = []
        for i, (nome, acao) in enumerate(acoes):
            barra.grid_columnconfigure(i, weight=1, uniform="passos")
            botao = ctk.CTkButton(
                barra, text=f"0{i + 1}    {nome}", command=acao, height=44, width=90,
                font=ui.fonte(14, True), corner_radius=10, border_width=1,
                text_color_disabled="#99A8C5", state="disabled" if i else "normal",
            )
            botao.grid(row=0, column=i, sticky="ew", padx=5)
            self.passos.append(botao)
        (self.botao_selecionar, self.botao_conferir, self.botao_limpar,
         self.botao_exportar, self.botao_relatorio) = self.passos
        self._destacar_passo(1)

        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.pack(side="bottom", fill="x", padx=25, pady=(10, 13))
        ui.texto(rodape, "●", 13, ui.CIANO).pack(side="left", padx=(0, 8))
        aviso = ui.texto(rodape, cor=ui.SUAVE, textvariable=self.mensagem,
                         anchor="w", justify="left", wraplength=850)
        aviso.pack(side="left", fill="x", expand=True)
        rodape.bind("<Configure>", lambda e: aviso.configure(
            wraplength=max(400, int(e.width / self._get_window_scaling()) - 35)))

        area = ctk.CTkFrame(self, fg_color="transparent")
        area.pack(fill="both", expand=True, padx=24)
        area.grid_columnconfigure(1, weight=1)
        area.grid_rowconfigure(0, weight=1)
        esquerda = ctk.CTkFrame(area, width=322, height=1, fg_color="transparent")
        esquerda.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        esquerda.grid_propagate(False)
        esquerda.grid_columnconfigure(0, weight=1)
        esquerda.grid_rowconfigure(1, weight=1)
        self._montar_fonte(esquerda)
        self._montar_ajustes(esquerda)

        direita = ctk.CTkFrame(area, fg_color="transparent", width=1, height=1)
        direita.grid(row=0, column=1, sticky="nsew")
        direita.grid_propagate(False)
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(1, weight=1)
        self._montar_indicadores(direita)
        self._montar_tabela(direita)

    def _destacar_passo(self, numero: int) -> None:
        """O ciano indica a próxima ação. O texto continua visível em todos os passos."""
        for i, botao in enumerate(self.passos, start=1):
            if i == numero:
                cores = (ui.CIANO, ui.CIANO, ui.TINTA, "#66F1F2")
            elif i < numero:
                cores = ("#102637", "#22505B", ui.VERDE, "#19384B")
            else:
                cores = (ui.PAINEL, ui.BORDA, ui.TEXTO, ui.CAMPO)
            botao.configure(fg_color=cores[0], border_color=cores[1],
                            text_color=cores[2], hover_color=cores[3])

    def _montar_fonte(self, pai) -> None:
        fonte = ui.painel(pai)
        fonte.grid(row=0, column=0, sticky="ew", pady=(0, 13))
        fonte.grid_columnconfigure(0, weight=1)
        ui.texto(fonte, "Fonte de dados", 17, negrito=True).grid(
            row=0, column=0, sticky="w", padx=17, pady=(13, 9))
        self.rotulo_arquivo.set("Nenhum arquivo selecionado")
        self.rotulo_aba.set("Nenhuma aba")
        self.menu_arquivos = ui.menu(fonte, variable=self.rotulo_arquivo, state="disabled",
                                    values=[""], command=self._ao_mudar_arquivo)
        self.menu_abas = ui.menu(fonte, variable=self.rotulo_aba, state="disabled",
                                values=[""], command=self._ao_mudar_aba)
        self.menu_tipo_relatorio = ui.menu(
            fonte, variable=self.rotulo_tipo_relatorio, values=TIPOS_DE_RELATORIO,
            state="disabled", command=self._alterar_relatorio,
        )
        for i, (nome, menu) in enumerate((
            ("Arquivo", self.menu_arquivos), ("Aba", self.menu_abas),
            ("Modelo de relatório", self.menu_tipo_relatorio),
        )):
            ui.texto(fonte, nome, 12, ui.SUAVE, True).grid(
                row=2*i+1, column=0, sticky="w", padx=17, pady=(0, 4))
            menu.grid(row=2*i+2, column=0, sticky="ew", padx=16, pady=(0, 10 if i < 2 else 16))
        self.botao_juntar = ui.botao(fonte, text="Juntar arquivos compatíveis",
                                     command=self.juntar_arquivos_compativeis, height=31)
        self.botao_juntar.grid(row=7, column=0, sticky="ew", padx=16, pady=(0, 12))
        self.botao_juntar.grid_remove()

    def _montar_ajustes(self, pai) -> None:
        painel = ui.painel(pai)
        painel.grid(row=1, column=0, sticky="nsew")
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_rowconfigure(1, weight=1)
        self.abas_ajustes = ctk.CTkSegmentedButton(
            painel, values=["Colunas", "Limpeza"], command=self._trocar_aba,
            fg_color=ui.FUNDO, selected_color="#463872", selected_hover_color="#55448C",
            unselected_color=ui.FUNDO, unselected_hover_color=ui.CAMPO, text_color=ui.TEXTO,
            font=ui.fonte(13, True), height=37, corner_radius=10, dynamic_resizing=False,
        )
        self.abas_ajustes.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 7))
        def lista():
            return ctk.CTkScrollableFrame(
                painel, fg_color=ui.PAINEL, width=100, height=20, corner_radius=0,
                scrollbar_button_color="#344566", scrollbar_button_hover_color="#556582",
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
            ui.icone(bloco, imagem).grid(row=0, column=1, rowspan=2, padx=(2, 13))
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
                                 fg_color="#292446", corner_radius=8)
        self.situacao.pack(side="right", ipady=4)
        ctk.CTkFrame(painel, fg_color=ui.BORDA, height=1).grid(row=1, column=0, sticky="ew", padx=1)
        self.quadro_tabela = tk.Frame(painel, bg=ui.PAINEL)
        quadro = self.quadro_tabela
        quadro.grid_columnconfigure(0, weight=1)
        quadro.grid_rowconfigure(0, weight=1)
        ui.configurar_tabela(self)
        self.tabela = ttk.Treeview(quadro, show="headings", style="Dados.Treeview", height=1)
        self.tabela.tag_configure("par", background="#151F38")
        self.tabela.tag_configure("impar", background=ui.PAINEL)
        self.tabela.tag_configure("pendencia", foreground="#FFCD97")
        cores = dict(fg_color=ui.PAINEL, button_color="#364769", button_hover_color="#53688B")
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
        ui.icone(convite, "importar").pack()
        self.chamada = ui.texto(convite, "Comece com uma planilha", 21, negrito=True)
        self.chamada.pack(pady=(7, 6))
        self.dica = ui.texto(convite, "Clique aqui para escolher um ou mais arquivos XLSX ou CSV.",
                              14, ui.SUAVE)
        self.dica.pack()
        for item in convite.winfo_children():
            item.configure(cursor="hand2")
            item.bind("<Button-1>", lambda e: self._acao_inicial())

    def _acao_inicial(self):
        if self.dados is not None and self.colunas_escolhidas:
            self._trocar_aba("Colunas")
        else:
            self.selecionar_arquivos()

    def _montar_opcoes_limpeza(self) -> None:
        """As regras valem para as colunas marcadas na aba ao lado."""
        rotulos = {
            "remover_vazias": "Remover linhas vazias",
            "remover_duplicadas": "Remover linhas duplicadas",
            "tirar_espacos": "Remover espaços extras",
            "padronizar_nomes": "Padronizar nomes e categorias",
            "tratar_cpf": "Formatar e validar CPFs e ver repetições",
            "padronizar_datas": "Padronizar datas e marcar inválidas",
            "converter_valores": "Converter valores em números",
        }
        for chave, rotulo in rotulos.items():
            marcado = tk.BooleanVar(value=True)
            self.opcoes_limpeza[chave] = marcado
            ui.caixa(self.lista_opcoes_limpeza, text=rotulo, variable=marcado,
                     command=self._alterar_regras).pack(anchor="w", padx=4, pady=4)

    def _alterar_relatorio(self, tipo):
        # Um perfil novo exige reexportação para proteger a base dos demais painéis.
        if self.caminho_exportado is not None:
            self.caminho_exportado = None
            self.dados_exportar = None
            self.botao_relatorio.configure(state="disabled")
            self._mostrar_previa(list(self.dados_limpos.columns))
            self.mensagem.set(f"Modelo {tipo} selecionado. Exporte de novo para usar esse modelo.")

    def _alterar_regras(self):
        if self.dados_limpos is not None:
            self._invalidar_limpeza()
            self.conferir()
            self.mensagem.set("Opções alteradas. Clique em Limpar para aplicar as novas regras.")

    def _invalidar_limpeza(self):
        self.dados_limpos = self.dados_exportar = self.caminho_exportado = None
        self.linhas_problema = []
        self.resumo_limpeza = {}
        self.botao_exportar.configure(state="disabled")
        self.botao_relatorio.configure(state="disabled")

    def _ao_mudar_tipo(self, coluna: str, tipo: str) -> None:
        self.tipos_colunas[coluna] = tipo
        self._alterar_regras()

    def _registrar_problema(
        self, indice: object, coluna: str, problema: str, valor_original: object
    ) -> None:
        """Guarda o número aproximado da linha e o valor que precisa de atenção."""
        origem = self.origens_linha.get(indice, {})
        try:
            linha_padrao = int(indice) + 2
            linha_fonte = int(origem.get("linha", linha_padrao))
        except (TypeError, ValueError):
            linha_fonte = "desconhecida"
        caminho = self._caminho_atual()
        nome_arquivo = origem.get("arquivo") or (Path(caminho).name if caminho else "")
        self.linhas_problema.append(
            {
                "arquivo": nome_arquivo,
                "linha": linha_fonte,
                "coluna": coluna,
                "problema": problema,
                "valor_original": "" if pd.isna(valor_original) else str(valor_original),
            }
        )

    @staticmethod
    def _valor_vazio(valor: object) -> bool:
        """Considera em branco tanto célula vazia quanto texto só com espaços."""
        return pd.isna(valor) or not str(valor).strip()

    def limpar_dados(self) -> None:
        """Aplica somente as caixas marcadas e conserva os dados originais em memória."""
        if self.dados is None:
            messagebox.showinfo("Selecione um arquivo", "Selecione e confira uma planilha antes de limpar.")
            return

        colunas_marcadas = [
            nome for nome, marcada in self.colunas_escolhidas.items() if marcada.get()
        ]
        if not colunas_marcadas:
            messagebox.showinfo("Escolha colunas", "Marque pelo menos uma coluna antes de limpar.")
            return

        limpos = self.dados.copy(deep=True)
        # Uma nova limpeza precisa de outra exportação antes de abrir o painel.
        self.dados_exportar = None
        self.caminho_exportado = None
        self.botao_relatorio.configure(state="disabled")
        self.botao_exportar.configure(state="disabled")
        self.linhas_problema = []
        linhas_vazias_removidas = 0
        duplicadas_removidas = 0

        if self.opcoes_limpeza["tirar_espacos"].get():
            for coluna in colunas_marcadas:
                limpos[coluna] = limpos[coluna].map(
                    lambda valor: valor.strip() if isinstance(valor, str) else valor
                )

        if self.opcoes_limpeza["remover_vazias"].get():
            mascara_com_dados = limpos.apply(
                lambda linha: any(not self._valor_vazio(valor) for valor in linha), axis=1
            )
            linhas_vazias_removidas = int((~mascara_com_dados).sum())
            limpos = limpos.loc[mascara_com_dados].copy()

        if self.opcoes_limpeza["remover_duplicadas"].get():
            total_antes = len(limpos)
            limpos = limpos.drop_duplicates().copy()
            duplicadas_removidas = total_antes - len(limpos)

        tipos_para_padronizar = {"Nome", "Produto", "Vendedor", "Cidade"}
        if self.opcoes_limpeza["padronizar_nomes"].get():
            for coluna in colunas_marcadas:
                if self.tipos_colunas.get(coluna) in tipos_para_padronizar:
                    limpos[coluna] = limpos[coluna].map(
                        lambda valor: valor.strip().title() if isinstance(valor, str) else valor
                    )
                elif self.tipos_colunas.get(coluna) == "Estado":
                    limpos[coluna] = limpos[coluna].map(
                        lambda valor: valor.strip().upper() if isinstance(valor, str) else valor
                    )

        invalidos_cpf = 0
        repetidos_cpf = 0
        if self.opcoes_limpeza["tratar_cpf"].get():
            for coluna in colunas_marcadas:
                if self.tipos_colunas.get(coluna) != "CPF":
                    continue
                original = limpos[coluna].copy()
                digitos = original.map(
                    lambda valor: ""
                    if self._valor_vazio(valor)
                    else "".join(caractere for caractere in str(valor) if caractere.isdigit())
                )
                preenchidos = digitos.ne("")
                validos = digitos.map(lambda cpf: validar_cpf(cpf) if cpf else pd.NA)
                contagens = digitos[preenchidos].value_counts()
                repetidos = digitos.map(
                    lambda cpf: bool(contagens.get(cpf, 0) > 1) if cpf else pd.NA
                )
                limpos[coluna] = original.map(
                    lambda valor: pd.NA if self._valor_vazio(valor) else formatar_cpf(valor)
                )
                limpos[f"{coluna}_valido"] = validos
                limpos[f"{coluna}_repetido"] = repetidos
                invalidos = validos.eq(False).fillna(False).astype(bool)
                duplicados = repetidos.eq(True).fillna(False).astype(bool)
                for indice in limpos.index[invalidos]:
                    self._registrar_problema(
                        indice, coluna, "CPF inválido", original.loc[indice]
                    )
                for indice in limpos.index[duplicados]:
                    self._registrar_problema(
                        indice, coluna, "CPF repetido", original.loc[indice]
                    )
                invalidos_cpf += int(invalidos.sum())
                repetidos_cpf += int(duplicados.sum())

        datas_invalidas = 0
        if self.opcoes_limpeza["padronizar_datas"].get():
            for coluna in colunas_marcadas:
                if self.tipos_colunas.get(coluna) != "Data":
                    continue
                original = limpos[coluna].copy()
                texto = original.astype("string").str.strip()
                preenchidos = texto.notna() & texto.ne("")
                datas = converter_datas(texto)
                resultado = texto.astype(object)
                validas = datas.notna()
                resultado.loc[validas] = datas.loc[validas].dt.strftime("%d/%m/%Y")
                limpos[coluna] = resultado
                status_data = pd.Series(pd.NA, index=limpos.index, dtype="object")
                status_data.loc[preenchidos] = validas.loc[preenchidos]
                limpos[f"{coluna}_valida"] = status_data
                invalidas = preenchidos & ~validas
                for indice in limpos.index[invalidas]:
                    self._registrar_problema(
                        indice, coluna, "Data impossível ou não reconhecida", original.loc[indice]
                    )
                datas_invalidas += int(invalidas.sum())

        valores_invalidos = 0
        if self.opcoes_limpeza["converter_valores"].get():
            for coluna in colunas_marcadas:
                if self.tipos_colunas.get(coluna) != "Valor":
                    continue
                original = limpos[coluna].copy()
                convertidos = original.map(
                    lambda valor: None if self._valor_vazio(valor) else converter_valor(valor)
                )
                status_valor = pd.Series(pd.NA, index=limpos.index, dtype="object")
                preenchidos = original.map(lambda valor: not self._valor_vazio(valor))
                # O pandas pode converter None em NaN quando há números na coluna.
                status_valor.loc[preenchidos] = convertidos.loc[preenchidos].notna()
                limpos[coluna] = pd.to_numeric(convertidos, errors="coerce")
                limpos[f"{coluna}_valido"] = status_valor
                invalidas = preenchidos & convertidos.isna()
                for indice in limpos.index[invalidas]:
                    self._registrar_problema(
                        indice, coluna, "Valor não reconhecido", original.loc[indice]
                    )
                valores_invalidos += int(invalidas.sum())

        self.dados_limpos = limpos
        self.resumo_limpeza = {
            "linhas_vazias_removidas": linhas_vazias_removidas,
            "linhas_duplicadas_removidas": duplicadas_removidas,
            "cpfs_invalidos": invalidos_cpf,
            "cpfs_repetidos": repetidos_cpf,
            "datas_invalidas": datas_invalidas,
            "valores_invalidos": valores_invalidos,
            "problemas_registrados": len(self.linhas_problema),
        }
        colunas_previa = list(colunas_marcadas)
        for coluna in colunas_marcadas:
            for sufixo in ("_valido", "_repetido", "_valida"):
                coluna_status = f"{coluna}{sufixo}"
                if coluna_status in limpos.columns:
                    colunas_previa.append(coluna_status)
        self._mostrar_previa(colunas_previa)

        resumo = (
            f"Limpeza concluída para {', '.join(self.arquivos_ativos)}.\n\n"
            f"Linhas vazias removidas: {linhas_vazias_removidas}\n"
            f"Linhas duplicadas removidas: {duplicadas_removidas}\n"
            f"CPFs inválidos: {invalidos_cpf} | CPFs repetidos: {repetidos_cpf}\n"
            f"Datas impossíveis: {datas_invalidas} | Valores não reconhecidos: {valores_invalidos}\n"
            f"Problemas guardados para o relatório: {len(self.linhas_problema)}\n"
            "O arquivo original continua intacto."
        )
        self.mensagem.set(
            f"Limpeza concluída. {linhas_vazias_removidas} linhas vazias e "
            f"{duplicadas_removidas} duplicadas removidas. Clique em Exportar para salvar."
        )
        self.botao_exportar.configure(state="normal")
        messagebox.showinfo("Resumo da limpeza", resumo)

    def juntar_arquivos_compativeis(self) -> None:
        """Empilha arquivos que possuem os mesmos nomes de coluna na mesma ordem."""
        if self.dados is None or len(self.arquivos) < 2:
            messagebox.showinfo(
                "Selecione vários arquivos",
                "Selecione pelo menos dois arquivos antes de juntar.",
            )
            return

        colunas_esperadas = list(self.dados.columns)
        quadros: list[pd.DataFrame] = []
        origens: dict[int, dict[str, object]] = {}
        incluidos: list[str] = []
        ignorados: list[str] = []
        proximo_indice = 0

        for caminho in self.arquivos:
            try:
                if Path(caminho).suffix.lower() == ".xlsx":
                    with pd.ExcelFile(caminho, engine="openpyxl") as livro:
                        abas = livro.sheet_names
                    aba = self.rotulo_aba.get()
                    if aba not in abas:
                        aba = abas[0]
                    quadro = pd.read_excel(
                        caminho,
                        sheet_name=aba,
                        dtype=str,
                        keep_default_na=False,
                        engine="openpyxl",
                    )
                else:
                    separador, codificacao = self._detectar_csv(caminho)
                    quadro = pd.read_csv(
                        caminho,
                        sep=separador,
                        encoding=codificacao,
                        dtype=str,
                        keep_default_na=False,
                        na_filter=False,
                        engine="python",
                    )
            except Exception as erro:
                ignorados.append(f"{Path(caminho).name} (falha ao ler: {erro})")
                continue

            if list(quadro.columns) != colunas_esperadas:
                ignorados.append(f"{Path(caminho).name} (colunas diferentes)")
                continue

            nome_origem = Path(caminho).name
            quadros.append(quadro)
            incluidos.append(nome_origem)
            for linha in range(len(quadro)):
                origens[proximo_indice + linha] = {
                    "arquivo": nome_origem,
                    "linha": linha + 2,
                }
            proximo_indice += len(quadro)

        if len(quadros) < 2:
            detalhe = "\n".join(ignorados) if ignorados else "Nenhum arquivo compatível foi encontrado."
            messagebox.showinfo(
                "Não foi possível juntar",
                "Preciso de pelo menos dois arquivos com as mesmas colunas e na mesma ordem.\n\n"
                f"{detalhe}",
            )
            return

        self.dados = pd.concat(quadros, ignore_index=True)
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
        messagebox.showinfo("Arquivos juntados", mensagem)

    def abrir_organizacao_exportacao(self) -> None:
        """Abre as opções de filtro, ordenação, nomes e ordem das colunas."""
        if self.dados_limpos is None:
            messagebox.showinfo(
                "Limpe os dados primeiro",
                "Clique em Limpar antes de organizar e exportar.",
            )
            return

        copia = self.dados_limpos.copy(deep=True)
        tipos = self.tipos_colunas.copy()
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
                 "Os ajustes abaixo valem apenas para esta cópia.", 13, ui.SUAVE).pack(
            anchor="w", padx=10, pady=(0, 9))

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
        sentido = tk.StringVar(value="Crescente")
        ui.menu(
            quadro_ordem,
            variable=sentido,
            values=["Crescente", "Decrescente"],
            width=150,
        ).grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))

        quadro_filtro = ui.painel(ajustes)
        quadro_filtro.pack(fill="x", padx=6, pady=5)
        ctk.CTkLabel(quadro_filtro, text="Filtro", font=ui.fonte(14, True), text_color=ui.CIANO).grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 4)
        )
        coluna_filtrar = tk.StringVar(value=sem_coluna)
        ui.menu(
            quadro_filtro,
            variable=coluna_filtrar,
            values=[sem_coluna, *opcoes_coluna],
            width=210,
        ).grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        operador_filtro = tk.StringVar(value="Contém")
        menu_filtrar = ui.menu(
            quadro_filtro,
            variable=operador_filtro,
            values=["Contém", "Igual a"],
            width=130,
        )
        menu_filtrar.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))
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
        nome_novo = ui.entrada(quadro_colunas, placeholder_text="Novo nome da coluna", width=230)
        nome_novo.grid(row=1, column=1, sticky="ew", padx=10, pady=(0, 8))
        posicao = ui.entrada(quadro_colunas, placeholder_text="Posição (1, 2, 3...)", width=170)
        posicao.grid(row=2, column=1, sticky="ew", padx=10, pady=(0, 10))
        quadro_colunas.grid_columnconfigure(1, weight=1)

        def atualizar_menus(nome_atual: str | None = None) -> None:
            """Atualiza as listas depois que uma coluna muda de nome."""
            nomes = list(copia.columns)
            menu_ordenar.configure(values=[sem_ordenacao, *(nomes or [sem_coluna])])
            menu_filtrar.configure(values=[sem_coluna, *(nomes or [])])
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
            copia.rename(columns={atual: novo}, inplace=True)
            if atual in tipos:
                tipos[novo] = tipos.pop(atual)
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
                else:
                    mascara = texto_coluna.eq(termo.casefold())
                dados_finais = dados_finais.loc[mascara].copy()

            coluna_sort = coluna_ordenar.get()
            if coluna_sort in dados_finais.columns:
                chave = dados_finais[coluna_sort]
                tipo = tipos.get(coluna_sort, "Texto")
                if tipo == "Data":
                    chave = converter_datas(chave)
                elif tipo in {"Valor", "Número"}:
                    chave = pd.to_numeric(chave, errors="coerce")
                coluna_auxiliar = "__ordem_temporaria__"
                while coluna_auxiliar in dados_finais.columns:
                    coluna_auxiliar += "_"
                dados_finais[coluna_auxiliar] = chave
                dados_finais = dados_finais.sort_values(
                    coluna_auxiliar,
                    ascending=sentido.get() == "Crescente",
                    na_position="last",
                ).drop(columns=coluna_auxiliar)

            # Respeita a escolha manual feita no menu antes da exportação.
            tipo = self.rotulo_tipo_relatorio.get()
            nome_base = BASES_RELATORIO[tipo]
            PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
            caminho_saida = filedialog.asksaveasfilename(
                parent=janela,
                title=f"Salvar planilha limpa — {tipo}",
                initialdir=str(PASTA_SAIDA),
                initialfile=nome_base,
                defaultextension=".xlsx",
                filetypes=[("Pasta de trabalho do Excel", "*.xlsx")],
            )
            if not caminho_saida:
                return

            destino = Path(caminho_saida).resolve()
            aviso = verificar_destino(destino, tipo, self.arquivos)
            if aviso:
                messagebox.showerror("Destino não permitido", aviso, parent=janela)
                return

            resumo_itens: list[dict[str, object]] = [
                {"item": "arquivos_origem", "valor": ", ".join(self.arquivos_ativos)},
                {"item": "linhas_exportadas", "valor": len(dados_finais)},
                {"item": "colunas_exportadas", "valor": len(dados_finais.columns)},
                {
                    "item": "ordenacao",
                    "valor": coluna_sort if coluna_sort in dados_finais.columns else "sem ordenação",
                },
                {"item": "filtro", "valor": f"{coluna_filtro}: {operador_filtro.get()} {termo}" if termo else "sem filtro"},
            ]
            nomes_resumo = {
                "linhas_vazias_removidas": "Linhas vazias removidas",
                "linhas_duplicadas_removidas": "Linhas duplicadas removidas",
                "cpfs_invalidos": "CPFs inválidos",
                "cpfs_repetidos": "CPFs repetidos",
                "datas_invalidas": "Datas impossíveis ou não reconhecidas",
                "valores_invalidos": "Valores não reconhecidos",
                "problemas_registrados": "Ocorrências registradas",
            }
            resumo_itens = [
                {
                    "item": {
                        "arquivos_origem": "Arquivos de origem",
                        "linhas_exportadas": "Linhas exportadas",
                        "colunas_exportadas": "Colunas exportadas",
                        "ordenacao": "Ordenação aplicada",
                        "filtro": "Filtro aplicado",
                    }.get(str(item["item"]), str(item["item"])),
                    "valor": item["valor"],
                }
                for item in resumo_itens
            ]
            resumo_itens.extend(
                {
                    "item": nomes_resumo.get(nome, nome.replace("_", " ").title()),
                    "valor": valor,
                }
                for nome, valor in self.resumo_limpeza.items()
            )
            quadro_resumo = pd.DataFrame(resumo_itens).rename(
                columns={"item": "Indicador", "valor": "Resultado"}
            )
            colunas_problemas = [
                "arquivo", "linha", "coluna", "problema", "valor_original"
            ]
            quadro_problemas = pd.DataFrame(
                self.linhas_problema,
                columns=colunas_problemas,
            )
            try:
                # Se a gravação ou a formatação falhar, preserva a base anterior.
                with TemporaryDirectory(dir=destino.parent) as pasta_temporaria:
                    novo = Path(pasta_temporaria) / "novo.xlsx"
                    with pd.ExcelWriter(novo, engine="openpyxl") as escritor:
                        dados_finais.to_excel(escritor, index=False, sheet_name="Dados limpos")
                        quadro_resumo.to_excel(
                            escritor, index=False, sheet_name="Resumo", startrow=3
                        )
                        quadro_problemas.to_excel(
                            escritor, index=False, sheet_name="Linhas com problema"
                        )
                    self._aplicar_estilo_excel(novo)
                    novo.replace(destino)
            except Exception as erro:
                self._mostrar_erro("Não consegui salvar o arquivo novo", erro)
                return

            self.dados_exportar = dados_finais
            self.caminho_exportado = destino
            self.botao_relatorio.configure(state="normal")
            self._mostrar_previa(list(dados_finais.columns))
            self.mensagem.set(
                f"{len(dados_finais)} linhas exportadas. As ocorrências são da limpeza antes do filtro. "
                "Clique em Relatório para abrir o Power BI."
            )
            janela.destroy()
            orientacao = f"Clique em Relatório para gerar o painel de {tipo} com este arquivo."
            messagebox.showinfo(
                "Exportação concluída",
                f"Arquivo criado:\n{destino}\n\n"
                f"{len(dados_finais)} linhas exportadas e "
                f"{len(self.linhas_problema)} ocorrências registradas.\n\n{orientacao}",
            )

    def _aplicar_estilo_excel(self, caminho: Path) -> None:
        """Dá um visual consistente ao Excel sem mudar a estrutura dos dados."""
        from openpyxl import load_workbook
        from openpyxl.formatting.rule import FormulaRule
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter

        livro = load_workbook(caminho)
        verde = "008F5A"
        verde_escuro = "006B45"
        verde_claro = "E8F5ED"
        verde_alternado = "F5FAF7"
        amarelo_claro = "FFF2CC"
        vermelho_claro = "FCE4D6"
        fonte_cabecalho = Font(name="Aptos", size=11, bold=True, color="FFFFFF")
        preenchimento_verde = PatternFill("solid", fgColor=verde_claro)
        preenchimento_alternado = PatternFill("solid", fgColor=verde_alternado)
        preenchimento_ruim = PatternFill("solid", fgColor=vermelho_claro)
        preenchimento_atencao = PatternFill("solid", fgColor=amarelo_claro)

        def formatar_cabecalho(aba: object, linha: int) -> None:
            """Formata uma linha de títulos com o verde do modelo enviado."""
            aba.row_dimensions[linha].height = 28
            for celula in aba[linha]:
                celula.fill = PatternFill("solid", fgColor=verde)
                celula.font = fonte_cabecalho
                celula.alignment = Alignment(
                    horizontal="center", vertical="center", wrap_text=True
                )
                celula.border = Border(bottom=Side(style="medium", color=verde_escuro))

        def formatar_linhas(aba: object, primeira: int, ultima: int) -> None:
            """Cria faixas alternadas por regra do Excel, sem percorrer cada célula."""
            if ultima < primeira or aba.max_column == 0:
                return
            fim_coluna = get_column_letter(aba.max_column)
            intervalo = f"A{primeira}:{fim_coluna}{ultima}"
            aba.conditional_formatting.add(
                intervalo,
                FormulaRule(
                    formula=["MOD(ROW(),2)=0"],
                    fill=preenchimento_alternado,
                ),
            )
            aba.sheet_format.defaultRowHeight = 22

        def ajustar_larguras(aba: object, linha_cabecalho: int = 1) -> None:
            """Ajusta cada coluna ao conteúdo sem deixar campos enormes."""
            limite_linhas = min(aba.max_row, linha_cabecalho + 100)
            for indice_coluna in range(1, aba.max_column + 1):
                letra = get_column_letter(indice_coluna)
                maior = len(str(aba.cell(linha_cabecalho, indice_coluna).value or ""))
                for numero_linha in range(linha_cabecalho + 1, limite_linhas + 1):
                    valor = aba.cell(numero_linha, indice_coluna).value
                    maior = max(maior, len(str(valor)) if valor is not None else 0)
                aba.column_dimensions[letra].width = min(max(maior + 3, 12), 42)

        dados = livro["Dados limpos"]
        dados.sheet_view.showGridLines = False
        dados.sheet_properties.tabColor = verde
        dados.freeze_panes = "A2"
        if dados.max_column > 0:
            formatar_cabecalho(dados, 1)
            if dados.max_row > 1:
                formatar_linhas(dados, 2, dados.max_row)
            dados.auto_filter.ref = dados.dimensions
            ajustar_larguras(dados)

            for indice_coluna in range(1, dados.max_column + 1):
                celula_titulo = dados.cell(1, indice_coluna)
                titulo = str(celula_titulo.value or "")
                letra = get_column_letter(indice_coluna)
                tipo = self.tipos_colunas.get(titulo, "")
                if tipo in {"Valor", "Número", "CPF"}:
                    for numero_linha in range(2, dados.max_row + 1):
                        celula = dados.cell(numero_linha, indice_coluna)
                        if tipo == "Valor" and isinstance(celula.value, (int, float)):
                            celula.number_format = '"R$" #,##0.00;[Red]-"R$" #,##0.00'
                            celula.alignment = Alignment(horizontal="right", vertical="center")
                        elif tipo == "Número" and isinstance(celula.value, (int, float)):
                            celula.number_format = "#,##0.##;[Red]-#,##0.##"
                            celula.alignment = Alignment(horizontal="right", vertical="center")
                        elif tipo == "CPF":
                            celula.number_format = "@"

                intervalo = f"{letra}2:{letra}{max(dados.max_row, 2)}"
                if titulo.endswith("_valido") or titulo.endswith("_valida"):
                    dados.conditional_formatting.add(
                        intervalo,
                        FormulaRule(
                            formula=[f"{letra}2=TRUE"],
                            fill=PatternFill("solid", fgColor="D9EAD3"),
                            font=Font(color="276221", bold=True),
                        ),
                    )
                    dados.conditional_formatting.add(
                        intervalo,
                        FormulaRule(
                            formula=[f"{letra}2=FALSE"],
                            fill=preenchimento_ruim,
                            font=Font(color="9C0006", bold=True),
                        ),
                    )
                elif titulo.endswith("_repetido"):
                    dados.conditional_formatting.add(
                        intervalo,
                        FormulaRule(
                            formula=[f"{letra}2=TRUE"],
                            fill=preenchimento_atencao,
                            font=Font(color="7F6000", bold=True),
                        ),
                    )

        resumo = livro["Resumo"]
        resumo.sheet_view.showGridLines = False
        resumo.sheet_properties.tabColor = "E4B63C"
        resumo.merge_cells("A1:B1")
        titulo_resumo = resumo["A1"]
        titulo_resumo.value = "RESUMO DA LIMPEZA"
        titulo_resumo.fill = PatternFill("solid", fgColor=verde_escuro)
        titulo_resumo.font = Font(name="Aptos Display", size=17, bold=True, color="FFFFFF")
        titulo_resumo.alignment = Alignment(vertical="center", indent=1)
        resumo.row_dimensions[1].height = 38
        resumo.merge_cells("A2:B2")
        resumo["A2"] = "Arquivos de origem: " + ", ".join(self.arquivos_ativos)
        resumo["A2"].fill = preenchimento_verde
        resumo["A2"].font = Font(name="Aptos", size=10, color=verde_escuro, bold=True)
        resumo["A2"].alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        resumo.row_dimensions[2].height = 32
        resumo.merge_cells("A3:B3")
        resumo["A3"] = "Confira os indicadores abaixo e investigue as ocorrências na aba seguinte."
        resumo["A3"].font = Font(name="Aptos", size=10, italic=True, color="52645A")
        resumo["A3"].alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        resumo.row_dimensions[3].height = 26
        formatar_cabecalho(resumo, 4)
        if resumo.max_row > 4:
            formatar_linhas(resumo, 5, resumo.max_row)
        resumo.column_dimensions["A"].width = 38
        resumo.column_dimensions["B"].width = 56
        resumo.freeze_panes = "A5"
        if resumo.max_row >= 4:
            resumo.auto_filter.ref = f"A4:B{resumo.max_row}"

        problemas = livro["Linhas com problema"]
        problemas.sheet_view.showGridLines = False
        problemas.sheet_properties.tabColor = "D9822B"
        problemas.freeze_panes = "A2"
        if problemas.max_column > 0:
            formatar_cabecalho(problemas, 1)
            if problemas.max_row > 1:
                formatar_linhas(problemas, 2, problemas.max_row)
            problemas.auto_filter.ref = problemas.dimensions
            ajustar_larguras(problemas)
            for indice_coluna in range(1, problemas.max_column + 1):
                nome = str(problemas.cell(1, indice_coluna).value or "")
                if nome == "valor_original":
                    letra = get_column_letter(indice_coluna)
                    problemas.column_dimensions[letra].width = 42
                    for numero_linha in range(2, problemas.max_row + 1):
                        problemas.cell(numero_linha, indice_coluna).alignment = Alignment(
                            vertical="center", wrap_text=True
                        )
                if nome == "problema":
                    for numero_linha in range(2, problemas.max_row + 1):
                        celula = problemas.cell(numero_linha, indice_coluna)
                        texto = str(celula.value or "").casefold()
                        if "inválid" in texto or "impossível" in texto:
                            celula.fill = preenchimento_ruim
                            celula.font = Font(name="Aptos", size=10, color="9C0006", bold=True)
                        elif "repetido" in texto:
                            celula.fill = preenchimento_atencao
                            celula.font = Font(name="Aptos", size=10, color="7F6000", bold=True)

        livro.active = 0
        livro.properties.creator = ui.NOME
        livro.save(caminho)

    @staticmethod
    def _sugerir_tipo_relatorio(colunas: list[str]) -> str:
        """Sugere um modelo a partir dos cabeçalhos, com opção de correção manual."""
        nomes = {str(coluna).strip().casefold().replace("_", " ") for coluna in colunas}

        eh_vendas = (
            "id venda" in nomes
            or "data da venda" in nomes
            or {"produto", "vendedor", "total"}.issubset(nomes)
        )
        if eh_vendas:
            return "Vendas"

        tem_cpf = any("cpf" in nome for nome in nomes)
        eh_pessoas = tem_cpf and any(
            nome in nomes for nome in {"nome", "id pessoa", "data de cadastro"}
        )
        return "Pessoas" if eh_pessoas else "Genérico"

    def abrir_relatorio(self) -> None:
        """Escolhe entre um projeto novo e o painel já conectado à base padrão."""
        arquivo = self.caminho_exportado
        if arquivo is None or not arquivo.is_file():
            messagebox.showinfo("Exporte primeiro", "Exporte uma cópia Excel antes de abrir o painel.")
            return
        tipo = self.rotulo_tipo_relatorio.get()
        nome = "Generico" if tipo == "Genérico" else tipo
        salvo = Path(__file__).resolve().parent / "relatorios_power_bi" / f"Relatorio_{nome}.pbix"
        padrao = (PASTA_SAIDA / BASES_RELATORIO[tipo]).resolve()
        pode_abrir = arquivo.resolve() == padrao and salvo.is_file()
        janela = ui.nova_janela(self, "Relatório", 560, 454 if tipo == "Pessoas" else 410)
        ui.texto(janela, "POWER BI DESKTOP", 12, ui.CIANO, True).pack(
            anchor="w", padx=22, pady=(20, 3))
        ui.texto(janela, f"Relatório de {tipo}" if tipo != "Genérico" else "Relatório genérico",
                 22, negrito=True).pack(anchor="w", padx=22)
        fonte = ui.painel(janela)
        fonte.pack(fill="x", padx=20, pady=(14, 12))
        ui.texto(fonte, "Planilha exportada", 12, ui.SUAVE, True).pack(
            anchor="w", padx=15, pady=(12, 2))
        ui.texto(fonte, arquivo.name, 14, ui.VERDE, True, wraplength=475,
                 justify="left").pack(anchor="w", padx=15, pady=(0, 12))
        ui.texto(
            janela, "Gerar projeto cria uma cópia editável (.pbip) ligada a esta planilha. "
            "Quando o Power BI abrir, clique em Atualizar para carregar os dados.",
            14, ui.TEXTO, wraplength=510, justify="left",
        ).pack(anchor="w", padx=22, pady=(0, 12))
        ocultar = tk.BooleanVar(master=janela, value=False)

        def abrir(caminho: Path):
            janela.destroy()
            self.mensagem.set(f"{caminho.name} disponível. No Power BI, clique em Atualizar.")
            try:
                os.startfile(str(caminho))
            except (OSError, AttributeError):
                messagebox.showinfo(
                    "Abra o painel pelo Power BI Desktop",
                    f"O arquivo está pronto em\n{caminho}\n\n"
                    "Abra o Power BI Desktop, escolha Arquivo > Abrir e selecione o arquivo "
                    "acima. Depois clique em Atualizar.",
                )

        def gerar():
            try:
                projeto = gerar_relatorio(tipo, arquivo, ocultar.get())
            except (ValueError, OSError) as erro:
                messagebox.showerror("Não consegui gerar o relatório", str(erro), parent=janela)
                return
            abrir(projeto)

        if tipo == "Pessoas":
            ui.caixa(janela, text="Ocultar todo o CPF no projeto novo (padrão mascarado)",
                     variable=ocultar).pack(anchor="w", padx=23, pady=(0, 12))
        ui.botao(janela, principal=True, text="Gerar projeto", command=gerar,
                 height=42).pack(fill="x", padx=22, pady=(2, 10))
        if pode_abrir:
            botao_salvo = ui.botao(janela, text="Abrir painel salvo", command=lambda: abrir(salvo),
                                    height=37)
            botao_salvo.pack(fill="x", padx=22)
            # O PBIX antigo mantém as próprias configurações de privacidade.
            ocultar.trace_add("write", lambda *_: botao_salvo.configure(
                state="disabled" if ocultar.get() else "normal"))
            detalhe = "O painel salvo (.pbix) mantém as configurações que você já escolheu."
        elif arquivo.resolve() != padrao:
            detalhe = "Você escolheu outro destino. Gere um projeto para usar o arquivo desta exportação."
        else:
            detalhe = "Depois, salve uma cópia como relatorios_power_bi/" + salvo.name + " para reutilizá-la."
        ui.texto(janela, detalhe, 12, ui.SUAVE, wraplength=500, justify="left").pack(
            anchor="w", padx=22, pady=(10, 12))

    def selecionar_arquivos(self) -> None:
        """Abre o seletor do Windows e aceita vários arquivos de uma vez."""
        caminhos = filedialog.askopenfilenames(
            title="Escolha uma ou mais planilhas",
            filetypes=[("Planilhas Excel e CSV", "*.xlsx *.csv"), ("Todos os arquivos", "*.*")],
        )
        if not caminhos:
            return

        invalidos = [
            caminho
            for caminho in caminhos
            if Path(caminho).suffix.lower() not in {".xlsx", ".csv"}
        ]
        if invalidos:
            messagebox.showerror("Formato não aceito", "Escolha somente arquivos .xlsx e .csv.")
            return

        self.arquivos = list(caminhos)
        opcoes = [
            f"{indice + 1}. {Path(caminho).name}"
            for indice, caminho in enumerate(self.arquivos)
        ]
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
        """Mostra abas disponíveis e lê a planilha escolhida como texto."""
        caminho = self._caminho_atual()
        if caminho is None:
            return
        try:
            if Path(caminho).suffix.lower() == ".xlsx":
                # Fecha a leitura das abas antes de abrir a folha no pandas.
                with pd.ExcelFile(caminho, engine="openpyxl") as livro:
                    abas = livro.sheet_names
                self.menu_abas.configure(values=abas, state="normal")
                self.rotulo_aba.set(abas[0])
            else:
                self.menu_abas.configure(values=["CSV (não possui abas)"], state="disabled")
                self.rotulo_aba.set("CSV (não possui abas)")
            self._ler_planilha_atual()
        except Exception as erro:
            self._falha_de_leitura("Não consegui abrir esse arquivo", erro)

    def _ao_mudar_aba(self, _aba: str) -> None:
        self._ler_planilha_atual()

    @staticmethod
    def _detectar_csv(caminho: str) -> tuple[str, str]:
        """Tenta UTF-8 e Latin-1 e descobre se o CSV usa vírgula ou ponto e vírgula."""
        # Lê só o começo do arquivo para não carregar um CSV grande inteiro na memória.
        with Path(caminho).open("rb") as arquivo:
            amostra_bytes = arquivo.read(8192)
        codificacao = "utf-8-sig"
        try:
            amostra = amostra_bytes.decode(codificacao)
        except UnicodeDecodeError:
            codificacao = "latin-1"
            amostra = amostra_bytes.decode(codificacao)

        try:
            separador = csv.Sniffer().sniff(amostra, delimiters=";,").delimiter
        except csv.Error:
            linhas = amostra.splitlines()
            primeira_linha = linhas[0] if linhas else ""
            separador = ";" if primeira_linha.count(";") > primeira_linha.count(",") else ","
        return separador, codificacao

    def _ler_planilha_atual(self) -> None:
        """Lê o arquivo mantendo os valores em texto para preservar CPFs e códigos."""
        caminho = self._caminho_atual()
        if caminho is None:
            return
        try:
            if Path(caminho).suffix.lower() == ".xlsx":
                dados = pd.read_excel(
                    caminho,
                    sheet_name=self.rotulo_aba.get(),
                    dtype=str,
                    keep_default_na=False,
                    engine="openpyxl",
                )
                detalhe = f"Excel | aba: {self.rotulo_aba.get()}"
            else:
                separador, codificacao = self._detectar_csv(caminho)
                dados = pd.read_csv(
                    caminho,
                    sep=separador,
                    encoding=codificacao,
                    dtype=str,
                    keep_default_na=False,
                    na_filter=False,
                    engine="python",
                )
                nome_separador = "ponto e vírgula" if separador == ";" else "vírgula"
                detalhe = f"CSV | separador: {nome_separador} | codificação: {codificacao}"

            self.dados = dados
            self.dados_limpos = None
            self.dados_exportar = None
            self.caminho_exportado = None
            nome_origem = Path(caminho).name
            self.arquivos_ativos = [nome_origem]
            self.origens_linha = {
                indice: {"arquivo": nome_origem, "linha": int(indice) + 2}
                for indice in dados.index
            }
            self.linhas_problema = []
            self.resumo_limpeza = {}
            self.botao_exportar.configure(state="disabled")
            self.botao_relatorio.configure(state="disabled")
            if len(self.arquivos) > 1:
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
            self.mensagem.set(
                f"{detalhe}. Confira os tipos e marque as colunas que deseja tratar."
            )
            self._mostrar_previa(list(dados.columns))
        except Exception as erro:
            self._falha_de_leitura("Não consegui ler os dados", erro)

    def _falha_de_leitura(self, titulo, erro):
        """Impede o uso de dados do arquivo anterior se a nova leitura falhar."""
        self._invalidar_limpeza()
        self.dados = None
        self.arquivos_ativos = []
        self._mostrar_selecao_de_colunas([])
        self._mostrar_previa([])
        self.botao_juntar.grid_remove()
        for botao in (self.botao_conferir, self.botao_limpar, self.menu_tipo_relatorio):
            botao.configure(state="disabled")
        self.mensagem.set("Não foi possível abrir a planilha. Escolha outro arquivo ou outra aba.")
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

        for i, coluna in enumerate(colunas):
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
                self.lista_colunas, values=TIPOS_DE_COLUNA, width=105, height=27,
                command=lambda tipo, nome=coluna: self._ao_mudar_tipo(nome, tipo),
            )
            seletor.set(self.tipos_colunas[coluna])
            seletor.grid(row=i, column=1, sticky="e", padx=(0, 3), pady=4)

    def _alternar_coluna(self) -> None:
        self._invalidar_limpeza()
        self.conferir()

    def conferir(self) -> None:
        """Confere a seleção sem apagar os resultados de uma limpeza já feita."""
        if self.dados is None:
            messagebox.showinfo("Selecione um arquivo", "Clique em Selecionar para abrir a planilha.")
            return
        colunas = [nome for nome, marcada in self.colunas_escolhidas.items() if marcada.get()]
        self.botao_limpar.configure(state="normal" if colunas else "disabled")
        if self.caminho_exportado is not None:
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

    def _mostrar_previa(self, colunas: list[str]) -> None:
        """Mostra no máximo 100 linhas e usa o total real nos indicadores."""
        self._limpar_tabela()
        if self.caminho_exportado is not None:
            dados = self.dados_exportar
            situacao, passo = "Exportado", 5
        elif self.dados_limpos is not None:
            dados = self.dados_limpos
            situacao, passo = "Dados limpos", 4
        else:
            dados = self.dados
            situacao, passo = "Original", 2
        colunas = list(dict.fromkeys(c for c in colunas if dados is not None and c in dados.columns))
        valores = (
            len(self.arquivos_ativos), len(dados) if dados is not None else None, len(colunas),
            len(self.linhas_problema) if self.dados_limpos is not None else None,
        )
        for contador, valor in zip(self.contadores, valores):
            numero = "—" if valor is None else f"{valor:,}".replace(",", ".")
            contador.configure(text=numero, font=ui.fonte(23 if len(numero) <= 6 else 16, True))
        self._destacar_passo(passo if colunas else 1)
        if not colunas:
            self.quadro_tabela.grid_remove()
            self.inicio.grid()
            self.chamada.configure(text="Escolha as colunas" if self.colunas_escolhidas else "Selecione uma planilha")
            self.dica.configure(text="Marque as colunas na lista à esquerda." if self.colunas_escolhidas
                                else "Clique aqui para abrir um arquivo XLSX ou CSV.")
            self.situacao.configure(text="   Sem dados   ", text_color=ui.LILAS, fg_color="#292446")
            self.texto_previa = "Até 100 linhas"
            self.legenda.configure(text=self.texto_previa)
            return

        self.inicio.grid_remove()
        self.quadro_tabela.grid(row=2, column=0, sticky="nsew", padx=9, pady=(7, 10))
        self.situacao.configure(text=f"   {situacao}   ", text_color=ui.VERDE if passo >= 4 else ui.CIANO,
                                 fg_color="#103332" if passo >= 4 else ui.ATIVO)
        self.texto_previa = f"{min(len(dados), 100)} de {len(dados)} linhas"
        self.legenda.configure(text=self.texto_previa)
        previa = dados.loc[:, colunas].head(100)
        # Identificadores internos evitam conflitos com cabeçalhos como '#1' ou '0'.
        ids = [f"c{i}" for i in range(len(colunas))]
        self.tabela.configure(columns=ids)
        escala = self._get_window_scaling()
        for codigo, nome in zip(ids, colunas):
            tamanho = max(len(str(nome)) + 2, max((len(str(v)) for v in previa[nome]), default=0))
            largura = max(94, min(265, tamanho * 8 + 24))
            self.tabela.heading(codigo, text=str(nome), anchor="w")
            self.tabela.column(codigo, width=int(largura * escala), minwidth=60, stretch=True)
        for i, linha in enumerate(previa.itertuples(index=False, name=None)):
            textos = ["(vazio)" if self._valor_vazio(valor) else str(valor) for valor in linha]
            tags = ["par" if i % 2 else "impar"]
            if any((str(nome).endswith(("_valida", "_valido")) and str(v) == "False")
                   or (str(nome).endswith("_repetido") and str(v) == "True")
                   for nome, v in zip(colunas, linha)):
                tags.append("pendencia")
            self.tabela.insert("", "end", values=textos, tags=tags)

    @staticmethod
    def _mostrar_erro(titulo: str, erro: Exception) -> None:
        """Exibe uma explicação curta e preserva o detalhe técnico para diagnóstico."""
        mensagem = f"{type(erro).__name__}: {erro}"
        messagebox.showerror(
            titulo,
            f"Confira se o arquivo não está aberto em outro programa.\n\nDetalhe: {mensagem}",
        )


if __name__ == "__main__":
    janela = AplicativoPlanilhas()
    janela.mainloop()
