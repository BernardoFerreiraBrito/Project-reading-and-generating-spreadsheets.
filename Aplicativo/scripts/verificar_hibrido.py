"""Validação offline da distribuição, das sugestões e da separação entre perfis."""
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import aprendizado as ml, atualizar, modelo_geral as geral, motor, treinar_modelo, versao


class Hibrido(unittest.TestCase):
    def setUp(self):
        pasta=self.enterContext(TemporaryDirectory())
        self.raiz=Path(pasta)
        self.a=self.raiz/"A"/"formatos-v1.bin"
        self.b=self.raiz/"B"/"formatos-v1.bin"
        self.enterContext(patch.object(ml,"MEMORIA",self.a))
        self.enterContext(patch("socket.socket.connect",side_effect=AssertionError("A análise deve funcionar sem rede.")))
        self.addCleanup(geral.obter.cache_clear)
        geral.obter.cache_clear()

    def test_treino_reproduzivel(self):
        with patch.object(ml,"carregar",side_effect=AssertionError("O treino não deve ler preferências.")):
            treinar_modelo.conferir()
        modelo=geral.obter()
        self.assertEqual((modelo.sinteticos,modelo.publicos),(2800, 452))
        self.assertFalse(self.a.exists())

    def test_colunas_independentes(self):
        casos = [
            ("Número",["9.876,53", "3 100,02", "7,420.18"]),
            ("Número",["7,08","12,97","3,02","17,08","falha"]),
            ("Data",["28.09.2021","2020-06-07","16/12/2015"]),
            ("Valor",["10,50","R$ 19,95","14,70","R$ 13,90","91,80"]),
            ("Texto",["penalidade","recurso","regular"]),
            ("E-mail",["aa@escola.test","bb@clube.test"]),
            ("Percentual",["72,12%","19.42%"]),
            ("Horário",["17:02","20:03:01"]),
            ("Sim/não",["NÃO","sim","não"]),
            ("Identificador",["00631","00081","00093"]),
            ("CPF",["333.333.333-33","555.555.555-55"]),
        ]
        for esperado,coluna in casos:
            with self.subTest(tipo=esperado):
                self.assertEqual(ml.obter(coluna,"Amostra")[0],esperado)
        for nome in ("Conta","Matrícula","Nome social","CPF","Código","ID"):
            self.assertEqual(ml.obter(["9,50","12,4"],nome)[0],"Texto")
        df=pd.DataFrame({"Medições":casos[0][1]})
        r=motor.limpar(df,{"Medições":"Número"},list(df),{"converter_valores":True})
        self.assertEqual(r.dados.iloc[:,0].tolist(),[9876.53,3100.02,7420.18])

    def test_sugestao_local_e_guardas(self):
        v=ml.perfil(["31,85","9,25"])
        self.assertEqual(ml.prever(v)[0],"Número")
        self.assertEqual(ml.prever(v,[(v,"Texto")])[0],"Texto")
        self.assertIn("local",ml.prever(v,[(v,"Texto")])[1])
        self.assertEqual(ml.prever(v,[(v,"CPF")])[0],"Texto")
        v=ml.perfil(["00514","00785"])
        self.assertEqual(ml.prever(v,[(v,"Número")])[0],"Identificador")

    def pacote(self, falha=None):
        p=self.raiz/("nova"+str(falha)+".zip")
        modelo=geral.conferir_pacote(geral.CAMINHO.parents[1])
        if falha=="versao":
            modelo["versao"]="6.0.1"
        with ZipFile(p,"w") as z:
            z.writestr(versao.MANIFESTO,json.dumps(dict(produto=versao.PRODUTO,
                       sistema=versao.SISTEMA,versao=versao.VERSAO,modelo_geral=modelo)))
            z.writestr(versao.PRODUTO+".exe",b"Teste de distribuicao")
            if falha!="ausente":
                dados=geral.CAMINHO.read_bytes()
                z.writestr("Aplicativo/"+geral.ARQUIVO, dados if falha!="corrompido" else dados[:-1])
        return p

    def test_pacote_incompleto(self):
        for falha in ("ausente","corrompido","versao"):
            with self.assertRaisesRegex(ValueError,"modelo geral"):
                atualizar.instalar(self.pacote(falha),versao.VERSAO,self.raiz/"teste")
            self.assertFalse((self.raiz/"teste").exists())

    @unittest.skipUnless(os.name=="nt","A memória privada utiliza a conta do Windows")
    def test_duas_instalacoes(self):
        # Perfis isolados em diretórios temporários. Nunca toca no histórico real.
        coluna=["54,00","12,45","32,10"]
        v=ml.perfil(coluna)
        ml.ensinar([(v,"Texto")])
        anterior=self.a.read_bytes()
        pacote=self.pacote()
        for nome,caminho,esperado in (("instalacao1",self.a,"Texto"),("instalacao2",self.b,"Número")):
            raiz=self.raiz/nome
            atualizar.instalar(pacote,versao.VERSAO,raiz)
            arquivo=raiz/"Aplicativo"/geral.ARQUIVO
            self.assertEqual(hashlib.sha256(arquivo.read_bytes()).hexdigest(),geral.RESUMO)
            with patch.object(geral,"CAMINHO",arquivo),patch.object(ml,"MEMORIA",caminho):
                geral.obter.cache_clear()
                self.assertEqual(ml.obter(coluna,"Nível",ml.carregar())[0],esperado)
                self.assertEqual(ml.obter(["9,70","€8,45","7,40","€4,50","16,02"],"Cota",ml.carregar())[0],"Valor")
        self.assertFalse(self.b.exists())
        self.assertEqual(self.a.read_bytes(),anterior)
        ml.esquecer()
        self.assertEqual(ml.obter(coluna,"Nível",ml.carregar())[0],"Número")

    def test_falha_tem_reserva(self):
        caminho=self.raiz/"teste.json"
        with patch.object(geral,"CAMINHO",caminho):
            for corrompido in (False,True):
                if corrompido:
                    caminho.write_bytes(b"{}")
                geral.obter.cache_clear()
                self.assertIsNone(geral.obter())
                self.assertIn("reserva",geral.titulo())
                self.assertEqual(ml.obter(["2020-01-02","2020-04-11"],"Campo")[0],"Data")

    def test_rejeita_fonte_nao_revisada(self):
        caminhos=[self.raiz/nome for nome in treinar_modelo.FONTES]
        for p in caminhos:
            p.write_text("dados fictícios",encoding="utf8")
        with self.assertRaises(ValueError):
            treinar_modelo.extrair(caminhos)


if __name__=="__main__":
    unittest.main(verbosity=2)
