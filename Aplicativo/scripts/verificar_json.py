"""Testes do leitor JSON. Usam somente arquivos fictícios temporários."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.leitor_json import ler, listar_tabelas


class TesteJson(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / "exemplo.json"

    def salvar(self, texto):
        self.arquivo.write_text(texto, encoding="utf-8-sig")

    def test_acentos_decimais_codigos_e_linhas_vazias(self):
        self.salvar('[{"ID":"0007","Cidade":"São Luís","Valor":10.50,"Ativo":false},'
                    '{},{"ID":12345678901234567890,"Cidade":null,"Quantidade":0}]')
        original = self.arquivo.read_bytes()
        self.assertEqual(listar_tabelas(self.arquivo), ["Dados"])
        dados = ler(self.arquivo)
        self.assertEqual(list(dados), ["ID", "Cidade", "Valor", "Ativo", "Quantidade"])
        self.assertEqual(dados.values.tolist(), [
            ["0007", "São Luís", "10.50", "False", ""],
            ["", "", "", "", ""],
            ["12345678901234567890", "", "", "", "0"],
        ])
        self.assertEqual(self.arquivo.read_bytes(), original)

    def test_varias_tabelas_e_metadados(self):
        self.salvar('{"versão":3,"Pessoas":[{"Nome":"Exemplo"}],'
                    '"Vendas":[{"Total":32}],"Metadados":[{"ID":"01"}]}')
        self.assertEqual(listar_tabelas(self.arquivo),
                         ["Pessoas", "Vendas", "Metadados", "Metadados (geral)"])
        self.assertEqual(ler(self.arquivo).at[0, "Nome"], "Exemplo")
        self.assertEqual(ler(self.arquivo, "Vendas").at[0, "Total"], "32")
        self.assertEqual(ler(self.arquivo, "Metadados (geral)").at[0, "versão"], "3")
        with self.assertRaisesRegex(ValueError, "não existe"):
            ler(self.arquivo, "Financeiro")

    def test_objeto_unico(self):
        self.salvar('{"endereço":{"cidade":"Belém"},"Número":"0009"}')
        self.assertEqual(ler(self.arquivo).to_dict("records"),
                         [{"endereço.cidade": "Belém", "Número": "0009"}])

    def test_previa_preserva_colunas_tardias(self):
        self.salvar('{"Vendas":[{"ID":"01"},{"ID":"02","Total":5}]}')
        self.assertEqual(ler(self.arquivo, limite=1).to_dict("records"), [{"ID":"01", "Total":""}])
        self.assertEqual(ler(self.arquivo, limite=0).shape, (0, 2))
        self.assertEqual(ler(self.arquivo).shape, (2, 2))
        with self.assertRaisesRegex(ValueError, "limite"):
            ler(self.arquivo, limite=-1)

    def test_erros_sem_perda_silenciosa(self):
        casos = [
            ("[]", "vazia"), ("{}", "não contém campos"), ("null", "lista de registros"),
            ('{"a":1,"a":2}', "repetida"), ('{" ":null}', "sem nome"),
            ('[{"a":1},42]', "registro 2"), ('[{"itens":[1,2]}]', "lista interna"),
            ('[{"a.b":1},{"a":{"b":2}}]', "Conflito"), ('[{"a":NaN}]', "NaN"),
            ('[{"a":Infinity}]', "infinito"), ('[{"a":1},\n]', "linha 2"),
            (r'{"nome":"A\u0000B"}', "caracteres"), (r'{"\ud800":"a"}', "caracteres"),
        ]
        for texto, mensagem in casos:
            with self.subTest(texto=texto):
                self.salvar(texto)
                with self.assertRaisesRegex(ValueError, mensagem):
                    ler(self.arquivo, limite=1)

    def test_codificacao_invalida(self):
        self.arquivo.write_bytes(b'[{"cidade":"S\xe3o Paulo"}]')
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            ler(self.arquivo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
