"""Exercícios locais com arquivos fictícios. Execute este arquivo pelo VS Code."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import delimitados


class TesteDelimitados(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)

    def arquivo(self, texto, formato="txt", codigo="utf-8"):
        caminho = self.raiz / f"exemplo.{formato}"
        caminho.write_bytes(texto.encode(codigo))
        return caminho

    def test_campos_e_aspas(self):
        for formato, sep in (("tsv", "\t"), ("txt", "|"), ("csv", ";"), ("csv", ",")):
            with self.subTest(formato=formato, separador=sep):
                cabecalho = sep.join(["Código", "Item", "Preço", "Obs"])
                dados = sep.join(["0009", f'"Lápis{sep} azul, ""B"""', '"1.230,00"', ""])
                arquivo = self.arquivo(cabecalho + "\n" + dados, formato, "utf-8-sig")
                antes = arquivo.read_bytes()
                bruto, escolhido, codigo = delimitados.ler(arquivo)
                self.assertEqual((escolhido, codigo), (sep, "utf-8-sig"))
                self.assertEqual(bruto.iloc[0].tolist(), ["Código", "Item", "Preço", "Obs"])
                self.assertEqual(bruto.iloc[1].tolist(), ["0009", f'Lápis{sep} azul, "B"', "1.230,00", ""])
                self.assertEqual(antes, arquivo.read_bytes())

    def test_valores_e_linhas_fisicas(self):
        arquivo = self.arquivo('ID|Obs\n001|"frase\ncontinua"\n\n002|NA\n003|null\n')
        bruto, _, _ = delimitados.ler(arquivo)
        self.assertEqual(bruto.attrs["linhas_fisicas"], (2, 4, 5, 6))
        self.assertEqual(bruto[1].tolist(), ["Obs", "frase\ncontinua", "", "NA", "null"])
        for limite in (0, 1, 2):
            amostra, _, _ = delimitados.ler(arquivo, limite=limite)
            self.assertEqual(len(amostra), limite + 1)
            self.assertEqual(amostra.attrs["linhas_fisicas"], (2, 4)[:limite])

    def test_acento_alem_da_previa(self):
        arquivo = self.arquivo("ID;Nome\n" + "001;Carlos\n"*8000 + "002;João\n", "csv", "latin-1")
        self.assertEqual(delimitados.detectar(arquivo), (";", "latin-1"))
        self.assertEqual(delimitados.ler(arquivo, limite=5)[2], "latin-1")
        self.assertEqual(delimitados.ler(arquivo)[0].iloc[-1, 1], "João")

    def test_coluna_unica_e_virgula_decimal(self):
        arquivo = self.arquivo("Valor\n12,30\n0,08\n", "csv")
        self.assertEqual(delimitados.ler(arquivo)[0][0].tolist(), ["Valor", "12,30", "0,08"])
        arquivo = self.arquivo("ID;Valor\n001;1,99\n002;2,99\n")
        self.assertEqual(delimitados.detectar(arquivo)[0], ";")

    def test_ambiguidade_e_escolha(self):
        arquivo = self.arquivo("ID|Valor;Grupo\n01|50;B\n")
        with self.assertRaises(delimitados.Ambiguo) as erro:
            delimitados.ler(arquivo)
        self.assertEqual(set(erro.exception.opcoes), {";", "|"})
        self.assertEqual(delimitados.ler(arquivo, separador="|")[0].iloc[1].tolist(), ["01", "50;B"])
        self.assertEqual(delimitados.ler(arquivo, separador=";")[0].iloc[1].tolist(), ["01|50", "B"])

    def test_largura_e_aspas_incompletas(self):
        for registro in ("002", "002|3|4", '002|"sem fim'):
            with self.subTest(registro=registro):
                arquivo = self.arquivo('ID|Obs\n001|"a\nb"\n' + registro)
                with self.assertRaisesRegex(ValueError, "linha 4"):
                    delimitados.ler(arquivo)

    def test_binario_ou_texto_sem_tabela(self):
        for texto in ("PK\x03\x04teste", "ID|Nome\n1|a\x00b", "apenas texto\noutra linha"):
            with self.assertRaises(ValueError):
                delimitados.ler(self.arquivo(texto))


if __name__ == "__main__":
    unittest.main(verbosity=2)
