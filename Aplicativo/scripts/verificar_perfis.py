"""No VS Code, execute este arquivo Python. Todos os perfis aqui são temporários."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import perfis


class TestePerfis(unittest.TestCase):
    def setUp(self):
        # Um diretório novo a cada teste mantém os perfis do usuário intactos.
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)
        self.perfil = perfis.criar_perfil(
            "Vendas da loja", {"Total": "Valor", "Cidade": "Cidade", "Código": "Texto"},
            ["Total", "Cidade"], {"converter_valores": True}, "Vendas", "Vendas mensais",
        )

    def test_salvar_e_reabrir_sem_conteudo_da_planilha(self):
        caminho = perfis.salvar_perfil(self.perfil, self.pasta)
        texto = caminho.read_text(encoding="utf-8")
        self.assertEqual(caminho.parent, self.pasta)
        self.assertNotIn(str(self.pasta), texto)
        obj = json.loads(texto)
        self.assertEqual(set(obj), {"versao", "nome", "tipos", "selecionadas", "regras", "modelo", "aba"})
        self.assertTrue(obj["regras"]["converter_valores"])
        self.assertFalse(obj["regras"]["tratar_cpf"])
        self.assertEqual(perfis.listar_perfis(self.pasta), [self.perfil])
        with self.assertRaises(ValueError):
            perfis.salvar_perfil(dict(self.perfil, clientes=["Cliente fictício"]), self.pasta)
        with self.assertRaises(FileExistsError):
            perfis.salvar_perfil(dict(self.perfil, nome="VENDAS DA LOJA", modelo="Pessoas"), self.pasta)
        self.assertEqual(caminho.read_text(encoding="utf-8"), texto)

    def test_perfil_corrompido_nao_afeta_os_demais(self):
        self.assertEqual(perfis.listar_perfis(self.pasta), [])
        perfis.salvar_perfil(self.perfil, self.pasta)
        (self.pasta / "incompleto.json").write_text("{", encoding="utf-8")
        (self.pasta / "outra_versao.json").write_text(
            json.dumps(dict(self.perfil, versao=999)), encoding="utf-8"
        )
        avisos = []
        self.assertEqual(perfis.listar_perfis(self.pasta, avisos), [self.perfil])
        self.assertEqual(len(avisos), 2)

    def test_rejeitar_configuracoes_invalidas(self):
        for alteracao in (
            {"nome": " "}, {"nome": "../pasta"}, {"nome": "123.456.789-00"},
            {"modelo": "Desconhecido"}, {"tipos": {"Total": "Tipo inexistente"}},
            {"aba": "arquivo.xlsx"}, {"selecionadas": []}, {"selecionadas": ["Inexistente"]},
            {"regras": {"converter_valores": "False"}}, {"regras": {"texto_livre": True}},
        ):
            with self.subTest(alteracao=alteracao), self.assertRaises(ValueError):
                perfis.salvar_perfil(dict(self.perfil, **alteracao), self.pasta)
        self.assertEqual(list(self.pasta.iterdir()), [])

    def test_aplicar_so_na_copia_mantendo_extras(self):
        entrada = pd.DataFrame({"Cidade": [" Cidade A "], "Preço final": ["12,90"], "Obs": ["Exemplo"]})
        antes = entrada.copy()
        mapa = perfis.sugerir_mapa(self.perfil, list(entrada.columns))
        self.assertEqual(mapa, {"Total": "Preço final", "Cidade": "Cidade", "Código": ""})
        saida = perfis.aplicar_mapa(entrada, self.perfil, mapa)
        self.assertEqual(list(saida.columns), ["Cidade", "Total", "Obs"])
        self.assertEqual(saida.iloc[0].tolist(), [" Cidade A ", "12,90", "Exemplo"])
        saida.at[0, "Total"] = "100,00"
        pd.testing.assert_frame_equal(entrada, antes)

    def test_priorizar_exatas_e_normalizadas(self):
        colunas = ["Preço final", "Total", " Município ", " CÓDIGO "]
        mapa = perfis.sugerir_mapa(self.perfil, colunas)
        self.assertEqual(mapa, {"Total": "Total", "Cidade": " Município ", "Código": " CÓDIGO "})
        self.assertEqual(perfis.sugerir_mapa(self.perfil, ["preco_FINAL"])["Total"], "preco_FINAL")
        inverso = perfis.criar_perfil("Outra loja", {"Preço final": "Valor"}, ["Preço final"], {}, "Vendas")
        self.assertEqual(perfis.sugerir_mapa(inverso, ["Total"]), {"Preço final": "Total"})

    def test_nao_escolher_quando_ha_duvida(self):
        for recebidas in (["Preço final", "Valor final"], ["Total", "Total"],
                          ["Total", "Total.1"], ["Preço unitário"], ["Valor"], []):
            with self.subTest(colunas=recebidas):
                mapa = perfis.sugerir_mapa(self.perfil, recebidas)
                self.assertEqual(mapa["Total"], "")
        dois = perfis.criar_perfil(
            "Outra loja", {"Total": "Valor", "Valor final": "Valor"},
            ["Total", "Valor final"], {}, "Vendas",
        )
        self.assertEqual(perfis.sugerir_mapa(dois, ["Preço final"]), {"Total": "", "Valor final": ""})

    def test_mapa_manual_e_colisoes(self):
        colunas = ["Cidade", "Saldo", "Total"]
        for mapa in (
            {"Cidade": "Cidade"},  # Faltou uma coluna marcada.
            {"Total": "Saldo", "Cidade": "Saldo"},  # Uma origem em dois campos.
            {"Total": "Saldo", "Cidade": "Cidade"},  # A extra Total seria ocultada.
            {"Total": "Não existe", "Cidade": "Cidade"},
        ):
            with self.subTest(mapa=mapa), self.assertRaises(ValueError):
                perfis.validar_mapa(self.perfil, colunas, mapa)
        # Sem a extra Total, o usuário pode indicar Saldo de forma explícita.
        perfis.validar_mapa(self.perfil, ["Cidade", "Saldo"], {"Total": "Saldo", "Cidade": "Cidade"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
