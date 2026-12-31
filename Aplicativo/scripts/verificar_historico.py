"""Testes com dados fictícios e banco temporário, sem alterar as preferências reais."""
from contextlib import closing, ExitStack
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from scripts import banco_local as bd, acessibilidade, gerar_dados_teste, revisao, teclado


class Historico(unittest.TestCase):
    def setUp(self):
        pilha = self.enterContext(ExitStack())
        self.pasta = Path(pilha.enter_context(TemporaryDirectory()))
        self.arquivo = self.pasta / "banco de teste" / "meu #banco.db"
        pilha.enter_context(patch.object(bd, "CAMINHO", self.arquivo))
        pilha.enter_context(patch.object(acessibilidade, "AJUSTES", self.pasta / "config.json"))
        pilha.enter_context(patch.object(app, "PASTA_SAIDA", self.pasta / "Saída"))
        self.avisos = pilha.enter_context(patch("tkinter.messagebox.showinfo"))
        self.pergunta = pilha.enter_context(patch("tkinter.messagebox.askyesno", return_value=True))
        for caixa in ("showwarning", "showerror"):
            pilha.enter_context(patch("tkinter.messagebox." + caixa,
                side_effect=lambda titulo, texto, **_: self.fail(f"{titulo} {texto}")))
        self.banco = bd.BancoLocal()
        self.abertas = []
        self.addCleanup(self.encerrar)

    def janela(self):
        raiz = app.AplicativoPlanilhas()
        self.abertas.append(raiz)
        raiz.attributes("-alpha", 0)
        raiz.update()
        return raiz

    def encerrar(self):
        while self.abertas:
            raiz = self.abertas.pop()
            raiz.update_idletasks()
            # Estes testes criam várias janelas independentes no mesmo processo.
            for timer in raiz.tk.call("after", "info"):
                raiz.tk.call("after", "cancel", timer)
            raiz.destroy()
            if raiz.pasta_exemplo:
                raiz.pasta_exemplo.cleanup()

    def importar(self, raiz, dados, nome="origem.csv"):
        caminho = self.pasta / nome
        dados.to_csv(caminho, sep=";", index=False, encoding="utf-8-sig")
        raiz._receber_arquivos([caminho])
        return caminho

    def test_desativado_nao_cria_banco(self):
        raiz = self.janela()
        self.assertTrue(raiz.bind("<F8>"))
        janela = raiz.abrir_historico()
        janela.update()
        janela.destroy()
        self.importar(raiz, gerar_dados_teste.criar_dados_vendas())
        raiz.limpar_dados()
        painel = raiz.abrir_painel()
        painel.janela.destroy()
        with self.assertRaises(bd.ErroBanco):
            raiz.historico.salvar("Sem permissão")
        self.assertEqual(self.banco.listar(), [])
        self.assertFalse(self.arquivo.parent.exists())

    def test_manual_e_reabertura(self):
        raiz = self.janela()
        h = raiz.historico
        h.configurar("Manual")
        entrada = self.importar(raiz, gerar_dados_teste.criar_dados_pessoas())
        raiz.limpar_dados()
        self.assertEqual(h.banco.listar(), [])
        original, tratado = raiz.dados.copy(), raiz.dados_limpos.copy()
        antes = list(revisao.comparar(raiz))
        codigo = h.salvar("Pessoas d'água")
        self.encerrar()
        entrada.rename(self.pasta / "fora da origem.csv")
        outra = self.janela()
        self.assertEqual(outra.historico.modo, "Manual")
        outra.historico.abrir(codigo)
        pd.testing.assert_frame_equal(outra.dados, original)
        pd.testing.assert_frame_equal(outra.dados_limpos, tratado)
        self.assertEqual(outra.dados_limpos.iloc[1]["CPF"], "001.234.567-97")
        self.assertEqual(list(revisao.comparar(outra)), antes)
        painel = outra.abrir_painel()
        self.assertEqual(painel.painel["linhas"], 6)
        painel.janela.destroy()
        outra.limpar_dados()
        self.assertEqual(len(outra.dados_limpos), 6)
        self.assertEqual(len(h.banco.listar()), 1)

    def test_automatico_e_relatorio(self):
        raiz = self.janela()
        h = raiz.historico
        h.configurar("Automático")
        origem = self.importar(raiz, gerar_dados_teste.criar_dados_vendas())
        original = origem.read_bytes()
        codigo = h.trabalho
        self.assertIsNotNone(codigo)
        self.assertIsNone(h.banco.carregar(codigo)["dados_tratados"])
        raiz.limpar_dados()
        raiz.limpar_dados()
        painel = raiz.abrir_painel()
        painel.menus["periodo"].set("2025-01")
        painel.atualizar("periodo")
        painel.janela.destroy()
        self.assertEqual(len(h.banco.listar()), 1)
        estado = h.banco.carregar(codigo)
        self.assertEqual(len(estado["limpezas"]), 2)
        self.assertEqual(len(estado["relatorios"]), 2)
        self.assertEqual(len(estado["dados_tratados"]), 7)
        self.assertEqual(len(estado["dados_originais"]), 9)
        self.assertEqual(origem.read_bytes(), original)
        h.abrir(codigo)
        painel = raiz.abrir_painel()
        self.assertEqual(painel.painel["periodo"], "2025-01")
        self.assertEqual(dict(painel.painel["cartoes"])["Faturamento"], "R$ 3.679,70")
        painel.janela.destroy()
        self.assertEqual(len(h.banco.listar()), 1)
        h.configurar("Desativado")
        self.assertEqual(bd.BancoLocal().modo(), "Desativado")
        self.importar(raiz, gerar_dados_teste.criar_dados_pessoas(), "pessoas.csv")
        raiz.limpar_dados()
        self.assertEqual(len(h.banco.listar()), 1)
        h.banco.excluir(codigo)
        for tabela in ("importacoes", *bd.TABELAS, "historico_limpeza", "relatorios"):
            with bd._conectar(self.arquivo) as con:
                self.assertEqual(con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0], 0)
        self.assertEqual(origem.read_bytes(), original)

    def test_exportacao_filtrada(self):
        raiz = self.janela()
        h = raiz.historico
        h.configurar("Automático")
        self.importar(raiz, gerar_dados_teste.criar_dados_vendas())
        raiz.limpar_dados()
        destino = self.pasta / "nova.xlsx"
        comandos, menus, entradas = {}, [], []
        botao, menu, entrada = app.ui.botao, app.ui.menu, app.ui.entrada
        def criar_botao(pai, **kw):
            comandos[kw["text"]] = kw["command"]
            return botao(pai, **kw)
        def criar_menu(pai, **kw):
            menus.append(menu(pai, **kw))
            return menus[-1]
        def criar_entrada(pai, **kw):
            entradas.append(entrada(pai, **kw))
            return entradas[-1]
        with patch.object(app.ui, "botao", criar_botao), patch.object(app.ui, "menu", criar_menu), \
                patch.object(app.ui, "entrada", criar_entrada), \
                patch("tkinter.filedialog.asksaveasfilename", return_value=str(destino)):
            raiz.abrir_organizacao_exportacao()
            next(m for m in menus if m.cget("values")[0] == "(sem coluna)").set("UF")
            entradas[0].insert(0, "SP")
            comandos["Salvar arquivo novo"]()
        self.assertEqual(len(raiz.dados_exportar), 4)
        livro = load_workbook(destino)
        self.assertEqual(livro["Dados limpos"].max_row, 5)
        livro.close()
        self.assertEqual(h.banco.listar()[0]["etapa"], "Exportado")
        h.abrir(h.trabalho)
        self.assertEqual(len(raiz.dados_limpos), 7)
        self.assertEqual(len(revisao.base_painel(raiz)), 4)
        self.assertEqual(len(raiz.tabela.get_children()), 4)

        # Uma exportação após reabrir deve respeitar o recorte que está na tela.
        segundo = self.pasta / "reaberta.xlsx"
        with patch.object(app.ui, "botao", criar_botao), \
                patch("tkinter.filedialog.asksaveasfilename", return_value=str(segundo)):
            raiz.abrir_organizacao_exportacao()
            comandos["Salvar arquivo novo"]()
        pd.testing.assert_frame_equal(pd.read_excel(destino), pd.read_excel(segundo))
        self.assertEqual(len(h.banco.listar()), 2)

    def test_quatro_formatos(self):
        from scripts.gerar_exemplos_importacao import gerar
        raiz = self.janela()
        h = raiz.historico
        h.configurar("Manual")
        for arquivo in gerar(self.pasta / "formatos"):
            with self.subTest(formato=arquivo.suffix):
                original = arquivo.read_bytes()
                raiz._receber_arquivos([arquivo])
                if "ID venda" not in raiz.dados.columns:
                    raiz.rotulo_aba.set("Vendas")
                    raiz._ao_mudar_aba("Vendas")
                raiz.limpar_dados()
                antes = raiz.dados_limpos.copy()
                codigo = h.salvar(arquivo.name)
                self.assertEqual(original, arquivo.read_bytes())
                arquivo.rename(arquivo.with_suffix(arquivo.suffix + ".movido"))
                h.abrir(codigo)
                pd.testing.assert_frame_equal(raiz.dados_limpos, antes)
                self.assertEqual(len(raiz.dados), 9)
                self.assertEqual(len(raiz.dados_limpos), 7)
                self.assertAlmostEqual(raiz.dados_limpos["Total"].sum(), 6058.60)
        self.assertEqual(len(h.banco.listar()), 4)

    def test_transacao_e_banco_estranho(self):
        raiz = self.janela()
        h = raiz.historico
        h.configurar("Automático")
        self.importar(raiz, pd.DataFrame({"ID":["001","002"], "Valor":["10,20","12"]}))
        from scripts.trabalhos import capturar
        estado = capturar(raiz)
        estado["dados_originais"] = pd.DataFrame({"ID":["001", object()]})
        with self.assertRaises(bd.ErroBanco):
            h.banco.salvar("Erro", estado, automatico=True, trabalho=h.trabalho)
        self.assertEqual(h.banco.carregar(h.trabalho)["dados_originais"].iloc[1, 0], "002")
        self.banco.configurar("Manual")
        with self.assertRaises(bd.ErroBanco):
            h.banco.salvar("Outra janela", capturar(raiz), automatico=True, trabalho=h.trabalho)
        outro = self.pasta / "outro.db"
        with closing(sqlite3.connect(outro)) as con:
            con.execute("CREATE TABLE exemplo (coluna TEXT)")
        original = outro.read_bytes()
        with self.assertRaises(bd.ErroBanco):
            bd.BancoLocal(outro).configurar("Manual")
        self.assertEqual(outro.read_bytes(), original)

    def test_botoes(self):
        raiz = self.janela()
        self.importar(raiz, gerar_dados_teste.criar_dados_vendas())
        raiz.aplicar_preferencias("Alto contraste", 130, True)
        janela = raiz.abrir_historico()
        janela.update()
        controles = list(teclado._ordem(janela))
        menu = next(c for c in controles if isinstance(c, app.ctk.CTkOptionMenu))
        botoes = {c.cget("text"): c for c in controles if isinstance(c, app.ctk.CTkButton)}
        teclado._escolher(menu, "Manual")
        self.pergunta.return_value = False
        botoes["Aplicar modo"].invoke()
        self.assertFalse(self.arquivo.exists())
        self.pergunta.return_value = True
        teclado._escolher(menu, "Manual")
        botoes["Aplicar modo"].invoke()
        botoes["Salvar cópia"].invoke()
        self.assertEqual(len(self.banco.listar()), 1)
        self.pergunta.return_value = False
        botoes["Excluir cópia"].invoke()
        self.assertEqual(len(self.banco.listar()), 1)
        self.pergunta.return_value = True
        botoes["Excluir cópia"].invoke()
        self.assertEqual(self.banco.listar(), [])
        janela.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
