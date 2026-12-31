"""Testes independentes, com preços, datas e taxas inteiramente fictícios."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import pandas as pd
from openpyxl import Workbook
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import gerar_dados_teste as exemplos
from scripts.cenarios import detectar
from scripts.indicadores import analisar
from scripts.leitura import ler_arquivo
from scripts.relatorio_html import salvar_html


def painel(dados, **filtros):
    assert detectar(dados.columns) == "Financeiro"
    return analisar(dados, "Financeiro", **filtros)


class Cenarios(unittest.TestCase):
    def test_compra_parcelada(self):
        dados = exemplos.criar_propostas()
        original = dados.copy(deep=True)
        p = painel(dados)
        self.assertEqual(p["detalhe"]["linhas"][0][1:5], ("R$ 1.000,00", "R$ 1.200,00", "R$ 200,00", "20%"))
        self.assertEqual(painel(dados, categoria="Pomar")["linhas"], 2)
        self.assertEqual(painel(dados, periodo="2025-01")["cartoes"][-1][1], "20%")
        pd.testing.assert_frame_equal(dados, original)

    def test_historico(self):
        dados = exemplos.criar_precos()
        p = painel(dados)
        self.assertEqual([l[4] for l in p["detalhe"]["linhas"]], ["15%", "0%", "-10%"])
        p = painel(dados, periodo="2025-01", ate="2025-02")
        self.assertEqual(p["cartoes"][-1][1], "5%")
        self.assertEqual(painel(dados, periodo="2025-01")["series"], [])
        dados.loc[2, "Unidade"] = "kg"
        self.assertEqual(painel(dados)["cartoes"][-1][1], "5%")

    def test_base_zero_data_ambigua(self):
        dados = pd.DataFrame({"Preço anterior":[0, 100], "Preço atual":[5, 75]})
        self.assertEqual(painel(dados)["cartoes"][-1][1], "-25%")
        base = exemplos.criar_precos().head(3)
        base.loc[1, "Data"] = base.loc[2, "Data"]
        self.assertFalse(painel(base)["series"])

    def test_regime(self):
        dados = exemplos.criar_juros()
        self.assertEqual(painel(dados.head(1))["cartoes"][1][1], "R$ 60,00")
        self.assertEqual(painel(dados.iloc[1:2])["cartoes"][1][1], "R$ 61,21")
        dados["Taxa"] = "2"
        self.assertEqual(painel(dados)["cartoes"][1][1], "—")
        self.assertEqual(painel(dados.rename(columns={"Taxa":"Taxa (%)"}).head(1))["cartoes"][1][1], "R$ 60,00")
        self.assertEqual(painel(dados.drop(columns="Regime"))["cartoes"][1][1], "—")

    def test_porcentagem_excel(self):
        with TemporaryDirectory() as pasta:
            f = Path(pasta)/"teste.xlsx"
            livro = Workbook()
            livro.active.append(["Capital", "Taxa", "Períodos", "Regime"])
            livro.active.append([1000, .02, 3, "Simples"])
            livro.active["B2"].number_format = "0.00%"
            livro.save(f)
            livro.close()
            dados, _ = ler_arquivo(f)
            self.assertEqual(painel(dados)["cartoes"][1][1], "R$ 60,00")

    def test_movimentos_e_pessoas(self):
        dados = pd.DataFrame({"Natureza":["Receita","Despesa"],"Valor":[100, 45]})
        self.assertEqual(painel(dados)["cartoes"][2][1], "R$ 55,00")
        rh = pd.DataFrame({"Funcionário":["A", "B"], "Departamento":["Compras", "Vendas"],
                           "Situação":["Ativo", "Inativo"], "Cargo":["Analista","Assistente"]})
        self.assertEqual(detectar(rh.columns), "Pessoas")
        self.assertEqual(analisar(rh, "Pessoas")["cartoes"][1][1], "1")
        self.assertEqual(detectar(["Data", "Valor"]), "Genérico")
        self.assertEqual(detectar(["ID venda", "CPF", "Produto", "Total"]), "Vendas")
        self.assertEqual(detectar(["Série SGS", "Data", "Valor"]), "Genérico")

    def test_html(self):
        with TemporaryDirectory() as pasta:
            for i, base in enumerate((exemplos.criar_precos(), exemplos.criar_propostas(), exemplos.criar_juros(),
                                      exemplos.criar_dados_vendas(), exemplos.criar_dados_pessoas())):
                p = analisar(base, detectar(base.columns))
                arquivo = Path(pasta)/f"exemplo{i}.html"
                salvar_html(arquivo, p)
                html = arquivo.read_text(encoding="utf-8")
                self.assertIn("color-scheme:dark", html)
                self.assertIn("<svg", html)
                self.assertIn("Linhas selecionadas", html)
                for item in ("Resumo da limpeza", "Linhas antes", "Linhas depois", "Linhas removidas", 'class="limpeza"'):
                    self.assertNotIn(item, html)
                self.assertNotIn("<script", html)
                if i < 2:
                    self.assertIn("Comparação de preços", html)
                    self.assertIn("Horizonte", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
