"""Exercícios com gabarito. No VS Code, use Executar Arquivo Python."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sqlite3
import sys
import unittest

import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import aprendizado as ml, avaliar_formatos as avaliacao, diagnostico, leitura, motor


class Treino(unittest.TestCase):
    def test_formatos(self):
        matriz = avaliacao.medir()
        total = sum(matriz.values())
        certos = sum(n for (tipo, resposta),n in matriz.items() if tipo==resposta)
        print("Formatos sintéticos",certos,"de",total)
        self.assertEqual(total,360)
        self.assertGreaterEqual(certos,350)
        for classe in ("Identificador","Data e hora","Período","Texto"):
            self.assertEqual(matriz[classe,classe],30)

    def test_contribuicao_do_modelo(self):
        # Mesmas regras e mesmos valores. Muda apenas a disponibilidade do modelo treinado.
        for tipo,valores in (("Data e hora",["2020-07-23T10:42:30+02:00","2020-07-24T01:12:23Z"]),
                             ("Período",["2012-Q4","2013-Q1","2T2013"])):
            with patch.object(ml.modelo_geral,"obter",return_value=None):
                self.assertEqual(ml.obter(valores,"Leitura")[0],"Texto")
            self.assertEqual(ml.obter(valores,"Leitura")[0],tipo)

    def test_preferencias_antigas_e_codigos(self):
        # Os perfis de dez frequências continuam funcionando.
        serie = ["638","311","845"]
        v = ml.perfil(serie)
        self.assertEqual(len(v),10)
        self.assertEqual(ml.obter(serie,"Grupo")[0],"Texto")
        self.assertEqual(ml.obter(serie,"Grupo",[(v,"Número")])[0],"Número")
        self.assertEqual(ml.obter(serie,"Peso (kg)")[0],"Número")
        self.assertEqual(ml.obter(["002","030","210"],"Peso (kg)")[0],"Identificador")
        self.assertEqual(ml.obter(serie,"ID",[(v,"Número")])[0],"Texto")
        self.assertEqual(ml.obter(["2003-12","2005-02"],"Data",[((0.,)*10,"Número")])[0],"Período")

    def test_periodo_e_colisao(self):
        df = pd.DataFrame({"Data":["2020-09","2020-10"]})
        self.assertEqual(diagnostico.inspecionar(df,list(df),{"Data":"Data"},[])[0][0][2],"Texto")
        df = pd.DataFrame({"Data":["2021-03-28T01:59:59.012+01:00","2021-03-28T03:00:00+02:00"],
                           "Data_com_hora":["A","B"]})
        r = motor.limpar(df,{"Data":"Data"},["Data"],{"padronizar_datas":True})
        self.assertEqual(r.dados["Data_com_hora"].tolist(),df["Data"].tolist())
        self.assertEqual(r.dados["Data_com_hora_origem"].tolist(),["A","B"])
        self.assertEqual(r.dados["Data"].tolist(),["28/03/2021"]*2)

    def test_erros_fora_da_amostra(self):
        n = 8500
        df = pd.DataFrame({"Envio":["2025-04-30T14:30:00Z"]*n, "Ciclo":["03/2025"]*n})
        df.loc[n-2,"Envio"] = "2025-02-29T14:30:00Z"
        df.loc[n-5,"Envio"] = "2025-04-30T25:30:00Z"
        df.loc[n-3,"Ciclo"] = "2025-T9"
        r = motor.limpar(df,dict.fromkeys(df,"Texto"),list(df),{"detectar_padroes":True})
        self.assertEqual(set(r.motivos),{(n-2,"Envio"),(n-5,"Envio"),(n-3,"Ciclo")})
        pd.testing.assert_frame_equal(df,r.dados)

    def test_quatro_entradas(self):
        # A mesma tabela passa pelos quatro leitores, com valores esperados definidos à mão.
        n = 72
        df = pd.DataFrame({
            "Código":[f"{i:07d}" for i in range(n)],
            "Ajuste":[f"({i+4},75)" for i in range(n)],
            "Recebido em":[f"{i%28+1} de maio de 2019" for i in range(n)],
            "Envio":[f"2024-12-31T19:{i%60:02d}:21-03:00" for i in range(n)],
            "Ciclo":[f"2025-T{1+i%4}" for i in range(n)],
            "Contato":[f"loja{i}@EXAMPLE.TEST" for i in range(n)],
            "Preço negociado":[f"USD {i+1}.95" if i%2 else f"R$ {i+1},95" for i in range(n)],
        })
        df.loc[66,"Ajuste"] = "a conferir"
        df.loc[67,"Recebido em"] = "31 de junho de 2020"
        df.loc[68,"Envio"] = "2025-05-32T19:00:00Z"
        df.loc[69,"Ciclo"] = "2020-21"
        df.loc[70,"Contato"] = "loja@@example.test"
        df.loc[71,"Preço negociado"] = "USD ???"
        with TemporaryDirectory() as d:
            p = Path(d)
            df.to_csv(p/"a.csv",index=False,sep=";",encoding="utf-8-sig")
            df.to_excel(p/"a.xlsx",index=False,engine="openpyxl")
            df.to_json(p/"a.json",orient="records",force_ascii=False)
            with sqlite3.connect(p/"a.sqlite") as con:
                df.to_sql("teste",con,index=False)
            con.close()
            for origem in p.glob("a.*"):
                with self.subTest(arquivo=origem.name):
                    antes = origem.read_bytes()
                    dados,_ = leitura.ler_arquivo(origem,permitir_primeira=True)
                    self.assertEqual(dados.to_dict("records"),df.to_dict("records"))
                    tipos = {c:motor.sugerir_tipo(c) for c in df}
                    sugestoes,_ = diagnostico.inspecionar(dados,list(df),tipos,[])
                    tipos.update({c:s for c,_,s,_,_ in sugestoes if s})
                    r = motor.limpar(dados,tipos,list(df),dict(converter_valores=True,
                        padronizar_datas=True,detectar_padroes=True,normalizar_email=True))
                    self.assertEqual(list(r.dados.index),list(range(n)))
                    self.assertEqual(set(r.motivos),set(zip(range(66,72),list(df)[1:])))
                    for i in range(n):
                        linha = r.dados.loc[i]
                        for c in ("Código","Envio","Ciclo"):
                            self.assertEqual(linha[c],df.at[i,c])
                        if i!=66:
                            self.assertEqual(linha["Ajuste"],-i-4.75)
                        if i!=67:
                            self.assertEqual(linha["Recebido em"],f"{i%28+1:02d}/05/2019")
                        if i!=70:
                            self.assertEqual(linha["Contato"],f"loja{i}@example.test")
                        if i!=71:
                            self.assertEqual(linha["Preço negociado"],float(f"{i+1}.95"))
                            self.assertEqual(linha["Preço negociado_moeda"],"USD" if i%2 else "BRL")
                    for i,c in zip(range(66,72),list(df)[1:]):
                        self.assertTrue(any(a["linha"]==i+2 and a["coluna"]==c
                                            and a["valor_original"]==df.at[i,c] for a in r.problemas))
                    self.assertEqual(origem.read_bytes(),antes)


    def test_moeda_rh(self):
        from scripts import indicadores, relatorio_html, periodos
        from openpyxl import load_workbook
        for nome, valores, sigla in (
            ("Salário", ["4000","4.000,70"], "R$"),
            ("Salary", ["4000.00","4000.70"], "R$"),
            ("Salário líquido (R$)", ["4.000","4.000,70"], "R$"),
            ("Salário Base", ["R$ 4.000","4000,70"], "R$"),
            ("Gross Salary (USD)", ["4,000","4,000.70"], "USD"),
            ("Monthly Salary", ["€ 4.000,00","EUR 4.000,70"], "EUR"),
            ("Remuneração", [4000,4000.70], "R$")):
            with self.subTest(campo=nome), TemporaryDirectory() as d:
                df = pd.DataFrame({"Departamento":["Pesquisa","Educação"],nome:valores})
                tipos = {c:motor.sugerir_tipo(c) for c in df}
                r = motor.limpar(df,tipos,list(df),dict(converter_valores=True))
                self.assertFalse(r.motivos)
                x = Path(d)/"salarios.xlsx"
                motor.salvar_excel(x,r.dados,r.resumo,r.problemas,tipos,["exemplo.csv"])
                livro = load_workbook(x)
                try:
                    for i,valor in enumerate([4000,4000.7],2):
                        c = livro["Dados limpos"].cell(i,2)
                        self.assertEqual(c.value,valor)
                        self.assertIn('"'+sigla+'" #,##0.00',c.number_format)
                finally:
                    livro.close()
                esp = sigla+" 4.000,35"
                painel = indicadores.analisar(r.dados,"Recursos Humanos",tipos=tipos)
                self.assertEqual(dict(painel["cartoes"])["Salário médio"],esp)
                self.assertEqual(periodos.cartao("Salário médio",esp,True),esp)
                pagina = relatorio_html.salvar_html(Path(d)/"folha.html",painel)
                self.assertIn(">"+esp+"</dd>",pagina.read_text("utf-8"))
                # Reimportar a cópia preserva o número e os centavos.
                copia,_ = leitura.ler_arquivo(x,"Dados limpos")
                self.assertEqual([motor.converter_valor(v) for v in copia[nome]],[4000,4000.70])

    def test_salario_duvidoso(self):
        from scripts import indicadores
        df = pd.DataFrame({"Salário":["4.00000","4.000","4,000","4000,25"],"Departamento":["TI"]*4})
        t = {"Salário":"Valor","Departamento":"Texto"}
        r = motor.limpar(df,t,list(df),{"converter_valores":True})
        self.assertEqual([a["valor_original"] for a in r.problemas],df["Salário"].tolist()[:3])
        self.assertTrue(r.dados["Salário"][:3].isna().all())
        self.assertEqual(dict(indicadores.analisar(r.dados,"Recursos Humanos")["cartoes"])["Salário médio"],"R$ 4.000,25")

    def test_moedas_distintas(self):
        from scripts import indicadores
        df = pd.DataFrame({"Departamento":["TI","Compras"],"Salário":["4000.29","3,400.90"],
                           "Moeda":["BRL","USD"]})
        t = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,t,list(df),{"converter_valores":True})
        p = indicadores.analisar(r.dados,"Recursos Humanos",tipos=t)
        self.assertNotIn("Salário médio",dict(p["cartoes"]))
        for sigla, valor in (("BRL","R$ 4.000,29"),("USD","USD 3.400,90")):
            p = indicadores.analisar(r.dados,"Recursos Humanos",tipos=t,moeda=sigla)
            self.assertEqual(dict(p["cartoes"])["Salário médio"],valor)

    def test_rotulos(self):
        from scripts import indicadores, relatorio_html
        from openpyxl import load_workbook
        from html import unescape
        produtos = ["Hub USB","iPhone 15 Pro","m²","m2","Café & Chá <G>","Módulo de Medição São José"]
        df = pd.DataFrame({"Produto":produtos,"Vendedor":["McDonald","JOÃO","Célia","Luís","Antônio","Isabel"],
                           "Total":[120,150,640,885,560,325]})
        tipos = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,tipos,list(df),dict(padronizar_nomes=True,converter_valores=True))
        painel = indicadores.analisar(r.dados,"Vendas",tipos=tipos)
        self.assertEqual(dict(painel["series"][0]["itens"]),dict(zip(produtos,df["Total"])))
        with TemporaryDirectory() as d:
            x = Path(d)/"rotulos.xlsx"
            motor.salvar_excel(x,r.dados,r.resumo,r.problemas,tipos,["estudo.csv"])
            livro = load_workbook(x)
            try:
                abas = list(livro["Dados limpos"].values)[1:]
                self.assertEqual([linha[0] for linha in abas],produtos)
                self.assertEqual([linha[1] for linha in abas],["McDonald","João","Célia","Luís","Antônio","Isabel"])
            finally:
                livro.close()
            html = relatorio_html.salvar_html(Path(d)/"rotulos.html",painel).read_text("utf8")
            for item in produtos:
                self.assertIn('<th scope="row">'+item+'<span',unescape(html))


if __name__=="__main__":
    unittest.main()
