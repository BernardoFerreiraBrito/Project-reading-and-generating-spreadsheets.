"""No VS Code, execute este arquivo com o Python do projeto. Só usa dados fictícios.

Os testes criam uma pasta temporária, conferem os arquivos salvos e depois
removem essa pasta. Não é preciso abrir a janela do aplicativo.
"""
from html import escape
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from scripts import gerar_exemplos_paineis as exemplos
from scripts.compartilhar import preparar_copia, salvar_copia
from scripts.indicadores import analisar, formatar
from scripts.relatorio_html import salvar_html


class TesteIndicadores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reaproveita a limpeza do aplicativo com os controles da janela simulados.
        pasta = TemporaryDirectory()
        cls.addClassCleanup(pasta.cleanup)
        cls.raiz = Path(pasta.name)
        cls.bases = {}
        for tipo, criar in (
            ("Vendas", exemplos.criar_dados_vendas),
            ("Pessoas", exemplos.criar_dados_pessoas),
            ("Genérico", exemplos.criar_lancamentos),
        ):
            exemplo = exemplos.LimpezaSemJanela(criar(), f"origem_{tipo}.xlsx")
            exemplo.gerar_excel(cls.raiz / f"trabalho_{tipo}.xlsx")
            cls.bases[tipo] = exemplo.dados_limpos

    def test_vendas(self):
        vendas = self.bases["Vendas"]
        painel = analisar(vendas, "Vendas")
        self.assertEqual(dict(painel["cartoes"]), {
            "Faturamento": "R$ 6.058,60", "Vendas": "7",
            "Ticket médio": "R$ 865,51", "Sem valor": "1",
        })
        self.assertIn("1 venda sem valor", " ".join(painel["avisos"]))
        self.assertIn("R$ 150,00", " ".join(painel["avisos"]))
        self.assertEqual(painel["periodos"], ["2025-01", "2025-02", "2025-03", "Sem data"])
        meses = dict(painel["series"][1]["itens"])
        self.assertAlmostEqual(meses["2025-01"], 3679.70)
        self.assertAlmostEqual(meses["Sem data"], 150)
        self.assertAlmostEqual(sum(meses.values()), 6058.60)
        janeiro = analisar(vendas, "Vendas", "2025-01", "Vendedor", "João Pereira")
        self.assertEqual(janeiro["linhas"], 1)
        self.assertEqual(dict(janeiro["cartoes"])["Faturamento"], "R$ 179,80")
        vazio = analisar(vendas, "Vendas", "2025-02", "Vendedor", "João Pereira")
        self.assertEqual(vazio["linhas"], 0)
        self.assertEqual(dict(vazio["cartoes"])["Ticket médio"], "—")
        self.assertTrue(vazio["avisos"])

    def test_pessoas(self):
        pessoas = self.bases["Pessoas"]
        painel = analisar(pessoas, "Pessoas")
        self.assertEqual(dict(painel["cartoes"]), {
            "Cadastros": "6", "CPF válido": "4", "CPF inválido": "2", "CPF repetido": "2",
        })
        # Um documento válido pode aparecer em dois cadastros diferentes.
        sp = analisar(pessoas, "Pessoas", dimensao="Estado", categoria="SP")
        self.assertEqual(sp["linhas"], 3)
        self.assertEqual(dict(sp["cartoes"])["CPF repetido"], "2")
        self.assertEqual(dict(sp["cartoes"])["CPF válido"], "3")
        self.assertFalse({"CPF", "Nome", "Email"}.intersection(painel["dimensoes"]))

    def test_generico(self):
        dados = self.bases["Genérico"]
        painel = analisar(dados, "Genérico")
        self.assertEqual(dict(painel["cartoes"]), {
            "Total de linhas": "30", "Soma dos valores": "15.848,40",
            "Linhas completas": "83,3%", "A revisar": "5",
        })
        self.assertTrue(all(not serie["moeda"] for serie in painel["series"]))
        sem_mes = analisar(dados, "Genérico", periodo="Sem data")
        self.assertEqual(sem_mes["linhas"], 2)
        self.assertEqual(dict(sem_mes["cartoes"])["Soma dos valores"], "600,10")
        cursos = analisar(dados, "Genérico", dimensao="Categoria", categoria="Cursos")
        self.assertEqual(cursos["linhas"], 6)

    def test_formatos_e_colunas_ausentes(self):
        self.assertEqual(formatar(1250), "1.250")
        self.assertEqual(formatar(1250.5, True), "R$ 1.250,50")
        self.assertEqual(formatar(-12.345), "-12,35")
        self.assertEqual(formatar(None), "—")
        vendas = pd.DataFrame({"Total": ["R$ 1.234,56", "(R$ 34,56)"]})
        painel = analisar(vendas, "Vendas")
        self.assertEqual(dict(painel["cartoes"])["Faturamento"], "R$ 1.200,00")
        for tipo in self.bases:
            for tabela in (pd.DataFrame(), pd.DataFrame({"Observação": ["Texto particular"]})):
                faltam = analisar(tabela, tipo, dimensao="Observação")
                self.assertTrue(faltam["avisos"])
                self.assertFalse(faltam["series"])
                self.assertFalse(faltam["categorias"])
                self.assertNotIn("Texto particular", str(faltam))

    def test_html(self):
        # O nome de um produto também pode conter caracteres usados pelo HTML.
        rotulo = '<b>Chá & "Café"</b>'
        dados = self.bases["Vendas"].copy()
        dados.loc[dados.index[:4], "Produto"] = [
            rotulo, "CPF 001.234.567-89", "origem_reservada.xlsx", "teste@exemplo.invalid",
        ]
        painel = analisar(dados, "Vendas")
        arquivo = self.raiz / "indicadores.html"
        salvar_html(arquivo, painel)
        texto = arquivo.read_text("utf-8")
        self.assertIn(escape(rotulo), texto)
        self.assertNotIn(rotulo, texto)
        self.assertIn("<table", texto)
        self.assertIn("R$ 6.058,60", texto)
        for segredo in ("001.234.567-89", "origem_reservada.xlsx", "Resumo da limpeza",
                        "teste@exemplo.invalid", *dados["CPF cliente"]):
            self.assertNotIn(segredo, texto)
        with self.assertRaises(FileExistsError):
            salvar_html(arquivo, painel)
        self.assertEqual(arquivo.read_text("utf-8"), texto)

    def test_copia_para_compartilhar(self):
        dados = self.bases["Pessoas"].copy()
        dados["Chave"] = dados["CPF"]
        dados["Chave_valido"] = dados["CPF_valido"]
        dados["Arquivo"] = "origem_Pessoas.xlsx"
        dados["Valor_original"] = "valor removido"
        dados["Nota"] = ["00123456789", "001.234.567-89", "origem_privada.csv",
                         "CPF ***.234.567-**", "=1+1", "Texto comum"]
        original = dados.copy(deep=True)
        copia = preparar_copia(dados, {"Chave": "CPF"})
        pd.testing.assert_frame_equal(dados, original)
        self.assertFalse({"Chave", "Chave_valido", "CPF", "CPF_valido", "CPF_repetido",
                          "Arquivo", "Valor_original"}.intersection(copia.columns))
        self.assertEqual(len(copia), 6)
        arquivo = self.raiz / "compartilhar.xlsx"
        salvar_copia(arquivo, copia)
        livro = load_workbook(arquivo, read_only=True)
        try:
            self.assertEqual(livro.sheetnames, ["Dados"])
            aba = livro["Dados"]
            self.assertEqual(aba.max_row, 7)
            self.assertFalse(any(c.data_type == "f" for linha in aba for c in linha))
        finally:
            livro.close()

        # O XLSX também tem arquivos de metadados. Confira todos os XML do pacote.
        with ZipFile(arquivo) as zip_excel:
            texto = "\n".join(zip_excel.read(n).decode("utf-8") for n in zip_excel.namelist()
                              if n.endswith(".xml"))
        self.assertIn("Texto comum", texto)
        for segredo in ("00123456789", "001.234.567-89", "***.234.567-**", "origem_Pessoas.xlsx",
                        "origem_privada.csv", "valor removido", "Linhas com problema", *dados["CPF"]):
            self.assertNotIn(segredo, texto)
        antes = arquivo.read_bytes()
        with self.assertRaises(FileExistsError):
            salvar_copia(arquivo, copia.head(1))
        self.assertEqual(arquivo.read_bytes(), antes)


def verificar():
    """Também permite executar a verificação junto aos outros testes do projeto."""
    testes = unittest.defaultTestLoader.loadTestsFromTestCase(TesteIndicadores)
    resultado = unittest.TextTestRunner(verbosity=2).run(testes)
    if not resultado.wasSuccessful():
        raise AssertionError("Confira as falhas dos indicadores listadas acima.")


if __name__ == "__main__":
    verificar()
