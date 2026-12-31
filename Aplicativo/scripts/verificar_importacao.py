"""Compara os quatro leitores, a limpeza e o Excel com dados fictícios."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import pandas as pd
from openpyxl import load_workbook, Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from scripts import lotes, motor, perfis, teclado
from scripts.gerar_exemplos_importacao import gerar
from scripts.leitura import ler_arquivo, listar_tabelas
from scripts.indicadores import analisar
from scripts.verificar_fidelidade import REGRAS


class Importacao(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)
        self.arquivos = gerar(self.pasta / "entrada")
        self.antes = [a.read_bytes() for a in self.arquivos]

    def tearDown(self):
        self.assertEqual(self.antes, [a.read_bytes() for a in self.arquivos])

    def test_quatro_leitores(self):
        vendas, _ = ler_arquivo(self.arquivos[0], "Vendas")
        pessoas, _ = ler_arquivo(self.arquivos[0], "Pessoas")
        for caminho in self.arquivos:
            bruto, _ = ler_arquivo(caminho, "Vendas")
            pd.testing.assert_frame_equal(vendas, bruto, check_dtype=False)
            self.assertEqual(len(bruto), 9)
            tipos = {c:motor.sugerir_tipo(c) for c in bruto}
            saida = motor.limpar(bruto, tipos, list(bruto), REGRAS)
            self.assertEqual(len(saida.dados), 7)
            painel = analisar(saida.dados, "Vendas")
            self.assertEqual(dict(painel["cartoes"])["Faturamento"], "R$ 6.058,60")
            self.assertEqual(dict(painel["series"][2]["itens"])["Maria Almeida"], 4749.90)
            if caminho.suffix != ".csv":
                self.assertIn("Pessoas", listar_tabelas(caminho))
                p, _ = ler_arquivo(caminho, "Pessoas")
                pd.testing.assert_frame_equal(pessoas, p, check_dtype=False)
                self.assertTrue(p.at[1, "CPF"].startswith("00"))
                with self.assertRaises(ValueError):
                    ler_arquivo(caminho, "Não existe")
            else:
                self.assertEqual(listar_tabelas(caminho), [])

    def test_lote_e_excel(self):
        bruto, _ = ler_arquivo(self.arquivos[0])
        tipos = {c:motor.sugerir_tipo(c) for c in bruto}
        perfil = perfis.criar_perfil("Exemplo", tipos, list(bruto), REGRAS, "Vendas", "Vendas")
        itens = lotes.inspecionar(self.pasta / "entrada", perfil)
        self.assertEqual(len(itens), 4)
        for item in itens:
            self.assertEqual(item["estado"], "Pronto", item["motivo"])
            self.assertEqual(len(item["amostra"]), 5)
            item["confirmado"] = True
        saidas = lotes.executar(itens, perfil, self.pasta / "saida", motor.processar)
        base = None
        for item in saidas:
            self.assertEqual(item["estado"], "Concluído", item["motivo"])
            livro = load_workbook(item["saida"])
            try:
                tabela = livro["Dados limpos"]
                self.assertEqual(tabela.max_row, 8)
                self.assertEqual(tabela["B2"].data_type, "d")
                self.assertEqual(tabela["H2"].data_type, "n")
                self.assertEqual(tabela["J2"].value, 3499.90)
                self.assertEqual(tabela.freeze_panes, "A2")
                self.assertEqual(tabela.auto_filter.ref, "A1:O8")
                registros = list(tabela.values)
                if base is None:
                    base = registros
                self.assertEqual(registros, base)
            finally:
                livro.close()

    def test_troca_na_janela(self):
        janela = app.AplicativoPlanilhas()
        janela.attributes("-alpha", 0.0)
        janela.update()
        try:
            with patch("tkinter.messagebox.showinfo"), patch("tkinter.messagebox.showerror", side_effect=AssertionError):
                janela.experimentar("Comparar Excel, CSV, JSON e SQLite")
                for nome in janela.menu_arquivos.cget("values"):
                    janela.update()
                    teclado._escolher(janela.menu_arquivos, nome)
                    janela.update()
                    self.assertEqual(Path(janela._caminho_atual()).name, nome.split(". ", 1)[1])
                    self.assertEqual(janela.rotulo_tipo_relatorio.get(), "Vendas")
                    self.assertIsNone(janela.dados_limpos)
                    janela.limpar_dados()
                    self.assertEqual(len(janela.dados_limpos), 7)
                    if not nome.endswith(".csv"):
                        teclado._escolher(janela.menu_abas, "Pessoas")
                        self.assertIsNone(janela.dados_limpos)
                        self.assertEqual(janela.rotulo_tipo_relatorio.get(), "Pessoas")
                        janela.limpar_dados()
                        self.assertEqual(len(janela.dados_limpos), 6)
                        teclado._escolher(janela.menu_abas, "Vendas")
                janela.juntar_arquivos_compativeis()
                self.assertEqual(len(janela.dados), 36)
                janela.limpar_dados()
                self.assertEqual(len(janela.dados_limpos), 7)
        finally:
            janela.destroy()
            if janela.pasta_exemplo:
                janela.pasta_exemplo.cleanup()

    def test_identificadores_e_datas(self):
        for nome in ("CPF_valido", "CPF_repetido", "Data_valida", "Tipo de documento", "CPF/CNPJ", "Código do produto"):
            self.assertEqual(motor.sugerir_tipo(nome), "Texto")
        datas = motor.converter_datas(pd.Series(["10:00", "2025", "02/13/2025", "2025/02/01",
                                                  "2025-02-01T00:00:00Z", "01/02/2025"]))
        self.assertTrue(datas.iloc[:3].isna().all())
        self.assertEqual(datas.iloc[3:].dt.strftime("%d/%m/%Y").tolist(), ["01/02/2025"]*3)
        self.assertFalse(motor.validar_cpf("abc31415926590"))
        self.assertEqual(motor.formatar_cpf("abc"), "abc")
        for texto, esperado in [("R$ 1.234",1234), ("1,234.56",1234.56), ("1,23",1.23),
                                ("(3.600,75)",-3600.75), ("1.234",1.234), ("0",0)]:
            self.assertEqual(motor.converter_valor(texto), esperado)
        for texto in ("1.23,45","inF","1e350","1 5","(12","(-10)"):
            self.assertIsNone(motor.converter_valor(texto))
        livro = Workbook()
        livro.active.append(["Código", "Taxa"])
        livro.active.append([7,.02])
        livro.active["A2"].number_format = "00000"
        livro.active["B2"].number_format = "0.00%"
        livro.save(self.pasta / "codigos.xlsx")
        livro.close()
        dados, _ = ler_arquivo(self.pasta / "codigos.xlsx")
        self.assertEqual(dados.iloc[0,0], "00007")
        self.assertTrue(dados.iloc[0,1].endswith("%"))

    def test_rh_conflito(self):
        origem = pd.DataFrame({"matricula": ["A01", "A01", "B02", "B02"],
                               "departamento": ["TI", "T.I.", "RH", "R.H."],
                               "salario": ["R$ 1.234,00", "1234.00", "1000", "2000"],
                               "email": ["a@exemplo.invalid", "A@exemplo.invalid", "errado", "errado"]})
        tipos = {c:motor.sugerir_tipo(c) for c in origem}
        resultado = motor.limpar(origem, tipos, list(origem), dict(REGRAS, revisar_rh=True))
        self.assertEqual(len(resultado.dados), 3)
        self.assertEqual(resultado.dados.salario.tolist(), [1234,1000,2000])
        self.assertTrue(any("Matrícula repetida" in p["problema"] for p in resultado.problemas))
        self.assertEqual(origem.at[0, "departamento"], "TI")

    def test_formula_sem_resultado(self):
        caminho = self.pasta / "sem_calculo.xlsx"
        livro = Workbook()
        livro.active.append(["Valor"])
        livro.active.append(["=100+10"])
        livro.save(caminho)
        livro.close()
        with self.assertRaisesRegex(ValueError, "A2"):
            ler_arquivo(caminho)

    def test_longa_sem_truncar(self):
        arquivo = self.pasta / "longo.xlsx"
        with self.assertRaises(ValueError):
            motor.salvar_excel(arquivo, pd.DataFrame({"Texto":["X"*33000]}), {}, [], {}, [])
        self.assertFalse(arquivo.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
