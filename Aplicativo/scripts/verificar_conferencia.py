"""Compara as seis entradas, os painéis e o Excel com dados fictícios."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import Workbook, load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import cenarios, indicadores, leitura, lotes, motor, perfis
from scripts.gerar_dados_teste import criar_dados_pessoas, criar_juros, criar_propostas
from scripts.gerar_exemplos_importacao import gerar_textos
from scripts.verificar_fidelidade import REGRAS


def gravar_seis(pasta, dados):
    """Grava a mesma tabela, incluindo acentos e zeros à esquerda."""
    for ext in ("xlsx", "csv", "json", "sqlite3", "txt", "tsv"):
        arquivo = pasta / f"origem.{ext}"
        if ext == "xlsx":
            dados.to_excel(arquivo, index=False, engine="openpyxl")
        elif ext == "json":
            dados.to_json(arquivo, orient="records", force_ascii=False)
        elif ext == "sqlite3":
            with closing(sqlite3.connect(arquivo)) as banco:
                dados.to_sql("Dados", banco, index=False)
        else:
            dados.to_csv(arquivo, sep={"csv": ";", "tsv": "\t", "txt": "|"}[ext], index=False,
                         encoding="latin-1" if ext == "txt" else "utf-8")
        yield arquivo


class Conferencia(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def comparar(self, dados, modelo, cartoes):
        base = None
        for arquivo in gravar_seis(self.pasta, dados):
            with self.subTest(formato=arquivo.suffix, modelo=modelo):
                original = arquivo.read_bytes()
                quadro, _ = leitura.ler_arquivo(arquivo)
                self.assertEqual(cenarios.detectar(quadro.columns), modelo)
                tipos = {c: motor.sugerir_tipo(c) for c in quadro}
                r = motor.limpar(quadro, tipos, list(quadro), REGRAS)
                painel = indicadores.analisar(r.dados, modelo)
                for nome, esperado in cartoes.items():
                    self.assertEqual(dict(painel["cartoes"])[nome], esperado)
                destino = self.pasta / (arquivo.name + "_limpo.xlsx")
                motor.salvar_excel(destino, r.dados, r.resumo, r.problemas, tipos, [arquivo.name])
                livro = load_workbook(destino)
                try:
                    registros = list(livro["Dados limpos"].values)
                    self.assertEqual(len(registros), painel["linhas"] + 1)
                    if base is None:
                        base = registros
                    self.assertEqual(registros, base)
                finally:
                    livro.close()
                # O painel deve calcular os mesmos cartões se reabrirmos o novo Excel.
                lidos, _ = leitura.ler_arquivo(destino, "Dados limpos")
                self.assertEqual(indicadores.analisar(lidos, modelo)["cartoes"], painel["cartoes"])
                self.assertEqual(original, arquivo.read_bytes())

    def test_vendas(self):
        dados = pd.DataFrame({"ID venda": ["001", "002"], "Produto": ["Lápis", "Café"],
                              "Qtde": ["3", "4"], "Valor unitário": ["2,50", "3,00"]})
        self.comparar(dados, "Vendas", {"Faturamento": "R$ 19,50", "Ticket médio": "R$ 9,75", "Vendas": "2"})

    def test_ticket(self):
        dados = pd.DataFrame({"ID venda": ["001", "002"], "Total": ["1,00", "1,39"]})
        self.comparar(dados, "Vendas", {"Faturamento": "R$ 2,39", "Ticket médio": "R$ 1,20"})
        sem_id = dados.copy()
        sem_id.loc[1, "ID venda"] = ""
        self.assertIn("sem ID", " ".join(indicadores.analisar(sem_id, "Vendas")["avisos"]))

    def test_pessoas(self):
        self.comparar(criar_dados_pessoas(), "Pessoas",
                      {"Cadastros": "6", "CPF válido": "4", "CPF inválido": "2", "CPF repetido": "2"})

    def test_juros(self):
        self.comparar(criar_juros().head(2), "Financeiro", {"Juros": "R$ 121,21", "Montante": "R$ 2.121,21"})

    def test_fornecedor(self):
        self.comparar(criar_propostas().head(1), "Financeiro", {"Diferença": "R$ 200,00", "Variação": "20%"})

    def test_codigos(self):
        caminho = self.pasta / "codigos.xlsx"
        livro = Workbook()
        aba = livro.active
        aba.append(["CNPJ", "CEP", "Código", "Data e hora"])
        aba.append([123456780001, 1234567, 7, "01/12/2025 13:50"])
        aba["A2"].number_format = r'00"."000"."000"/"0000"-"00'
        aba["B2"].number_format = r"00000\-000"
        aba["C2"].number_format = "00000"
        livro.save(caminho)
        livro.close()
        dados, _ = leitura.ler_arquivo(caminho)
        self.assertEqual(dados.iloc[0].tolist(), ["00123456780001", "01234567", "00007", "01/12/2025 13:50"])
        self.assertEqual(motor.sugerir_tipo("Data e hora"), "Texto")

    def test_precisao(self):
        for numero in ("9007199254740993", "125000000000089,03", "1e-350"):
            quadro = pd.DataFrame({"Valor": [numero]})
            with self.assertRaisesRegex(ValueError, "Texto"):
                motor.limpar(quadro, {"Valor": "Valor"}, ["Valor"], REGRAS)
            r = motor.limpar(quadro, {"Valor": "Texto"}, ["Valor"], REGRAS)
            self.assertEqual(r.dados.iloc[0, 0], numero)

    def test_falha_preserva_copia(self):
        destino = self.pasta / "copia.xlsx"
        destino.write_bytes(b"copia anterior")
        real = motor.verificar_excel

        def adulterar(arquivo, *args):
            livro = load_workbook(arquivo)
            livro["Dados limpos"]["A2"] = "1"
            livro.save(arquivo)
            livro.close()
            real(arquivo, *args)

        with patch.object(motor, "verificar_excel", adulterar), self.assertRaisesRegex(ValueError, "A2"):
            motor.salvar_excel(destino, pd.DataFrame({"ID": ["001"]}), {}, [], {}, [], substituir=True)
        self.assertEqual(destino.read_bytes(), b"copia anterior")

    def test_lote_e_linha(self):
        fonte = self.pasta / "entrada"
        fonte.mkdir()
        (fonte / "loja.txt").write_text('ID|Obs|Total\n001|"a\nb"|2,00\n002|erro|X\n', encoding="utf-8")
        (fonte / "incerto.txt").write_text('ID;Obs|Total\n001;A|2,00\n', encoding="utf-8")
        perfil = perfis.criar_perfil("Loja", {"ID": "Texto", "Total": "Valor"},
                                     ["ID", "Total"], REGRAS, "Vendas")
        itens = lotes.inspecionar(fonte, perfil)
        self.assertEqual([i["estado"] for i in itens], ["Erro", "Pronto"])
        self.assertIn("ambíguo", itens[0]["motivo"])
        itens[1]["confirmado"] = True
        saida = lotes.executar(itens, perfil, self.pasta / "saida", motor.processar)
        self.assertEqual(saida[1]["estado"], "Concluído", saida[1]["motivo"])
        livro = load_workbook(saida[1]["saida"])
        try:
            self.assertEqual(livro["Linhas com problema"]["B2"].value, 4)
            self.assertEqual(livro["Dados limpos"]["B2"].value, "a\nb")
        finally:
            livro.close()

    def test_janela(self):
        import app
        from scripts import teclado
        janela = app.AplicativoPlanilhas()
        janela.attributes("-alpha", 0.0)
        self.addCleanup(janela.destroy)
        janela.update()
        arquivos = gerar_textos(self.pasta)
        ambiguo = self.pasta / "ambiguo.txt"
        ambiguo.write_text("ID|Valor;Grupo\n01|50;B\n", encoding="utf-8")
        with patch("tkinter.messagebox.showinfo"), patch("tkinter.messagebox.showerror") as aviso:
            janela._receber_arquivos(arquivos + [ambiguo])
            for nome in janela.menu_arquivos.cget("values")[:2]:
                teclado._escolher(janela.menu_arquivos, nome)
                janela.update()
                self.assertEqual(len(janela.dados), 4)
                self.assertEqual(janela.legenda_abas.cget("text"), "Separador")
                janela.limpar_dados()
                self.assertEqual(len(janela.dados_limpos), 2)
                self.assertEqual(janela.dados_limpos.iloc[0, 0], "001")
            aviso.assert_not_called()
            nomes = janela.menu_arquivos.cget("values")
            teclado._escolher(janela.menu_arquivos, nomes[2])
            self.assertIsNone(janela.dados)
            self.assertIsNone(janela.dados_limpos)
            self.assertIn("Valor;Grupo", aviso.call_args.args[1])
            teclado._escolher(janela.menu_abas, "Barra vertical (|)")
            self.assertEqual(janela.dados.iloc[0].tolist(), ["01", "50;B"])
            teclado._escolher(janela.menu_arquivos, nomes[0])
            teclado._escolher(janela.menu_arquivos, nomes[2])
            self.assertEqual(janela.dados.iloc[0].tolist(), ["01", "50;B"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
