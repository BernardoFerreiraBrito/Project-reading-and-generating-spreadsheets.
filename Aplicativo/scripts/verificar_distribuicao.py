"""Testes de versão e de seleção. Só escreve na pasta temporária."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from scripts import area_excel, versao, indicadores, teclado, lotes, perfis
from scripts.verificar_fidelidade import REGRAS


class Testes(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)

    def test_versoes(self):
        for numero, esperado in ((versao.VERSAO, "mesma"), ("0.0.1", "anterior"), ("120.0.0", "mais nova")):
            caminho = self.raiz / (numero + ".zip")
            with ZipFile(caminho, "w") as arquivo:
                arquivo.writestr(versao.PRODUTO + ".exe", b"exemplo sem programa")
                arquivo.writestr(versao.MANIFESTO, json.dumps(dict(produto=versao.PRODUTO,
                                  sistema=versao.SISTEMA, versao=numero)))
            self.assertIn(esperado, versao.comparar(caminho)[1])
        self.assertGreater(versao.numero("0.10.1"), versao.numero("0.9.12"))
        invalido = self.raiz / "codigo.zip"
        with ZipFile(invalido, "w") as arquivo:
            arquivo.writestr("README.md", "teste")
        with self.assertRaises(ValueError):
            versao.comparar(invalido)
        self.assertEqual(versao.pasta_inicial(invalido / "nao_gravavel"), {})

    def test_lote(self):
        area_excel.exemplo(self.raiz)
        perfil = perfis.criar_perfil("Loja", {"Total": "Valor"}, ["Total"], REGRAS, "Vendas")
        item = lotes.inspecionar(self.raiz, perfil)[0]
        self.assertEqual(item["estado"], "Erro")
        self.assertIn("F7", item["motivo"])

    def test_janela(self):
        origem = area_excel.exemplo(self.raiz)
        original = origem.read_bytes()
        tela = app.AplicativoPlanilhas()
        tela.attributes("-alpha", 0.0)
        self.addCleanup(tela.destroy)
        tela.update()
        janelas = []
        abrir = area_excel.abrir

        def registrar(*args):
            janela = abrir(*args)
            janelas.append(janela)
            janela.update()
            return janela

        def usar():
            botao = next(b for b in teclado._ordem(janelas[-1])
                         if isinstance(b, app.ctk.CTkButton) and b.cget("text") == "Usar esta área")
            botao.invoke()
            tela.update()

        with patch.object(area_excel, "abrir", registrar), patch("tkinter.messagebox.showinfo"), \
                patch("tkinter.messagebox.askyesno", return_value=True), \
                patch("tkinter.messagebox.showerror", side_effect=AssertionError):
            tela._receber_arquivos([origem])
            self.assertIsNone(tela.dados)
            usar()
            self.assertEqual(tela.dados.attrs["intervalo"], (3, 5, 1, 4))
            self.assertEqual(tela.origens_linha[0]["linha"], 4)
            tela.limpar_dados()
            painel = indicadores.analisar(tela.dados_limpos, "Vendas")
            self.assertEqual(dict(painel["cartoes"])["Faturamento"], "R$ 19,50")
            self.assertIn("A3:D5", tela.resumo_limpeza["Áreas do Excel"])
            janela = tela.escolher_intervalo()
            menu = next(b for b in teclado._ordem(janela) if isinstance(b, app.ctk.CTkOptionMenu))
            teclado._escolher(menu, menu.cget("values")[1])
            usar()
            self.assertEqual(tela.rotulo_tipo_relatorio.get(), "Pessoas")
            self.assertIsNone(tela.dados_limpos)
            self.assertEqual(tela.origens_linha[0]["linha"], 10)
            self.assertEqual(origem.read_bytes(), original)
            tela.geometry("960x600")
            tela.aplicar_preferencias("Alto contraste", 130, True)
            tela.update()
            for b in (tela.botao_atualizar, tela.botao_ajuda, tela.botao_perfis, tela.botao_intervalo):
                self.assertTrue(b.winfo_viewable())
                self.assertGreater(b.winfo_width(), 55)
            janela = tela.abrir_atualizacoes()
            janela.update()
            janela.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
