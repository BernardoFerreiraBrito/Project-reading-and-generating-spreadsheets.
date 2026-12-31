"""Execute no VS Code. Os testes usam só dados fictícios e armazenamento temporário."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from scripts import acessibilidade, assistente, banco_local, teclado, sql_local, setores
from scripts.cenarios import detectar
from scripts.exemplos_setores import EXEMPLOS
from scripts.indicadores import analisar
from scripts.relatorio_html import salvar_html


class Fase3(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(banco_local,"CAMINHO",self.pasta/"historico.db"))
        self.enterContext(patch.object(acessibilidade,"AJUSTES",self.pasta/"acesso.json"))
        self.enterContext(patch("tkinter.messagebox.showinfo"))
        self.enterContext(patch("tkinter.messagebox.askyesno",return_value=True))
        for nome in ("showerror","showwarning"):
            self.enterContext(patch("tkinter.messagebox."+nome,side_effect=lambda a,b,**_: self.fail(f"{a} {b}")))

    def criar_sqlite(self):
        db = self.pasta/"loja.sqlite"
        with closing(sqlite3.connect(db)) as con:
            dados = pd.concat([EXEMPLOS["Estoque"]()]*5, ignore_index=True)
            dados.to_sql('Itens "A"', con, index=False)
        return db

    def test_estoque(self):
        base = EXEMPLOS["Estoque"]()
        anterior = base.copy()
        anterior["Data do inventário"] = "01/02/2025"
        anterior["Estoque atual"] = 100
        ambos = pd.concat([base,anterior])
        atual = analisar(ambos, "Estoque")
        self.assertEqual(atual["linhas"], 6)
        self.assertEqual(atual["cartoes"][0][1], "55")
        self.assertEqual(analisar(ambos,"Estoque",periodo="2025-02")["cartoes"][0][1],"600")

    def test_indicadores_e_html(self):
        esperados = {
            "Estoque": ["55","2","1","R$ 5.220,00"],
            "Recursos Humanos": ["6","4","3","R$ 5.000,00"],
            "Comercial": ["6","R$ 3.900,00","R$ 7.000,00","66,67%"],
            "Educação": ["6","7,50","4","80%"],
            "Logística": ["6","5","60%","R$ 400,00"],
        }
        for setor, exemplo in EXEMPLOS.items():
            with self.subTest(setor=setor):
                dados = exemplo()
                self.assertEqual(detectar(dados.columns),setor)
                p = analisar(dados,setor)
                self.assertEqual([v for _,v in p["cartoes"]],esperados[setor])
                self.assertEqual(len(p["series"]),4)
                filtrado = analisar(dados,setor,categoria=p["categorias"][0])
                self.assertTrue(0 < filtrado["linhas"] < p["linhas"])
                arquivo = self.pasta/(setor+".html")
                salvar_html(arquivo,p)
                texto = arquivo.read_text("utf8")
                self.assertIn("<svg",texto)
                self.assertNotIn("Resumo da limpeza",texto)
                self.assertNotIn("Linhas removidas",texto)
                for valor in esperados[setor]:
                    self.assertIn(valor,texto)
                self.assertTrue(analisar(pd.DataFrame({"A":[""]}),setor)["avisos"])

    def test_faltas_e_filtros(self):
        log = EXEMPLOS["Logística"]()
        log["Entrega prevista"] = "31/02/2025"
        self.assertEqual(analisar(log,"Logística")["cartoes"][2][1],"—")
        edu = EXEMPLOS["Educação"]().drop(columns="Resultado")
        self.assertEqual(analisar(edu,"Educação")["cartoes"][3][1],"—")
        com = EXEMPLOS["Comercial"]()
        self.assertEqual(analisar(com,"Comercial",categoria="Proposta")["cartoes"][3][1],"—")
        self.assertEqual(detectar(["ID pedido","Total","Produto"]),"Vendas")

    def test_sql(self):
        arquivo = self.criar_sqlite()
        original = arquivo.read_bytes()
        fonte = sql_local.Fonte(arquivo)
        nome = fonte.tabelas()[0]
        self.assertEqual(len(fonte.ler(nome,limite=20)),20)
        self.assertEqual(len(fonte.ler(nome)),30)
        self.assertEqual(len(fonte.ler(nome,"Depósito","Norte")),10)
        self.assertEqual(len(fonte.ler(nome,"Depósito","D'Água")),0)
        with self.assertRaises(ValueError):
            fonte.ler("Tabela desconhecida")
        with self.assertRaises(ValueError):
            fonte.ler(nome,"Coluna perdida","a")
        self.assertEqual(original,arquivo.read_bytes())

    def test_assistente(self):
        dados = pd.DataFrame({"Quando":["01/02/2025","03/03/2025","31/02/2025"],
                              "Recebido":["R$ 1,50","R$ 2,50","R$ 0,00"],
                              "Código":["001","002","003"],"Texto":[" A ","B","C"]})
        original = dados.copy()
        obs, mudancas = assistente.examinar(dados,{}, {})
        self.assertTrue(any("incompatíveis" in o for o in obs))
        self.assertEqual(mudancas["tipo","Quando"][1],"Data")
        self.assertEqual(mudancas["tipo","Recebido"][1],"Valor")
        self.assertNotIn(("tipo","Código"),mudancas)
        self.assertIn(("regra","tirar_espacos"),mudancas)
        pd.testing.assert_frame_equal(dados,original)

    def test_janela(self):
        erros = []
        tela = app.AplicativoPlanilhas()
        tela.report_callback_exception = lambda *a: erros.append(str(a[1]))
        tela.attributes("-alpha",0)
        tela.update()
        def botao(janela, nome):
            janela.update()
            return next(c for c in teclado._ordem(janela) if isinstance(c,app.ctk.CTkButton) and c.cget("text")==nome)
        try:
            self.assertTrue(tela.bind("<F5>") and tela.bind("<F9>"))
            tela.historico.configurar("Manual")
            for nome in EXEMPLOS:
                tela.experimentar(nome)
                self.assertEqual(tela.rotulo_tipo_relatorio.get(),nome)
                tela.limpar_dados()
                p = tela.abrir_painel()
                tela.update()
                self.assertEqual(p.painel["cartoes"],analisar(EXEMPLOS[nome](),nome)["cartoes"])
                p.janela.destroy()
                codigo = tela.historico.salvar(nome)
                tela.historico.abrir(codigo)
                self.assertIn(nome,assistente.interpretar(tela))
                ia = tela.abrir_assistente()
                tela.update()
                ia.destroy()
                self.assertFalse(erros,erros)
            db = self.criar_sqlite()
            sql = tela.abrir_sql()
            sql.update()
            banco = next(c for c in teclado._ordem(sql) if isinstance(c,app.ctk.CTkOptionMenu))
            teclado._escolher(banco, "PostgreSQL")
            sql.update()
            teclado._escolher(banco,"SQLite")
            with patch("tkinter.filedialog.askopenfilename",return_value=str(db)):
                botao(sql,"Escolher arquivo SQLite").invoke()
            botao(sql,"Conferir até 20 linhas").invoke()
            botao(sql,"Importar todas as linhas da seleção").invoke()
            self.assertEqual(len(tela.dados),30)
            self.assertEqual(tela.rotulo_tipo_relatorio.get(),"Estoque")
            teste = self.pasta / "dados.csv"
            teste.write_text("Quando;Código\n04/12/2025;001\n11/05/2025;002\n",encoding="utf8")
            tela._receber_arquivos([teste])
            tela.colunas_escolhidas["Código"].set(False)
            ia = tela.abrir_assistente()
            ia.update()
            item = next(c for c in teclado._ordem(ia) if isinstance(c,app.ctk.CTkCheckBox))
            self.assertFalse(item.get())
            item.toggle()
            botao(ia,"Aplicar opções marcadas").invoke()
            self.assertEqual(tela.tipos_colunas["Quando"],"Data")
            self.assertFalse(tela.colunas_escolhidas["Código"].get())
            self.assertIsNone(tela.dados_limpos)
            self.assertFalse(erros,erros)
        finally:
            tela.destroy()
            if tela.pasta_exemplo:
                tela.pasta_exemplo.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
