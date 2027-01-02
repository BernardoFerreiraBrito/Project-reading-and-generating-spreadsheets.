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
from scripts import (correcoes, qualidade, integracao, consultas, diario, inclusao, perfis, monitor, indicadores, motor, assistente, atualizar,
                     versao, personalizar, relatorio_html, relatorio_pdf, visual)


class Teste(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(perfis, "PASTA_PERFIS", self.pasta / "perfis"))
        self.enterContext(patch.object(atualizar, "RAIZ", self.pasta / "edicoes"))
        self.df = pd.DataFrame({"ID":["01","02","03"],"Total":["10,00","20,00",""]})
        self.tipos = {"ID":"Texto", "Total":"Valor"}
        self.perfil = perfis.criar_perfil("Loja", self.tipos, list(self.df), {"converter_valores":True}, "Vendas")

    def test_entrada_internacional(self):
        from scripts import motor, cenarios
        df = pd.DataFrame({"order_id":["0007","0008","0009","0010"],
            "order_date_raw":["01-03-26","01-17-26","11 Jan 2026","46025"],
            "quantity_raw":["1","1","2","1"],"unit_price_raw":["£1,200.00","GBP 30,00","20","0"]})
        tipos = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,tipos,list(df),dict(padronizar_datas=True,converter_valores=True,revisar_campos=True))
        self.assertEqual(r.dados["order_date_raw"].tolist(),["03/01/2026","17/01/2026","11/01/2026","03/01/2026"])
        self.assertEqual(r.dados["unit_price_raw"].tolist(),[1200.,30.,20.,0.])
        self.assertEqual(cenarios.detectar(df.columns),"Vendas")
        self.assertEqual(dict(indicadores.analisar(r.dados,"Vendas")["cartoes"])["Faturamento"],"GBP 1.270,00")
        self.assertEqual(len(r.problemas),1)
        self.assertEqual(df.at[0,"order_id"],"0007")
        self.assertEqual(df.at[0,"order_date_raw"],"01-03-26")

    def test_ambiguidade_e_moedas(self):
        from scripts import motor
        df = pd.DataFrame({"SignupDate":["01/02/2025","01/02/2025"], "OrderAmount":["$1,234.56","£30.00"]})
        tipos={c:motor.sugerir_tipo(c) for c in df}
        regras=dict(padronizar_datas=True,converter_valores=True)
        r=motor.limpar(df,tipos,list(df),regras)
        self.assertFalse(r.dados["SignupDate_valida"].any())
        p=indicadores.analisar(r.dados,"Vendas",tipos=tipos)
        self.assertEqual(p["periodos"],["Sem data"])
        self.assertEqual(dict(p["cartoes"])["Faturamento"],"—")
        self.assertTrue(any("moedas" in m.lower() for m in p["avisos"]))
        for tipo,esperado in [("Data EUA","02/01/2025"),("Data BR","01/02/2025")]:
            tipos["SignupDate"]=tipo
            r=motor.limpar(df,tipos,list(df),regras)
            self.assertEqual(r.dados.at[0,"SignupDate"],esperado)
        self.assertEqual(motor.converter_valor("1,240.56 USD"),1240.56)
        self.assertEqual(motor.converter_valor("(€ 1.234,56)"),-1234.56)

    def test_titulos_e_revisao(self):
        from scripts import motor
        df=pd.DataFrame([["1","2","10","50"],["ID","Quantity","Price Per Unit","Total Spent"],
                        ["2","-1","4","-4"]],columns=["ID","Quantity","Price Per Unit","Total Spent"])
        tipos={c:motor.sugerir_tipo(c) for c in df}
        r=motor.limpar(df,tipos,list(df),dict(remover_duplicadas=True,converter_valores=True,revisar_campos=True))
        self.assertEqual(r.excluidas,{1:"Cabeçalho repetido"})
        self.assertEqual(r.dados["Total Spent"].tolist(),[50,-4])
        self.assertIn((0,"Total Spent"),r.motivos)
        self.assertIn((2,"Quantity"),r.motivos)
        self.assertEqual(len(motor.limpar(df,tipos,list(df),{}).dados),3)

    def test_avisos_por_linha_e_filtro(self):
        from scripts import qualidade
        # Duas falhas da mesma linha. O segundo mês tem valor correto e não recebe o aviso.
        df = pd.DataFrame({"ID venda":["001","002"],"Data":["01/01/2025","01/02/2025"],
                           "Quantidade":["","1"],"Total":["segredo-fictício","20"]}, index=[10, 3])
        tipos = {c:motor.sugerir_tipo(c) for c in df}
        etapas = []
        r = motor.limpar(df, tipos, list(df), dict(padronizar_datas=True,converter_valores=True,revisar_campos=True),
                         etapa=etapas.append)
        self.assertIn("Buscando possíveis divergências", etapas)
        revisao = qualidade.avaliar(r.motivos, r.dados.index)
        self.assertEqual(revisao.linhas,{10})
        self.assertEqual(sum(revisao.contagem.values()), 2)
        mensagem = revisao.explicar({10:{"linha":77}})
        self.assertIn("linha 77", mensagem)
        self.assertNotIn("segredo-fictício", mensagem)
        recortes = []
        for mes in ["2025-01", "2025-02"]:
            painel = indicadores.analisar(r.dados.iloc[::-1], "Vendas", periodo=mes,
                                          ao_filtrar=lambda indices: recortes.append(qualidade.avaliar(r.motivos,indices)))
            self.assertNotIn("segredo-fictício", str(painel))
            self.assertEqual(painel["linhas"], 1)
        self.assertEqual([x.linhas for x in recortes], [{10},set()])
        self.assertFalse(qualidade.avaliar(r.motivos, r.dados.index, ["Data"]).linhas)
        self.assertEqual(df.at[10,"Total"], "segredo-fictício")

    def test_subtotais_e_textos_atipicos(self):
        df = pd.DataFrame({"Descrição":["Peça"]*9 + ["Subtotal"], "Medição":["13"]*9+["doze"],
                           "Total":["10"]*9 + ["90"], "SKU":["100"]*9+["X"]})
        tipos = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,tipos,list(df),dict(revisar_campos=True))
        self.assertEqual(set(r.motivos), {(9,"Descrição"),(9,"Medição")})
        pd.testing.assert_frame_equal(df, r.dados)
        self.assertFalse(motor.limpar(df,tipos,list(df),{}).motivos)

    def test_avisos_sgs_e_moedas(self):
        df = pd.DataFrame({"Série SGS":["SGS 433","SGS 4390"], "data":["01/01/2024"]*2,
                           "valor":[1, 2]}, index=[12, 19])
        selecionadas = []
        indicadores.analisar(df,"Genérico",categoria="SGS 4390",ao_filtrar=selecionadas.extend)
        self.assertEqual(selecionadas,[19])
        moedas = pd.DataFrame({"Total":["R$ 80","USD 20"]})
        r = motor.limpar(moedas, {"Total":"Valor"}, ["Total"], dict(converter_valores=True))
        self.assertFalse(r.motivos)
        p = indicadores.analisar(r.dados, "Vendas")
        self.assertEqual(p["moedas"], ["BRL","USD"])
        self.assertEqual(dict(p["cartoes"])["Faturamento"], "—")
        dolar = indicadores.analisar(r.dados, "Vendas", moeda="USD")
        self.assertEqual(dict(dolar["cartoes"])["Faturamento"], "USD 20,00")

    def test_moedas_e_periodos(self):
        from scripts import periodos
        df = pd.DataFrame({"Date":["12/31/2024","03/31/2025","04/01/2025","01/21/2026"],
                           "Profit":["USD 100.70","USD 6,000,000,000,000.00","(USD 85.20)","€ 30"]})
        t = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,t,list(df),dict(converter_valores=True,padronizar_datas=True,revisar_campos=True))
        self.assertIn((1,"Profit"),r.motivos)
        p = indicadores.analisar(r.dados,"Financeiro",tipos=t,frequencia="Trimestral")
        self.assertEqual(dict(p["cartoes"])["Lucro"],"—")
        self.assertEqual(p["periodos"],["2024-T4","2025-T1","2025-T2","2026-T1"])
        p = indicadores.analisar(r.dados,"Financeiro",tipos=t,frequencia="Semestral",periodo="2025-S1",moeda="USD")
        self.assertEqual(p["linhas"],2)
        self.assertTrue(any("2 de 6 meses" in m for m in p["avisos"]))
        exato = "USD 5.999.999.999.914,80"
        self.assertEqual(dict(p["cartoes"])["Lucro"],exato)
        self.assertEqual(periodos.compacto(exato),"USD 6 tri")
        self.assertEqual(periodos.compacto(exato,False),exato)
        self.assertEqual(periodos.compacto("R$ -45.200.000,00"),"R$ -45,2 mi")
        self.assertEqual(periodos.compacto("EUR 999.999,99"),"EUR 1 mi")
        nome = "Lucro por semestre"
        op = {"graficos":"Manual", "formas":{nome:"Linha"}}
        manual = personalizar.aplicar(p,op)
        self.assertEqual(manual["series"][0]["grafico"],"linha")
        self.assertEqual(personalizar.aplicar(p,dict(op,graficos="Automático"))["series"][0]["grafico"],"colunas")
        h = relatorio_html.salvar_html(self.pasta/"prova.html",manual).read_text(encoding="utf8")
        for v in ("USD 6 tri", exato, "2025-S1", "jan–jun"):
            self.assertIn(v,h)
        self.assertTrue(relatorio_pdf.salvar(self.pasta/"prova.pdf",manual).read_bytes().startswith(b"%PDF"))

    def test_datas_por_arquivo_e_pedidos(self):
        valores = ["03/04/2025", "01/31/2025", "03/04/2025", "31/01/2025", "14 février 2025"]
        df = pd.DataFrame({"Date":valores, "Order ID":[1,2,1,3,4], "Total":[100,110,120,100,45000]})
        origens = {i:{"arquivo":"A" if i < 2 else "B", "linha":i+2} for i in df.index}
        regras = dict(converter_valores=True,padronizar_datas=True,revisar_campos=True)
        r = motor.limpar(df,{c:motor.sugerir_tipo(c) for c in df},list(df),regras,origens,["A","B"])
        self.assertEqual(r.dados["Date"].tolist(),["04/03/2025","31/01/2025","03/04/2025","31/01/2025","14/02/2025"])
        self.assertIn("arquivos diferentes", r.motivos[0,"Order ID"][0])
        self.assertIn("fora do padrão", r.motivos[4,"Total"][0])
        self.assertEqual(r.dados.at[4,"Total"],45000)
        for tipo, esperado in [("Data Europa","03/04/2025"), ("Data EUA","04/03/2025")]:
            r = motor.limpar(df[:1],{"Date":tipo},["Date"],regras)
            self.assertEqual(r.dados.at[0,"Date"],esperado)

    def test_declaracao_de_moeda(self):
        from scripts import blocos_excel
        from openpyxl import Workbook
        celula = Workbook().active["A1"]
        celula.value = 1.234
        celula.number_format = '"€" #,##0.000'
        self.assertEqual(motor.converter_valor(blocos_excel.moeda_excel(celula)),1.234)
        df = pd.DataFrame({"Data":["03/04/2025","03/12/2025"], "Lucro em EUR":["€ 1.234,56","(€ 30,00)"]})
        tipos = {"Data":"Data Europa","Lucro em EUR":"Valor"}
        r = motor.limpar(df,tipos,list(df),dict(converter_valores=True,padronizar_datas=True))
        xlsx = self.pasta/"internacional.xlsx"
        motor.salvar_excel(xlsx, r.dados, r.resumo, r.problemas, tipos, ["exemplo.csv"])
        livro = load_workbook(xlsx)
        try:
            aba = livro["Dados limpos"]
            self.assertEqual(aba["A2"].value.strftime("%Y-%m-%d"),"2025-04-03")
            self.assertEqual(aba["B2"].value,1234.56)
            self.assertIn("EUR",aba["B2"].number_format)
            self.assertEqual(aba["B3"].value,-30)
            self.assertEqual(dict(indicadores.analisar(r.dados,"Financeiro")["cartoes"])["Lucro"],"EUR 1.204,56")
        finally:
            livro.close()
        self.assertEqual(motor.converter_valor("CHF 1’200.50"),1200.50)
        self.assertEqual(motor.converter_valor("1 200,50 €"),1200.50)
        self.assertEqual(motor.converter_valor("(USD 1,200)"),-1200.)
        df = pd.DataFrame({"Lucro USD":["$50","20.20"], "Moeda":["USD","EUR"]})
        r = motor.limpar(df,{"Lucro USD":"Valor","Moeda":"Texto"},list(df),dict(converter_valores=True))
        self.assertEqual(set(r.motivos),{(1,"Lucro USD")})
        p = indicadores.analisar(r.dados,"Financeiro",moeda="USD")
        self.assertEqual(dict(p["cartoes"])["Lucro"],"USD 50,00")
        df = pd.DataFrame({"Lucro USD":[50],"Lucro EUR":[40]})
        self.assertEqual(dict(indicadores.analisar(df,"Financeiro")["cartoes"])["Lucro"],"—")
        for sigla, esperado in [("USD","USD 50,00"),("EUR","EUR 40,00")]:
            p = indicadores.analisar(df,"Financeiro",moeda=sigla)
            self.assertEqual(dict(p["cartoes"])["Lucro"],esperado)

    def test_lote_e_limites_de_datas(self):
        df = pd.DataFrame({"Date":["2025 02 23","04/05/2025","31/02/2025","31 / 12 / 2025"],
                           "Total":["100, 35"," 10,00","−25,00","erro"],
                           "CPF":["123"]*4}, index=[8,7,10,4])
        t = {c:motor.sugerir_tipo(c) for c in df}
        regras = dict(converter_valores=True,padronizar_datas=True,tratar_cpf=True,revisar_campos=True)
        r = motor.limpar(df,t,list(df),regras)
        idx = qualidade.avaliar(r.motivos,r.dados.index,indexar=True).indice
        self.assertEqual(idx.linhas[None],4)
        plano = correcoes.sugerir(df,r.dados,t,r.motivos,idx.todos)
        self.assertEqual(plano,{(8,"Date"):"2025-02-23",(4,"Date"):"2025-12-31",
                                (8,"Total"):"100,35",(10,"Total"):"-25,00"})
        novo = correcoes.preparar(df,plano)
        self.assertEqual(df.at[8,"Total"],"100, 35")
        self.assertEqual(novo.at[7,"Date"],"04/05/2025")
        self.assertEqual(novo.at[10,"Date"],"31/02/2025")
        self.assertEqual(novo["CPF"].tolist(),["123"]*4)
        for ordem, data in zip(correcoes.ORDENS[1:],["2025-05-04","2025-04-05"]):
            sugestoes = correcoes.sugerir(df,r.dados,t,r.motivos,idx.grupos["data"],ordem=ordem)
            self.assertEqual(sugestoes[7,"Date"],data)
            self.assertFalse(any(c=="Total" for i,c in sugestoes))
        with self.assertRaises(ValueError):
            correcoes.substituir(df,t,idx.todos,idx.grupos["cpf"][0],"123456789")

    def test_lote_de_totais_exige_escolha(self):
        df = pd.DataFrame({"Quantidade":["2","1","3","4"],"Preço":["10,20","5,00","","2"],
                           "Total":["","77,00","","erro"]})
        t = {c:motor.sugerir_tipo(c) for c in df}
        regras = dict(converter_valores=True,revisar_campos=True)
        def sugestoes(totais):
            r = motor.limpar(df,t,list(df),regras)
            lista = qualidade.avaliar(r.motivos,r.dados.index,indexar=True).indice.todos
            return correcoes.sugerir(df,r.dados,t,r.motivos,lista,totais=totais)
        self.assertEqual(sugestoes(False),{})
        self.assertEqual(sugestoes(True),{(0,"Total"):"20,40"})
        df.at[0,"Preço"] = "USD 10,20"
        df.at[1,"Total"] = "EUR 77,00"
        self.assertFalse(sugestoes(True))

    def test_lote_substituicao_com_recorte(self):
        df = pd.DataFrame({"Total":["xx"]*215+["xy"],"Valor":["xx"]*216})
        t = {c:"Valor" for c in df}
        r = motor.limpar(df,t,list(df),dict(converter_valores=True))
        itens = qualidade.avaliar(r.motivos,df.index[5:],indexar=True).indice.todos
        plano = correcoes.substituir(df,t,itens,itens[0],"15,00")
        self.assertEqual(len(plano),210)
        resultado = correcoes.preparar(df,plano)
        self.assertEqual(resultado.iloc[0,0],"xx")
        self.assertEqual(resultado.iloc[214,0],"15,00")
        self.assertEqual(resultado.iloc[215,0],"xy")
        pd.testing.assert_series_equal(df["Valor"],resultado["Valor"])
        with self.assertRaises(ValueError):
            correcoes.preparar(df,{(0,"Total"):1,(300,"Total"):1})
        self.assertEqual(df.at[0,"Total"],"xx")

    def test_zeros_cpf_e_repeticao(self):
        from scripts.gerar_dados_teste import criar_cpf_valido
        simples, duplo = criar_cpf_valido("012345678"), criar_cpf_valido("001234567")
        errado = simples[1:-1]+str((int(simples[-1])+1)%10)
        casos = [simples[1:],duplo[2:],int(simples),float(int(duplo)),simples,simples,
                 errado,errado,"0000000000","ABC"+simples[1:],"",None,"12345678"]
        df = pd.DataFrame({"Matrícula":[str(i) for i in range(len(casos))],"Cargo":"Teste","CPF":casos})
        tipos = {c:motor.sugerir_tipo(c) for c in df}
        antes = df.copy(deep=True)
        for rh in (False,True):
            r = motor.limpar(df,tipos,list(df),dict(tratar_cpf=True,revisar_rh=rh,revisar_campos=True))
            self.assertEqual(r.resumo["cpfs_zeros_restaurados"],4)
            self.assertEqual(r.dados["CPF"][:6].tolist(),[motor.formatar_cpf(c) for c in
                [simples,duplo,simples,duplo,simples,simples]])
            self.assertEqual(r.dados["CPF_valido"][:10].tolist(),[True]*6+[False]*4)
            self.assertTrue(r.dados["CPF_valido"][10:12].isna().all())
            self.assertEqual(set(r.motivos),{(i,"CPF") for i in [6,7,8,9,12]})
            self.assertEqual({p["problema"] for p in r.problemas},{"CPF inválido"})
            self.assertEqual(r.resumo["cpfs_invalidos"],5)
            self.assertEqual(len(r.dados),len(df))
            self.assertNotIn("CPF repetido",str(r.motivos))
            if not rh:
                self.assertEqual(r.dados.at[6,"CPF"],errado)
                xlsx = self.pasta/"zeros.xlsx"
                motor.salvar_excel(xlsx,r.dados,r.resumo,r.problemas,tipos,["teste.csv"])
                livro = load_workbook(xlsx,read_only=True)
                try:
                    self.assertEqual(livro["Dados limpos"]["C2"].value,motor.formatar_cpf(simples))
                    self.assertEqual(livro["Dados limpos"]["C3"].value,motor.formatar_cpf(duplo))
                    self.assertEqual(livro["Dados limpos"]["C2"].data_type,"s")
                    self.assertEqual({l[3] for l in list(livro["Linhas com problema"].values)[1:]},{"CPF inválido"})
                finally:
                    livro.close()
        pd.testing.assert_frame_equal(antes,df)
        bruto = motor.limpar(df,tipos,list(df),dict(tratar_cpf=False))
        self.assertEqual(bruto.dados.at[0,"CPF"],simples[1:])
        antigo = {(0,"CPF"):["CPF repetido"],(1,"CPF"):["CPF inválido","CPF repetido"]}
        revisao = qualidade.avaliar(antigo,df.index,indexar=True)
        self.assertEqual(revisao.linhas,{1})
        self.assertEqual(len(revisao.indice.todos),1)

    def test_campos_ilegiveis_opcionais(self):
        df = pd.DataFrame({"ID":["1","2","3"],"Date":["31/02/2025","03/04/2025","2025 02 23"],
                           "Total":["erro","25, 00","50"],"CPF":["invalid","123","456"]})
        t = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,t,list(df),dict(tratar_cpf=True,converter_valores=True,padronizar_datas=True))
        idx = qualidade.avaliar(r.motivos,r.dados.index,indexar=True).indice
        a = correcoes.sugerir(df,r.dados,t,r.motivos,idx.todos)
        b = correcoes.sugerir(df,r.dados,t,r.motivos,idx.todos,limpar_ilegiveis=True)
        self.assertEqual(a,{(1,"Total"):"25,00",(2,"Date"):"2025-02-23"})
        self.assertEqual(b,{**a,(0,"Total"):"",(0,"Date"):""})
        self.assertNotIn((1,"Date"),b)
        c = correcoes.preparar(df,b)
        self.assertTrue(c["CPF"].equals(df["CPF"]))
        self.assertEqual(df.at[0,"Total"],"erro")
        self.assertIn("documento",correcoes.orientar(idx.grupos["cpf"],t))

    def test_marcas_de_erro_e_identificadores(self):
        df = pd.DataFrame({"ID":["ERROR","04"],"Categoria":["ERROR","Cursos"],"CPF":["ERROR","123"]})
        t = {c:motor.sugerir_tipo(c) for c in df}
        r = motor.limpar(df,t,list(df),dict(revisar_campos=True,tratar_cpf=True))
        avisos = qualidade.avaliar(r.motivos,r.dados.index,indexar=True).indice.todos
        plano = correcoes.sugerir(df,r.dados,t,r.motivos,avisos,limpar_ilegiveis=True)
        self.assertEqual(plano,{(0,"Categoria"):""})
        self.assertEqual(r.motivos[0,"CPF"],["CPF inválido"])

    def test_cadastro_referencia(self):
        ref=pd.DataFrame({"ID":["001","002"],"Cidade":["Cidade A","Cidade B"]})
        outra=pd.DataFrame({"ID":["001","002","002","003"],"Cidade":["Cidade A","Cidade B","C","D"]})
        totais,mudancas=diario.conferir_referencia(ref,outra,"ID")
        self.assertEqual(totais["Para revisar"],3)
        self.assertTrue(any(x[3:] == ("Cidade B","C") for x in mudancas))
        with self.assertRaises(ValueError):
            diario.conferir_referencia(outra,ref,"ID")

    def test_conversa(self):
        dados = self.df.assign(Cidade=["São Paulo","Curitiba","Curitiba"],
                               Data=["01/01/2025","01/02/2025","31/02/2025"])
        c = consultas.Conversa(dados, self.tipos, "Vendas")
        self.assertIn("R$ 10,00",c.responder("Quanto vendi em janeiro?"))
        self.assertIn("São Paulo", c.responder("E por cidade?"))
        self.assertIn("100%",c.responder("Compare janeiro e fevereiro"))
        self.assertIn("Curitiba",c.responder("Qual cidade mais faturou?"))
        self.assertIn("R$ 20,00", c.responder("Faturamento de Curitiba"))
        self.assertNotIn("30,00",c.responder("Faturamento do Paraná"))
        self.assertIn("não tem registros",c.responder("Quanto vendi em dezembro?"))
        self.assertIn("Sem data"[:3].lower(),c.responder("Faturamento por mês").lower())
        self.assertIn("R$ 10,00",c.responder("Ticket médio"))
        self.assertIn("dividido",c.responder("Como calculou?"))
        c.limpar()
        self.assertIn("primeiro",c.responder("E por mês?"))
        self.assertIn("consulta",c.responder("Apague os registros"))
        self.assertEqual(consultas.intencao("quantas vedas",["Vendas","Faturamento"]),"Vendas")

    def test_ano_e_privacidade(self):
        d = self.df.assign(Data=["01/01/2024","01/01/2025","01/02/2025"],Pronomes=["a","b","c"])
        c = consultas.Conversa(d,self.tipos,"Vendas")
        self.assertNotIn("Pronomes",c.base)
        self.assertIn("mais de um ano",c.responder("Faturamento em janeiro"))
        self.assertIn("20,00",c.responder("Faturamento em janeiro de 2025"))
        self.assertIn("agrupamento",c.responder("Faturamento por CPF"))

    def test_integracao_fixa(self):
        a,b = integracao.exemplo(self.pasta/"ficticio")
        cfg = integracao.ler_layout(b)
        origem = a.read_bytes()
        saida = integracao.processar(a,cfg)
        self.assertEqual(saida["totais_centavos"]["Valor"],123455)
        self.assertEqual(saida["registros"][0]["Conta"],"00000007")
        self.assertEqual(saida["registros"][1]["Valor"],"-0.01")
        self.assertEqual(saida["registros"][0]["Categoria"],"Crédito")
        self.assertNotIn("registros",integracao.processar(a,cfg,somente_validar=True))
        for erro in (dict(totais_centavos={"Valor":0}),dict(linhas_esperadas=4),dict(versao=2),
                     dict(campos=[{"nome":"A","largura":0}]),dict(inventado=True)):
            with self.assertRaises(integracao.ErroIntegracao):
                integracao.processar(a,dict(cfg,**erro))
        self.assertEqual(a.read_bytes(),origem)
        for texto in (origem[1:],origem.replace(b"20260105",b"20260231"),origem.splitlines(True)[0]*2,
                      origem.replace(b"123456",b"1a3456")):
            a.write_bytes(texto)
            with self.assertRaises(integracao.ErroIntegracao):
                integracao.processar(a,cfg)

    def test_integracao_arquivos(self):
        a,b = integracao.exemplo(self.pasta/"teste")
        saida = self.pasta/"retorno.json"
        argumentos=["--integrar",str(a),"--layout",str(b),"--saida",str(saida)]
        self.assertEqual(integracao.executar(argumentos),0)
        conteudo=saida.read_bytes()
        self.assertEqual(integracao.executar(argumentos),4)
        self.assertEqual(saida.read_bytes(),conteudo)
        a.write_bytes(a.read_bytes()[2:])
        destino=self.pasta/"erro.json"
        self.assertEqual(integracao.executar(argumentos[:-1]+[str(destino)]),2)
        self.assertNotIn("00000007",destino.read_text(encoding="utf8"))
        self.assertEqual(json.loads(destino.read_bytes())["status"],"erro")

    def test_integracao_api(self):
        origem=self.df.copy()
        cfg=dict(versao=1,renomear={"Total":"Valor"},chave=["ID"],tipos={"Valor":"Valor"},
                 regras={"converter_valores":True})
        r=integracao.processar(origem,cfg)
        self.assertEqual(r["registros"][0]["Valor"],10)
        self.assertIsNone(r["registros"][2]["Valor"])
        pd.testing.assert_frame_equal(origem,self.df)
        origem.loc[0,"Total"]="inválido"
        self.assertEqual(integracao.processar(origem,cfg)["status"],"revisar")
        csv=self.pasta/"arquivo.csv"
        self.df.to_csv(csv,sep=";",index=False)
        self.assertEqual(integracao.processar(csv,dict(cfg,separador=";")),r)
        with self.assertRaises(integracao.ErroIntegracao):
            integracao.processar(self.df,dict(cfg,renomear={"Total":"ID"}))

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
            recurso=versao.modelo_geral
            modelo=dict(versao=recurso.VERSAO, arquivo=recurso.ARQUIVO, sha256=recurso.RESUMO)
            zipado.writestr("Aplicativo/"+recurso.ARQUIVO,recurso.CAMINHO.read_bytes())
            zipado.writestr(versao.MANIFESTO,json.dumps(dict(produto=versao.PRODUTO,versao=nova,
                                                           sistema=versao.SISTEMA,modelo_geral=modelo)))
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
