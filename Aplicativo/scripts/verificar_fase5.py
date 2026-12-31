"""Testes isolados, com dados inventados e respostas simuladas do GitHub."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from io import BytesIO
from zipfile import ZipFile
import hashlib
import json
import sys
import unittest
import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import (diario, inclusao, perfis, monitor, indicadores, motor, assistente, atualizar,
                     versao, personalizar, relatorio_html, relatorio_pdf, visual)


class Teste(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(perfis, "PASTA_PERFIS", self.pasta / "perfis"))
        self.enterContext(patch.object(atualizar, "RAIZ", self.pasta / "edicoes"))
        self.df = pd.DataFrame({"ID":["01","02","03"],"Total":["10,00","20,00",""]})
        self.tipos = {"ID":"Texto", "Total":"Valor"}
        self.perfil = perfis.criar_perfil("Loja", self.tipos, list(self.df), {"converter_valores":True}, "Vendas")

    def test_comparar(self):
        x = pd.DataFrame({"ID":["03","04","02"],"Total":["","4","5"],"Grupo":["","",""]})
        t, d = diario.comparar(self.df, x, "ID")
        self.assertEqual(list(t.values()), [1,1,1,1])
        self.assertIn(("Alterado","02","Total","20,00","5"), d)
        self.assertIn(("Coluna nova","","Grupo","",""), d)
        for chave in ("01"," "):
            with self.assertRaises(ValueError):
                diario.comparar(self.df,self.df.assign(ID=["01","02",chave]),"ID")

    def test_excel_comparacao(self):
        arq = self.pasta/"Comparacao.xlsx"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(arq)), patch("tkinter.messagebox.showinfo"):
            diario.exportar(None,"ID",{"Alterados":1},[("Alterado","01","Total","=1+1","3")])
        planilha = load_workbook(arq)
        self.assertEqual(planilha.active["D2"].data_type, "s")
        self.assertEqual(planilha.active["B2"].value, "01")
        planilha.close()

    def test_favorito(self):
        perfis.salvar_perfil(self.perfil)
        diario.favoritos("Loja")
        self.assertEqual(diario.favoritos(), ["Loja"])
        self.assertEqual(len(perfis.listar_perfis()), 1)
        self.assertEqual(diario.favoritos("Loja"), [])

    def test_privacidade(self):
        df, mapa = inclusao.preparar(self.df, inclusao.CAMPOS)
        self.assertEqual(len(mapa), 3)
        self.assertTrue((df["Cor ou raça"] == "").all())
        df.loc[0, "Nome social"] = "de Teste"
        df.loc[0, "Pronomes"] = "elu/delu"
        df.loc[1, "Cor ou raça"] = "Negra"
        copia, _ = inclusao.preparar(df, inclusao.CAMPOS)
        limpo = motor.limpar(copia, {c:"Nome" for c in copia}, list(copia), {"padronizar_nomes":True})
        pd.testing.assert_frame_equal(df, limpo.dados)
        self.assertFalse(inclusao.existentes(self.df))
        self.assertTrue(inclusao.identificar("Raça/Cor"))
        self.assertFalse(inclusao.identificar("Cor do produto"))

    def test_contraste(self):
        def brilho(cor):
            rgb = [int(cor[i:i+2],16)/255 for i in [1,3,5]]
            return sum(peso*(c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4)
                       for c,peso in zip(rgb,[.2126,.7152,.0722]))
        for nome, cores in visual.PALETAS.items():
            if nome.startswith("Daltonismo"):
                for i,j in [(4,1),(5,1),(6,1),(7,1),(8,1),(9,1),(10,6),(16,15),(7,12)]:
                    baixo,alto = sorted((brilho(cores[i]),brilho(cores[j])))
                    self.assertGreaterEqual((alto+.05)/(baixo+.05), 4.5, (nome,i,j))

    def test_monitor(self):
        entrada, saida = self.pasta/"entrada",self.pasta/"saida"
        entrada.mkdir()
        saida.mkdir()
        self.df.to_csv(entrada/"antigo.csv",sep=";",index=False)
        m = monitor.Observador(entrada,saida,self.perfil)
        arquivo = entrada/"novo.csv"
        self.df.to_csv(arquivo,sep=";",index=False)
        antes = arquivo.read_bytes()
        self.df.assign(Extra="pular").to_csv(entrada/"rever.csv",index=False,sep=";")
        self.df.assign(Pronomes="").to_csv(entrada/"rh.csv",index=False,sep=";")
        m.verificar()
        self.assertFalse(list(saida.iterdir()))
        m.verificar()
        m.verificar()
        self.assertEqual(len(list(saida.rglob("*_limpo.xlsx"))),1)
        self.assertEqual(arquivo.read_bytes(),antes)
        m.parar.set()
        self.df.to_csv(entrada/"parado.csv",index=False)
        m.verificar()
        m.verificar()
        self.assertEqual(len(list(saida.rglob("*_limpo.xlsx"))),1)

    def test_assistente(self):
        def resposta(q):
            return assistente.responder(self.df,self.tipos,q,"Vendas")
        self.assertIn("3 linhas",resposta("Quantas linhas?"))
        self.assertIn("R$ 15,00",resposta("Qual é a média de Total?"))
        self.assertIn("R$ 30,00",resposta("Soma de Total"))
        self.assertIn("1 campo vazio",resposta("Vazios em Total"))
        self.assertIn("medida",resposta("maior de ID"))
        self.assertIn("nome exato",resposta("soma de custo"))
        self.assertIn("Posso",resposta("apague minhas linhas"))

    def test_painel(self):
        base = indicadores.analisar(self.df,"Vendas",tipos=self.tipos)
        p = personalizar.aplicar(base,dict(paleta="Azul e âmbar", ocultos={"Ticket médio"}))
        self.assertIn("Ticket médio",dict(base["cartoes"]))
        self.assertNotIn("Ticket médio",dict(p["cartoes"]))
        pagina = relatorio_html.salvar_html(self.pasta/"p.html",p).read_text(encoding="utf8")
        self.assertIn("#8DD1FF",pagina)
        self.assertNotIn("Ticket médio",pagina)
        pdf = relatorio_pdf.salvar(self.pasta/"p.pdf",p)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        with self.assertRaises(FileExistsError):
            relatorio_pdf.salvar(pdf,p)

    def pacote(self, extra=None):
        nova = "90.0.0"
        buf = BytesIO()
        with ZipFile(buf,"w") as zipado:
            zipado.writestr(versao.MANIFESTO,json.dumps(dict(produto=versao.PRODUTO,versao=nova,sistema=versao.SISTEMA)))
            zipado.writestr(versao.PRODUTO+".exe",b"teste ficticio")
            if extra:
                zipado.writestr(extra,"x")
        dados = buf.getvalue()
        nome = f"Task-automation-project-{nova}-Windows-x64.zip"
        url = f"https://github.com/{atualizar.REPO}/releases/download/v{nova}/{nome}"
        item = dict(name=nome,browser_download_url=url,size=len(dados),digest="sha256:"+hashlib.sha256(dados).hexdigest())
        info = dict(tag_name="v"+nova,assets=[item])
        return dados,info

    def test_atualizacao(self):
        dados,info = self.pacote()
        self.assertFalse(atualizar.automatico())
        atualizar.configurar(True)
        self.assertTrue(atualizar.automatico())
        atualizar.configurar(False)
        with patch.object(atualizar,"obter",side_effect=[BytesIO(json.dumps(info).encode()),BytesIO(dados)]):
            self.assertIn("instalada",atualizar.buscar())
        self.assertTrue((atualizar.RAIZ/"90.0.0"/versao.MANIFESTO).exists())
        self.assertIsNone(atualizar.verificar(dict(info,prerelease=True)))

    def test_recusar_atualizacao(self):
        for extra in (None,"../fora.txt","C:/teste","x/CON.txt"):
            dados,info = self.pacote(extra)
            if not extra:
                dados = b"!" + dados[1:]
            with patch.object(atualizar,"obter",side_effect=[BytesIO(json.dumps(info).encode()),BytesIO(dados)]):
                with self.assertRaises(ValueError):
                    atualizar.buscar()
            self.assertFalse((atualizar.RAIZ/"90.0.0").exists())
        info["assets"][0]["browser_download_url"] = "https://example.org/zip"
        with self.assertRaises(ValueError):
            atualizar.verificar(info)


if __name__ == "__main__":
    unittest.main(verbosity=2)
