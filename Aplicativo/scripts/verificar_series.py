"""No VS Code, execute este arquivo com o Python do projeto.

Todas as linhas são fictícias e criadas em memória. Não abre arquivos de
usuários, não consulta o Banco Central e não precisa da interface gráfica.
"""
from pathlib import Path
import sys
import unittest

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from scripts.indicadores import analisar


def criar_series(com_status=False):
    """Simula dois CSVs depois que o aplicativo identifica a origem de cada linha."""
    primeira = pd.DataFrame({
        "Série SGS": ["SGS 1001"] * 4,
        "data": ["07/01/2025", "19/01/2025", "10/02/2025", "31/02/2025"],
        "valor": [18.25, 11.0, -2.5, 12.5],
    })
    segunda = pd.DataFrame({
        "Série SGS": ["SGS 2002"] * 4,
        "data": ["07/01/2025", "19/01/2025", "01/03/2025", "15/03/2025"],
        "valor": [18.25, 23.0, 0.0, None],
    })
    dados = pd.concat([primeira, segunda], ignore_index=True)
    if com_status:
        dados["data_valida"] = dados["data"].ne("31/02/2025")
        dados["valor_valido"] = dados["valor"].notna()
    return dados


class TesteSeriesSGS(unittest.TestCase):
    def test_codigo_do_arquivo_e_da_copia(self):
        from scripts.series_sgs import codigo_sgs

        # O número da cópia do Windows não muda o código da série.
        for nome in ("bcdata.sgs.1234.csv", "bcdata.sgs.1234 (1).csv"):
            with self.subTest(arquivo=nome):
                self.assertEqual(codigo_sgs(nome), "SGS 1234")
        for nome in ("vendas_1234.csv", "bcdata.sgs.abc.csv", "bcdata.sgs..csv"):
            with self.subTest(arquivo=nome):
                self.assertIsNone(codigo_sgs(nome))

    def conferir_pontos(self, painel, esperados):
        """Compara os pares completos para detectar perdas, somas e duplicações."""
        self.assertNotIn("Soma dos valores", dict(painel["cartoes"]))
        graficos = painel["series"]
        self.assertEqual(len(graficos), len(esperados))
        for nome, pontos in esperados.items():
            correspondentes = [s for s in graficos if nome in s["titulo"]]
            self.assertEqual(len(correspondentes), 1, nome)
            serie = correspondentes[0]
            self.assertFalse(serie["moeda"])
            self.assertCountEqual(serie["itens"], pontos)

    def test_series_distintas_com_e_sem_status(self):
        # Em 07/01, data e valor coincidem. Mesmo assim são duas observações.
        for com_status in (False, True):
            with self.subTest(com_status=com_status):
                dados = criar_series(com_status)
                original = dados.copy(deep=True)
                painel = analisar(dados, "Genérico")
                self.assertEqual(painel["linhas"], 8)
                self.assertEqual(painel["dimensao"], "Série SGS")
                self.assertCountEqual(painel["categorias"], ["SGS 1001", "SGS 2002"])
                self.assertCountEqual(painel["periodos"], ["2025-01", "2025-02", "2025-03", "Sem data"])
                self.conferir_pontos(painel, {
                    "SGS 1001": [("07/01/2025", 18.25), ("19/01/2025", 11.0),
                                 ("10/02/2025", -2.5), ("Sem data", 12.5)],
                    "SGS 2002": [("07/01/2025", 18.25), ("19/01/2025", 23.0),
                                 ("01/03/2025", 0.0), ("15/03/2025", None)],
                })
                pd.testing.assert_frame_equal(dados, original)

    def test_filtro_por_mes(self):
        dados = criar_series()
        janeiro = analisar(dados, "Genérico", periodo="2025-01")
        self.assertEqual(janeiro["linhas"], 4)
        self.conferir_pontos(janeiro, {
            "SGS 1001": [("07/01/2025", 18.25), ("19/01/2025", 11.0)],
            "SGS 2002": [("07/01/2025", 18.25), ("19/01/2025", 23.0)],
        })
        # Fevereiro pertence só à primeira série e março só à segunda.
        fevereiro = analisar(dados, "Genérico", periodo="2025-02")
        self.assertEqual(fevereiro["linhas"], 1)
        self.conferir_pontos(fevereiro, {"SGS 1001": [("10/02/2025", -2.5)]})
        marco = analisar(dados, "Genérico", periodo="2025-03")
        self.assertEqual(marco["linhas"], 2)
        # Valor zero é diferente de valor ausente.
        self.conferir_pontos(marco, {"SGS 2002": [("01/03/2025", 0.0), ("15/03/2025", None)]})

    def test_filtros_por_serie_e_por_mes(self):
        dados = criar_series(com_status=True)
        uma = analisar(dados, "Genérico", categoria="SGS 2002")
        self.assertEqual(uma["linhas"], 4)
        self.assertEqual(uma["categoria"], "SGS 2002")
        self.conferir_pontos(uma, {
            "SGS 2002": [("07/01/2025", 18.25), ("19/01/2025", 23.0),
                         ("01/03/2025", 0.0), ("15/03/2025", None)],
        })
        sem_data = analisar(dados, "Genérico", periodo="Sem data", categoria="SGS 1001")
        self.assertEqual(sem_data["linhas"], 1)
        self.conferir_pontos(sem_data, {"SGS 1001": [("Sem data", 12.5)]})
        vazio = analisar(dados, "Genérico", periodo="2025-02", categoria="SGS 2002")
        self.assertEqual(vazio["linhas"], 0)
        self.assertFalse(any(s["itens"] for s in vazio["series"]))

    def test_generico_comum_mantem_soma(self):
        # Ter colunas data e valor, por si só, não transforma uma tabela em série SGS.
        dados = pd.DataFrame({"data": ["01/01/2025", "02/01/2025"], "valor": [10.0, 1.5]})
        for categorizar in (False, True):
            with self.subTest(categorizar=categorizar):
                tabela = dados.assign(Categoria=["Cursos", "Livros"]) if categorizar else dados
                painel = analisar(tabela, "Genérico")
                self.assertEqual(painel["linhas"], 2)
                self.assertEqual(dict(painel["cartoes"])["Soma dos valores"], "11,50")
                self.assertNotIn("Série SGS", painel["dimensoes"])
                if categorizar:
                    self.assertEqual(painel["dimensao"], "Categoria")
                    self.assertCountEqual(painel["categorias"], ["Cursos", "Livros"])


def verificar():
    testes = unittest.defaultTestLoader.loadTestsFromTestCase(TesteSeriesSGS)
    resultado = unittest.TextTestRunner(verbosity=2).run(testes)
    if not resultado.wasSuccessful():
        raise AssertionError("Revise as falhas dos testes das séries SGS.")


if __name__ == "__main__":
    verificar()
