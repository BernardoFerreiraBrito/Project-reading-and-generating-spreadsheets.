"""Verifica a escolha de intervalos com arquivos fictícios em pasta temporária."""
from datetime import datetime
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import blocos_excel as blocos, gerar_dados_teste as exemplos


class Blocos(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.caminho = Path(pasta.name) / "teste.xlsx"

    def gravar(self, linhas, formatos=None):
        livro = Workbook()
        aba = livro.active
        aba.title = "Teste"
        for linha in linhas:
            aba.append(linha)
        for endereco, formato in (formatos or {}).items():
            aba[endereco].number_format = formato
        livro.save(self.caminho)
        livro.close()

    def test_exemplos_sem_confirmacao(self):
        for criar in (exemplos.criar_dados_vendas, exemplos.criar_dados_pessoas,
                      exemplos.criar_propostas, exemplos.criar_precos, exemplos.criar_juros):
            with self.subTest(exemplo=criar.__name__):
                quadro = criar()
                quadro.to_excel(self.caminho, sheet_name="Teste", index=False)
                area = (1, len(quadro) + 1, 1, len(quadro.columns))
                self.assertEqual(blocos.inspecionar(self.caminho, "Teste"), ([area], False))

    def test_titulo_coluna_deslocada_total_e_linhas(self):
        self.gravar([["Relatório de março"], [], [None, "Produto", "Valor"],
                     [None, "Lápis", 10], [], [None, "Café", 23],
                     [None, "Total geral", "=SUM(C4:C6)"]])
        original = self.caminho.read_bytes()
        area = (3, 6, 2, 3)
        self.assertEqual(blocos.inspecionar(self.caminho, "Teste"), ([area], True))
        quadro = blocos.ler(self.caminho, "Teste", area)
        self.assertEqual(quadro.attrs["linhas_fisicas"], (4, 5, 6))
        self.assertEqual(quadro["Valor"].tolist(), ["10", "", "23"])
        self.assertEqual(blocos.previa(self.caminho, "Teste", area)[0], ("Produto", "Valor"))
        self.assertEqual(original, self.caminho.read_bytes())

    def test_tabelas_laterais_e_verticais(self):
        self.gravar([["Produto", "Valor", None, "Cidade", "Quantidade"],
                     ["A", 5, None, "Porto", 5], ["B", 7, None, "Lisboa", 4],
                     ["Total", 12, None, "Coimbra", 3], [],
                     ["Nome", "Departamento"], ["Teste", "TI"]])
        self.assertEqual(blocos.sugerir(self.caminho, "Teste"),
                         [(1, 3, 1, 2), (1, 4, 4, 5), (6, 7, 1, 2)])
        self.assertEqual(blocos.ler(self.caminho, "Teste", (1, 4, 4, 5))["Quantidade"].tolist(),
                         ["5", "4", "3"])

    def test_nomes_unicos_e_preservacao(self):
        self.gravar([["ID", "Preço", "preco", None, "Produto"],
                     ["A", 10, 12, "Dado", "Café"]])
        area = (1, 2, 1, 5)
        self.assertEqual(blocos.inspecionar(self.caminho, "Teste"), ([area], True))
        quadro = blocos.ler(self.caminho, "Teste", area)
        self.assertEqual(list(quadro), ["ID", "Preço", "preco (2)", "Coluna D", "Produto"])
        self.assertEqual(quadro.iloc[0].tolist(), ["A", "10", "12", "Dado", "Café"])

    def test_mascaras_e_data(self):
        self.gravar([["Título"], ["CNPJ", "CEP", "ID venda", "Taxa", "Data"],
                     [123456780001, 1234567, 7, .02, datetime(2025, 1, 8)]],
                    {"A3": "00.000.000/0000-00", "B3": "00000-000", "C3": "0000", "D3": "0.00%"})
        quadro = blocos.ler(self.caminho, "Teste", (2, 3, 1, 5))
        self.assertEqual(quadro.iloc[0, :3].tolist(), ["00123456780001", "01234567", "0007"])
        self.assertEqual(float(quadro.iloc[0, 3].removesuffix("%")), 2)
        self.assertTrue(quadro.iloc[0, 4].startswith("2025-01-08"))

    def test_campos_sem_nome_nas_pontas(self):
        for cabecalho in ([None, "Nome", "Valor", None], [None, "Nome", None, None]):
            with self.subTest(cabecalho=cabecalho):
                self.gravar([cabecalho, [1, "Teste", 2, 3]])
                regioes, confirmar = blocos.inspecionar(self.caminho, "Teste")
                self.assertTrue(confirmar)
                self.assertEqual(regioes, [(1, 2, 1, 4)])
                quadro = blocos.ler(self.caminho, "Teste", regioes[0])
                self.assertEqual(quadro.columns[0], "Coluna A")
                self.assertEqual(quadro.columns[-1], "Coluna D")
                self.assertEqual(quadro.iloc[0].tolist(), ["1", "Teste", "2", "3"])

    def test_erros_dentro_e_fora(self):
        self.gravar([["Nome", "Valor", "Outro"], ["A", 1, "#REF!"],
                     ["B", "=1+2"], ["C", "#DIV/0!"]])
        self.assertEqual(blocos.ler(self.caminho, "Teste", (1, 2, 1, 2)).iloc[0, 1], "1")
        for area, endereco in (((1, 3, 1, 2), "B3"), ((1, 2, 1, 3), "C2")):
            with self.assertRaisesRegex(ValueError, endereco):
                blocos.ler(self.caminho, "Teste", area)
        self.gravar([["ID", "Total"], [1, "#DIV/0!"]])
        with self.assertRaisesRegex(ValueError, "B2"):
            blocos.ler(self.caminho, "Teste", (1, 2, 1, 2))

    def test_limites(self):
        self.gravar([["ID", "Valor"]] + [[i, i] for i in range(8)])
        self.assertEqual(len(blocos.previa(self.caminho, "Teste", (1, 9, 1, 2))), 5)
        self.assertTrue(blocos.ler(self.caminho, "Teste", (1, 9, 1, 2), limite=0).empty)
        for area in ((0, 9, 1, 2), (2, 2, 1, 2), (1, 10, 1, 2), (1, 1048577, 1, 2),
                     (1, 9, 0, 2), (1, 9, 2, 1), (1, 9, 1, 16385), (1, 9, 1, False)):
            with self.subTest(area=area), self.assertRaises(ValueError):
                blocos.ler(self.caminho, "Teste", area)
        with self.assertRaises(ValueError):
            blocos.ler(self.caminho, "Não existe", (1, 2, 1, 2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
