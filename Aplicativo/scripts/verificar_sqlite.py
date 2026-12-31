"""Teste pelo botão Executar do VS Code. Todos os bancos são fictícios e temporários."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.leitor_sqlite import ler, listar_tabelas


class TesteSQLite(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.arquivo = self.raiz / "Estudo de preços #1 100%.sqlite3"
        with closing(sqlite3.connect(self.arquivo)) as banco:
            banco.executescript("""
                CREATE TABLE Vendas (
                    ID INTEGER PRIMARY KEY AUTOINCREMENT, Código TEXT,
                    Referência INTEGER, Total REAL, Observação TEXT
                );
                INSERT INTO Vendas VALUES (1, '00004', 9223372036854775807, 15.9, 'Café');
                INSERT INTO Vendas VALUES (2, '00005', NULL, 0, NULL);
                CREATE TABLE Pessoas ("Nome completo" TEXT);
                CREATE TABLE "Unidade ""A""; filial" (Produto TEXT);
                INSERT INTO "Unidade ""A""; filial" VALUES ('Caderno');
                CREATE VIEW Visao AS SELECT * FROM Vendas;
                CREATE TABLE Fotos (Imagem BLOB);
                INSERT INTO Fotos VALUES (X'FF01');
            """)

    def test_listagem_e_escolha(self):
        self.assertEqual(listar_tabelas(self.arquivo),
                         ["Vendas", "Pessoas", 'Unidade "A"; filial', "Fotos"])
        self.assertEqual(ler(self.arquivo, 'Unidade "A"; filial').iloc[0, 0], "Caderno")
        vazia = ler(self.arquivo, "Pessoas")
        self.assertEqual(vazia.shape, (0, 1))
        self.assertEqual(vazia.columns.tolist(), ["Nome completo"])

    def test_texto_sem_perdas_e_limites(self):
        antes = self.arquivo.read_bytes()
        dados = ler(self.arquivo)
        self.assertEqual(dados.columns.tolist(), ["ID", "Código", "Referência", "Total", "Observação"])
        self.assertEqual(dados.values.tolist(), [
            ["1", "00004", "9223372036854775807", "15.9", "Café"],
            ["2", "00005", "", "0.0", ""],
        ])
        self.assertEqual(ler(self.arquivo, limite=0).shape, (0, 5))
        self.assertTrue(ler(self.arquivo, "Vendas", 1).equals(dados.head(1)))
        self.assertEqual(self.arquivo.read_bytes(), antes)
        for limite in (-1, 1.5, True):
            with self.assertRaisesRegex(ValueError, "limite"):
                ler(self.arquivo, limite=limite)

    def test_apenas_tabelas_disponiveis(self):
        for nome in ("Visao", "sqlite_sequence", "Ausente", "Vendas; SELECT 1"):
            with self.assertRaisesRegex(ValueError, "tabela escolhida"):
                ler(self.arquivo, nome)
        with self.assertRaisesRegex(ValueError, "binários"):
            ler(self.arquivo, "Fotos")
        self.assertEqual(len(ler(self.arquivo)), 2)

    def test_ignorar_virtuais_e_auxiliares(self):
        with closing(sqlite3.connect(self.arquivo)) as banco:
            if not banco.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
                self.skipTest("Biblioteca SQLite sem a extensão opcional FTS5.")
            banco.execute("CREATE VIRTUAL TABLE Pesquisa USING fts5(Produto)")
        self.assertFalse(any(t.startswith("Pesquisa") for t in listar_tabelas(self.arquivo)))

    def test_arquivos_inexistentes_vazios_e_incorretos(self):
        ausente = self.raiz / "ausente.db"
        with self.assertRaisesRegex(ValueError, "não foi encontrado"):
            ler(ausente)
        self.assertFalse(ausente.exists())
        vazio = self.raiz / "vazio.sqlite"
        vazio.touch()
        with self.assertRaisesRegex(ValueError, "Não há tabelas"):
            listar_tabelas(vazio)
        outro = self.raiz / "formato_incorreto.db"
        outro.write_text("Arquivo de texto para o teste.", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "inválido"):
            listar_tabelas(outro)


if __name__ == "__main__":
    unittest.main(verbosity=2)
