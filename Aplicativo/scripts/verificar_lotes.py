"""Execute com o Python do projeto. Os exemplos só existem na pasta temporária."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import lotes
from scripts.perfis import criar_perfil


def processar_exemplo(dados, perfil, origem, destino):
    """Simula o gravador do programa sem abrir a janela ou ler arquivos pessoais."""
    dados.to_excel(destino, index=False)
    return {"linhas": len(dados), "ocorrencias": 1}


class TesteLotes(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.entrada = self.raiz / "Entrada"
        self.entrada.mkdir()
        self.destino = self.raiz / "Saida"
        self.perfil = criar_perfil("Loja fictícia", {"ID": "Texto", "Total": "Valor"},
                                   ["ID", "Total"], {"converter_valores": True}, "Vendas")

    def arquivo(self, nome, texto="ID;Total\n001;12,34\n", codificacao="utf-8"):
        caminho = self.entrada / nome
        caminho.write_text(texto, encoding=codificacao)
        return caminho

    def test_conferencia_e_confirmacao(self):
        dados = "ID;Preço final;Extra\n" + "001;5,00;item fictício\n" * 7
        origem = self.arquivo("Janeiro.csv", dados, "latin-1")
        self.arquivo("Fevereiro.csv", "ID,Total\n002,20\n")
        self.arquivo("Marco.csv", "ID;Valor A;Valor B\n002;3;4\n")
        self.arquivo("~$Aberto.xlsx")
        self.arquivo("Notas.md")
        self.arquivo("Corrompido.xlsx")
        (self.entrada / "Subpasta").mkdir()
        self.arquivo("Subpasta/Oculto.csv")
        progresso = []
        entradas = lotes.inspecionar(self.entrada, self.perfil,
                                     lambda i, total: progresso.append((i, total)))
        itens = {e["caminho"].name: e for e in entradas}
        self.assertEqual(len(entradas), 6)
        self.assertEqual(progresso[-1], (6, 6))
        self.assertEqual(itens["Janeiro.csv"]["estado"], "Revisar")
        self.assertEqual(itens["Janeiro.csv"]["mapa"]["Total"], "Preço final")
        self.assertEqual(len(itens["Janeiro.csv"]["amostra"]), 5)
        self.assertEqual(itens["Fevereiro.csv"]["estado"], "Pronto")
        self.assertEqual(itens["Marco.csv"]["estado"], "Revisar")
        self.assertEqual(itens["~$Aberto.xlsx"]["estado"], "Ignorado")
        self.assertEqual(itens["Notas.md"]["estado"], "Ignorado")
        self.assertEqual(itens["Corrompido.xlsx"]["estado"], "Erro")
        simulador = Mock(side_effect=processar_exemplo)
        lotes.executar(entradas, self.perfil, self.destino, simulador)
        simulador.assert_not_called()
        self.assertFalse(self.destino.exists())

        # A correção manual vale somente para o grupo conferido na tela.
        itens["Janeiro.csv"]["confirmado"] = True
        itens["Marco.csv"]["mapa"]["Total"] = "Valor B"
        itens["Marco.csv"]["confirmado"] = True
        result = lotes.executar(entradas, self.perfil, self.destino, simulador)
        self.assertEqual(simulador.call_count, 2)
        saidas = {r["caminho"].name: r for r in result}
        self.assertEqual(saidas["Fevereiro.csv"]["estado"], "Ignorado")
        self.assertEqual(saidas["Janeiro.csv"]["linhas"], 7)
        self.assertEqual(saidas["Janeiro.csv"]["ocorrencias"], 1)
        janeiro = pd.read_excel(saidas["Janeiro.csv"]["saida"], dtype=str)
        self.assertEqual(list(janeiro.columns), ["ID", "Total", "Extra"])
        self.assertEqual(janeiro.iloc[0]["ID"], "001")
        marco = pd.read_excel(saidas["Marco.csv"]["saida"], dtype=str)
        self.assertEqual(list(marco.columns), ["ID", "Valor A", "Total"])
        self.assertEqual(marco.iloc[0]["Total"], "4")
        self.assertEqual(origem.read_text(encoding="latin-1"), dados)
        resumo = pd.read_excel(result[0]["resumo"])
        self.assertEqual(len(resumo), 6)
        self.assertNotIn("item fictício", resumo.to_string())
        self.assertNotIn(str(self.entrada), resumo.to_string())
        totais = pd.read_excel(result[0]["resumo"], sheet_name="Visão geral", index_col=0)
        self.assertEqual(totais.at["Arquivos na prévia", "Quantidade"], 6)
        self.assertEqual(totais.at["Concluídos", "Quantidade"], 2)
        self.assertEqual(totais.at["Linhas exportadas", "Quantidade"], 8)
        self.assertEqual(totais.at["Ocorrências", "Quantidade"], 2)

    def test_aba_e_conflitos(self):
        self.perfil["aba"] = "Vendas"
        self.arquivo("Mes.csv")
        with pd.ExcelWriter(self.entrada / "Mes.xlsx", engine="openpyxl") as livro:
            pd.DataFrame({"Outra": [0]}).to_excel(livro, sheet_name="Resumo", index=False)
            pd.DataFrame({"ID": ["010"], "Total": [11]}).to_excel(livro, sheet_name="Vendas", index=False)
        pd.DataFrame({"ID": ["000"]}).to_excel(self.entrada / "SemAba.xlsx", index=False)
        entradas = lotes.inspecionar(self.entrada, self.perfil)
        self.assertEqual([i["estado"] for i in entradas], ["Pronto", "Pronto", "Erro"])
        for item in entradas:
            item["confirmado"] = True
        a, b, erro = lotes.executar(entradas, self.perfil, self.entrada, processar_exemplo)
        self.assertEqual(erro["estado"], "Erro")
        self.assertNotEqual(a["saida"], b["saida"])
        self.assertTrue(a["saida"].exists() and b["saida"].exists())
        novo = lotes.executar(entradas, self.perfil, self.entrada, processar_exemplo)
        self.assertNotEqual(novo[0]["saida"].parent, a["saida"].parent)
        self.assertEqual(len(lotes.inspecionar(self.entrada, self.perfil)), 3)

    def test_mudanca_depois_da_previa_e_cancelamento(self):
        primeiro = self.arquivo("A.csv")
        self.arquivo("B.csv")
        self.arquivo("C.csv")
        encerrar = iter([False, True])
        self.assertEqual(len(lotes.inspecionar(self.entrada, self.perfil,
                                               cancelar=lambda: next(encerrar))), 1)
        entradas = lotes.inspecionar(self.entrada, self.perfil)
        for item in entradas:
            item["confirmado"] = True
        primeiro.write_text("ID;Total\n001;99,99\n", encoding="utf-8")
        simulador = Mock(side_effect=processar_exemplo)
        result = lotes.executar(entradas, self.perfil, self.destino, simulador,
                                 cancelar=lambda: simulador.call_count > 0)
        self.assertEqual([r["estado"] for r in result], ["Erro", "Concluído", "Cancelado"])
        simulador.assert_called_once()

    def test_mapa_invalido_e_falha_isolada(self):
        self.arquivo("=A.csv")
        self.arquivo("B.csv")
        self.arquivo("C.csv")
        self.arquivo("D.csv", "ID;Total;Total\n001;1;2\n")
        entradas = lotes.inspecionar(self.entrada, self.perfil)
        for item in entradas:
            item["confirmado"] = True
        entradas[1]["mapa"]["Total"] = "ID"

        def simular(dados, perfil, origem, destino):
            if origem.name == "C.csv":
                destino.write_text("Parcial", encoding="utf-8")
                raise ValueError("Não publicar valor fictício")
            return processar_exemplo(dados, perfil, origem, destino)

        result = lotes.executar(entradas, self.perfil, self.destino, simular)
        self.assertEqual([r["estado"] for r in result], ["Concluído", "Erro", "Erro", "Erro"])
        self.assertNotIn("valor fictício", result[2]["motivo"])
        self.assertEqual(len(list(result[0]["saida"].parent.iterdir())), 2)
        livro = load_workbook(result[0]["resumo"])
        self.assertEqual(livro.active["A2"].data_type, "s")
        self.assertEqual(livro.active["A2"].value, "=A.csv")
        livro.close()

    def test_serie_sgs_e_utf8(self):
        perfil = criar_perfil("Exemplo SGS", {"Série SGS": "Texto", "data": "Data", "valor": "Valor"},
                               ["Série SGS", "data", "valor"], {}, "Genérico")
        self.arquivo("bcdata.sgs.1234.csv", "data;valor\n01/01/2025;3,25\n")
        item, = lotes.inspecionar(self.entrada, perfil)
        self.assertEqual(item["amostra"].iloc[0]["Série SGS"], "SGS 1234")
        item["confirmado"] = True
        r, = lotes.executar([item], perfil, self.destino, processar_exemplo)
        self.assertEqual(r["estado"], "Concluído")
        bloco = "A;B\n" + "x" * (8191 - len("A;B\n")) + "ã;2\n"
        arquivo = self.arquivo("Borda.csv", bloco)
        self.assertEqual(lotes.detectar_csv(arquivo), (";", "utf-8-sig"))


def verificar():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TesteLotes)
    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    if not resultado.wasSuccessful():
        raise AssertionError("Confira os testes de pasta.")


if __name__ == "__main__":
    verificar()
