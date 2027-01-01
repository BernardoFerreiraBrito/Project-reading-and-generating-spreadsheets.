"""Testes independentes. Usa apenas dados fictícios e memória temporária."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import aprendizado as ml, leitura, motor, diagnostico, perfis


class TesteModelo(unittest.TestCase):
    def test_formatos_novos(self):
        casos = {"Data":["1999-12-31","2021-01-15"], "Número":["31,08","4.196"],
                 "E-mail":["teste@loja.test","contato@escola.test"],"Valor":["GBP 2.50","2,0 EUR"],
                 "Horário":["13:30","15:05:33"],"Percentual":["12%","-4,5%"],
                 "Sim/não":["não","SIM"], "CPF":["333.333.333-33","444.444.444-44"],
                 "Identificador":["0032","0042"],"Texto":["mar","rio"]}
        for tipo,ex in casos.items():
            with self.subTest(tipo=tipo):
                self.assertEqual(ml.obter(ex,"Coluna teste")[0],tipo)
        for c in ("ID","SKU","CEP","CPF","Nome social","Cor ou raça","Pronomes","Código"):
            self.assertEqual(ml.obter(["20,15","2,80"],c)[0],"Texto")

    def test_fim_e_estrutura(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"amostra.csv"
            with p.open("w",encoding="utf8") as f:
                f.write(";Código;Temperatura;Contato;Cópia;Vazio;Fixo\n")
                for i in range(18000):
                    a="900000" if i==17999 else "x" if i==17998 else str(22+i%3)+",45"
                    email = "teste@" if i==17997 else "abc@example.test"
                    f.write(f"{i};{i:06d};{a};{email};{email};;Brasil\n")
            dados,_=leitura.ler_arquivo(p)
            self.assertEqual(len(dados),18000)
            self.assertEqual(dados.attrs["linhas_fisicas"][-1],18001)
            tipos = dict.fromkeys(dados,"Texto")
            linhas,achados=diagnostico.inspecionar(dados,list(dados),tipos,[])
            self.assertEqual(achados["Sem título 1"][0],"índice")
            self.assertEqual(achados["Vazio"][0],"vazia")
            self.assertEqual(achados["Fixo"][0],"aviso")
            self.assertEqual(achados["Cópia"],("cópia","Contato"))
            self.assertEqual(linhas[2][2],"Número")
            r=motor.limpar(dados,tipos,list(dados),{"detectar_padroes":True})
            self.assertIn((17999,"Temperatura"),r.motivos)
            self.assertIn((17998,"Temperatura"),r.motivos)
            self.assertIn((17997,"Contato"),r.motivos)
            self.assertEqual(r.dados["Código"].iat[0],"000000")
            pd.testing.assert_frame_equal(r.dados,dados)
            ml.retirar(dados,r,list(dados),achados)
            self.assertNotIn("Vazio",r.dados)
            self.assertNotIn("Sem título 1",r.dados)
            self.assertIn("Fixo",r.dados)
            self.assertIn("Cópia",r.dados)  # tem alerta próprio
            self.assertIn("Vazio",dados)

    def test_separar_grupos(self):
        dados=pd.DataFrame({"Valor":([1,2]*10)+([90000,95000]*10),
                            "Moeda":["USD"]*20+["BRL"]*20})
        r=motor.limpar(dados,{"Valor":"Valor","Moeda":"Texto"},list(dados),
                       {"converter_valores":True,"detectar_padroes":True})
        self.assertFalse(r.motivos)
        r=motor.limpar(dados,{"Valor":"Valor","Moeda":"Texto"},list(dados),{})
        self.assertFalse(r.motivos)

    def test_regras_e_original(self):
        dados=pd.DataFrame({"Categoria":["Norte","norte","Norte"],"Leitura":["1, 50","−45","1, 234"],
             "email":["Nome@EXAMPLE.TEST","x","a@example.test"],"Obs":["a\u200bb","#REF!",""],
             "ID":["00\u200b01","#REF!","0003"],"Nome social":["#REF!"]*3})
        tipos=dict.fromkeys(dados,"Texto")
        tipos["Leitura"]="Número"
        copia=dados.copy(deep=True)
        sugestoes=diagnostico.recomendar(dados,list(dados),tipos)
        self.assertEqual(len(sugestoes),5)
        r=motor.limpar(dados,tipos,list(dados),dict.fromkeys(sugestoes, True))
        self.assertEqual(r.dados.Categoria.tolist(),["Norte"]*3)
        self.assertEqual(r.dados.Leitura.tolist(),["1,50","-45","1, 234"])
        self.assertEqual(r.dados.email[0],"Nome@example.test")
        self.assertEqual(r.dados.Obs.tolist(),["ab","",""])
        self.assertTrue(r.dados.ID.equals(dados.ID))
        self.assertTrue(r.dados["Nome social"].equals(dados["Nome social"]))
        pd.testing.assert_frame_equal(dados,copia)
        pd.testing.assert_frame_equal(motor.limpar(dados,tipos,list(dados),{}).dados,copia)

    def test_preservar_alteracoes(self):
        dados=pd.DataFrame({"A":["ab","bc"],"B":["ab","bc"],"C":["",""]})
        pedidos=ml.estrutura(dados,list(dados))
        dados.at[1,"C"]="novo"
        r=motor.limpar(dados,dict.fromkeys(dados,"Texto"),list(dados),{})
        ml.retirar(dados,r,list(dados),pedidos)
        self.assertEqual(list(r.dados),["A","C"])
        self.assertEqual(r.dados.C[1],"novo")

    @unittest.skipUnless(os.name=="nt","Memória da conta do Windows")
    def test_ensinar(self):
        with TemporaryDirectory() as d, patch.object(ml,"MEMORIA",Path(d)/"modelo.bin"):
            v=ml.perfil(["1","2","3","4"])
            self.assertEqual(ml.prever(v)[0],"Texto")
            ml.ensinar([(v,"Número")])
            self.assertTrue(ml.MEMORIA.read_bytes().startswith(ml.protecao.DOCUMENTO))
            self.assertEqual(ml.prever(v,ml.carregar())[0],"Número")
            self.assertEqual(ml.obter(["0001","0002"],"Conta",ml.carregar())[0],"Texto")
            ml.ensinar([(v,"Texto")])
            self.assertEqual(ml.prever(v,ml.carregar())[0],"Texto")
            ml.esquecer()
            self.assertFalse(ml.MEMORIA.exists())

    def test_perfis_antigos(self):
        p=perfis.criar_perfil("Medições",{"A":"Texto"},["A"],{"tirar_espacos":True},"Genérico")
        self.assertFalse(any(p["regras"][k] for k in ml.OPCOES))


if __name__=="__main__":
    unittest.main(verbosity=2)
