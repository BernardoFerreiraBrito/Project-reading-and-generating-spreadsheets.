"""Liga a sessão da janela ao banco, sem depender dos arquivos de entrada."""
from pathlib import Path
from tkinter import messagebox
import json

from scripts.banco_local import BancoLocal, ErroBanco


def capturar(app):
    """As três etapas mantêm a ordem, os índices e os valores de cada célula."""
    limpo = app.dados_limpos is not None
    exportado = app.dados_exportar is not None
    opcoes = {
        "modelo": app.rotulo_tipo_relatorio.get(),
        "fontes": [Path(n).name for n in app.arquivos_ativos],
        "aba": app.dados.attrs.get("tabela", ""),
        "area": app.dados.attrs.get("areas_usadas", ""),
        "tipos": app.tipos_colunas,
        "selecionadas": [c for c, v in app.colunas_escolhidas.items() if v.get()],
        "regras": {c: v.get() for c, v in app.opcoes_limpeza.items()},
        "origens": [[int(i), origem] for i, origem in app.origens_linha.items()],
        "excluidas": [[int(i), causa] for i, causa in app.excluidas.items()] if limpo else [],
        "motivos": [[int(i), c, causas] for (i, c), causas in app.motivos.items()] if limpo else [],
        "problemas": app.linhas_problema if limpo else [],
        "resumo": app.resumo_limpeza if limpo else {},
        "nomes": app.nomes_originais if exportado else {},
        "previa": app.colunas_visiveis,
        "omitir": getattr(app,"omitir_colunas",{}),
        "painel": app.historico.painel,
    }
    return dict(opcoes=opcoes, dados_originais=app.dados, dados_tratados=app.dados_limpos,
                dados_exportados=app.dados_exportar, painel=app.historico.painel)


class Historico:
    def __init__(self, app, banco=None):
        self.app = app
        self.banco = banco if banco is not None else BancoLocal()
        self.iniciar()
        self.aviso = ""
        try:
            self.modo = self.banco.modo()
        except ErroBanco as erro:
            # A limpeza e o Excel continuam disponíveis quando o histórico falha.
            self.modo = "Desativado"
            self.aviso = str(erro)

    def iniciar(self, nome=""):
        self.trabalho = None
        self.nome = nome
        self.painel = None
        self.reaberto = False

    def titulo(self):
        if self.nome:
            return self.nome
        fontes = self.app.arquivos_ativos
        if not fontes:
            return ""
        nome = Path(fontes[0]).stem
        if len(fontes) > 1:
            nome += f" + {len(fontes)-1}"
        elif self.app.dados is not None and self.app.dados.attrs.get("tabela"):
            nome += " · " + self.app.dados.attrs["tabela"]
        return " ".join(nome.split())[:90]

    def configurar(self, modo):
        self.banco.configurar(modo)
        if self.modo != modo:
            self.trabalho = None
        self.modo = modo
        self.aviso = ""
        self.atualizar_rotulo()

    def atualizar_rotulo(self):
        estado = "Proteger" if "F8 → Proteger" in self.aviso else "Verificar" if self.aviso else self.modo
        self.app.botao_historico.configure(text=f"Histórico   ·   {estado}    F8")

    def salvar(self, nome):
        if self.app.dados is None:
            raise ErroBanco("Abra um arquivo antes de salvar uma cópia.")
        return self.banco.salvar(nome, capturar(self.app))

    def automatico(self, evento):
        if evento == "importacao":
            self.iniciar()
        elif evento in ("limpeza", "exportacao"):
            self.painel = None
        if self.modo != "Automático":
            return
        try:
            if evento == "painel" and self.trabalho is not None:
                self.banco.registrar_painel(self.trabalho, self.painel)
            else:
                # Uma cópia reaberta é preservada. Alterações criam uma nova sessão.
                titulo, estado = self.titulo(), capturar(self.app)
                def gravar():
                    return self.banco.salvar(titulo, estado, automatico=True,
                                             trabalho=self.trabalho, limpeza=evento == "limpeza")
                if self.app.dados.size >= 25000 and not getattr(self.app, "ocupado", False):
                    from scripts import visual
                    self.trabalho = visual.processar(self.app, "Salvando o histórico local", gravar)
                else:
                    self.trabalho = gravar()
            self.aviso = ""
        except ErroBanco as erro:
            self.aviso = str(erro)
            self.modo = "Desativado"
            messagebox.showwarning("A cópia automática falhou", f"{erro}\n\n"
                "A gravação automática foi pausada nesta janela. O trabalho continua na tela. "
                "Confira F8 ou use Exportar.", parent=self.app)
        self.atualizar_rotulo()

    def registrar(self, painel):
        filtros = {k: painel[k] for k in ("periodo", "ate", "categoria", "dimensao", "frequencia", "moeda") if k in painel}
        novo = dict(modelo=self.app.rotulo_tipo_relatorio.get(), filtros=filtros,
                    indicadores=[list(par) for par in painel["cartoes"]])
        if novo != self.painel:
            self.painel = novo
            # Abrir um trabalho para consultar o último painel não duplica o registro.
            self.automatico("painel")

    def abrir(self, codigo):
        estado = self.banco.carregar(codigo)
        op = estado["opcoes"]
        bruto = estado["dados_originais"]
        limpo = estado["dados_tratados"]
        exportado = estado["dados_exportados"]
        app = self.app
        # Valide tudo antes de descartar a prévia atual.
        try:
            if (bruto is None or set(bruto) != set(op["tipos"]) or not bruto.index.is_unique
                    or op["modelo"] not in app.menu_tipo_relatorio.cget("values")
                    or not set(op["selecionadas"]).issubset(bruto.columns)
                    or not op["fontes"] or not isinstance(op["regras"], dict)):
                raise ErroBanco("A estrutura deste trabalho é incompatível.")
            origens = dict(op["origens"])
            excluidas = dict(op["excluidas"])
            # Não regrava a sessão antiga. A nova prévia omite avisos de mera repetição.
            motivos = {(i, c): [m for m in causas if m != "CPF repetido"] for i, c, causas in op["motivos"]}
            motivos = {k: v for k, v in motivos.items() if v}
            omitir = {c:tuple(v) for c,v in op.get("omitir",{}).items() if c in bruto}
            if limpo is not None and (set(limpo.index) != set(bruto.index) - set(excluidas)
                    or not (set(bruto.columns)-set(omitir)).issubset(limpo.columns)):
                raise ErroBanco("As linhas tratadas não correspondem à origem salva.")
            if exportado is not None and (limpo is None or set(exportado) != set(op["nomes"])
                    or not set(exportado.index).issubset(limpo.index)):
                raise ErroBanco("O recorte da exportação está incompleto.")
            aba, area = op["aba"], op["area"]
            itens = op["previa"]
            problemas, resumo, nomes = op["problemas"], op["resumo"], op["nomes"]
            problemas = [p for p in problemas if p.get("problema") != "CPF repetido"]
            if "problemas_registrados" in resumo:
                resumo = dict(resumo, problemas_registrados=len(problemas))
            painel = op.get("painel")
            if estado["relatorios"]:
                ultimo = estado["relatorios"][-1]
                if ultimo["instante"] >= op.get("inicio_painel", "") and ultimo["modelo"] == op["modelo"]:
                    painel = dict(modelo=ultimo["modelo"], filtros=json.loads(ultimo["filtros"]),
                                  indicadores=json.loads(ultimo["indicadores"]))
        except (KeyError, ValueError, TypeError, AttributeError) as erro:
            raise ErroBanco("Não consegui conferir o trabalho salvo. A prévia foi preservada.") from erro

        self.iniciar(estado["nome"])
        self.reaberto = True
        app._invalidar_limpeza()
        self.painel = painel
        app.arquivos = []  # O histórico não pode tentar abrir uma fonte que já mudou.
        app.arquivos_ativos = op["fontes"]
        app.intervalos.clear()
        app.separadores.clear()
        app.tabelas_escolhidas.clear()
        app.escolhendo_separador = False
        app._mostrar_intervalo()
        app.botao_juntar.grid_remove()
        app.menu_arquivos.configure(values=[self.nome], state="disabled")
        app.rotulo_arquivo.set(self.nome)
        app.legenda_abas.configure(text="Origem")
        app.menu_abas.configure(values=["Histórico local"], state="disabled")
        app.rotulo_aba.set(f"Histórico · {aba}" if aba else "Histórico local")
        app.dados = bruto
        app.omitir_colunas = omitir
        bruto.attrs.update(tabela=aba, areas_usadas=area)
        app.dados_limpos, app.dados_exportar, app.nomes_originais = limpo, exportado, nomes
        app.origens_linha, app.excluidas, app.motivos = origens, excluidas, motivos
        app.linhas_problema, app.resumo_limpeza = problemas, resumo
        app.tipos_colunas = op["tipos"]
        app._mostrar_rh()
        app._mostrar_selecao_de_colunas(list(bruto))
        for nome, caixa in app.colunas_escolhidas.items():
            caixa.set(nome in op["selecionadas"])
        for nome, caixa in app.opcoes_limpeza.items():
            caixa.set(op["regras"].get(nome, False))
        app.rotulo_tipo_relatorio.set(op["modelo"])
        app._mostrar_rh()
        app.menu_tipo_relatorio.configure(state="normal")
        app.botao_limpar.configure(state="normal" if op["selecionadas"] else "disabled")
        app.botao_conferir.configure(state="normal")
        for botao in (app.botao_exportar, app.botao_relatorio):
            botao.configure(state="normal" if limpo is not None else "disabled")
        app._mostrar_previa(itens)
        app.mensagem.set("Trabalho reaberto do histórico local. " +
                         ("Clique em Relatório para consultar o painel." if limpo is not None
                          else "Confira as colunas antes de limpar."))
