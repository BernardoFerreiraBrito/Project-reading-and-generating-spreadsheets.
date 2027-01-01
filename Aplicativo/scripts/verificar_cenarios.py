"""Testes independentes, com preços, datas e taxas inteiramente fictícios."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import pandas as pd
from openpyxl import Workbook
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import gerar_dados_teste as exemplos
from scripts.cenarios import detectar
from scripts.indicadores import analisar
from scripts.leitura import ler_arquivo
from scripts.relatorio_html import salvar_html


def painel(dados, **filtros):
    assert detectar(dados.columns) == "Financeiro"
    return analisar(dados, "Financeiro", **filtros)


class Cenarios(unittest.TestCase):
    def test_compra_parcelada(self):
        dados = exemplos.criar_propostas()
        original = dados.copy(deep=True)
        p = painel(dados)
        self.assertEqual(p["detalhe"]["linhas"][0][1:5], ("R$ 1.000,00", "R$ 1.200,00", "R$ 200,00", "20%"))
        self.assertEqual(painel(dados, categoria="Pomar")["linhas"], 2)
        self.assertEqual(painel(dados, periodo="2025-01")["cartoes"][-1][1], "20%")
        pd.testing.assert_frame_equal(dados, original)

    def test_historico(self):
        dados = exemplos.criar_precos()
        p = painel(dados)
        self.assertEqual([l[4] for l in p["detalhe"]["linhas"]], ["15%", "0%", "-10%"])
        p = painel(dados, periodo="2025-01", ate="2025-02")
        self.assertEqual(p["cartoes"][-1][1], "5%")
        self.assertEqual(painel(dados, periodo="2025-01")["series"], [])
        dados.loc[2, "Unidade"] = "kg"
        self.assertEqual(painel(dados)["cartoes"][-1][1], "5%")

    def test_base_zero_data_ambigua(self):
        dados = pd.DataFrame({"Preço anterior":[0, 100], "Preço atual":[5, 75]})
        self.assertEqual(painel(dados)["cartoes"][-1][1], "-25%")
        base = exemplos.criar_precos().head(3)
        base.loc[1, "Data"] = base.loc[2, "Data"]
        self.assertFalse(painel(base)["series"])

    def test_regime(self):
        dados = exemplos.criar_juros()
        self.assertEqual(painel(dados.head(1))["cartoes"][1][1], "R$ 60,00")
        self.assertEqual(painel(dados.iloc[1:2])["cartoes"][1][1], "R$ 61,21")
        dados["Taxa"] = "2"
        self.assertEqual(painel(dados)["cartoes"][1][1], "—")
        self.assertEqual(painel(dados.rename(columns={"Taxa":"Taxa (%)"}).head(1))["cartoes"][1][1], "R$ 60,00")
        self.assertEqual(painel(dados.drop(columns="Regime"))["cartoes"][1][1], "—")

    def test_porcentagem_excel(self):
        with TemporaryDirectory() as pasta:
            f = Path(pasta)/"teste.xlsx"
            livro = Workbook()
            livro.active.append(["Capital", "Taxa", "Períodos", "Regime"])
            livro.active.append([1000, .02, 3, "Simples"])
            livro.active["B2"].number_format = "0.00%"
            livro.save(f)
            livro.close()
            dados, _ = ler_arquivo(f)
            self.assertEqual(painel(dados)["cartoes"][1][1], "R$ 60,00")

    def test_movimentos_e_pessoas(self):
        dados = pd.DataFrame({"Natureza":["Receita","Despesa"],"Valor":[100, 45]})
        self.assertEqual(painel(dados)["cartoes"][2][1], "R$ 55,00")
        rh = pd.DataFrame({"Funcionário":["A", "B"], "Departamento":["Compras", "Vendas"],
                           "Situação":["Ativo", "Inativo"], "Cargo":["Analista","Assistente"]})
        self.assertEqual(detectar(rh.columns), "Pessoas")
        self.assertEqual(analisar(rh, "Pessoas")["cartoes"][1][1], "1")
        self.assertEqual(detectar(["Data", "Valor"]), "Genérico")
        self.assertEqual(detectar(["ID venda", "CPF", "Produto", "Total"]), "Vendas")
        self.assertEqual(detectar(["Série SGS", "Data", "Valor"]), "Genérico")

    def test_html(self):
        with TemporaryDirectory() as pasta:
            for i, base in enumerate((exemplos.criar_precos(), exemplos.criar_propostas(), exemplos.criar_juros(),
                                      exemplos.criar_dados_vendas(), exemplos.criar_dados_pessoas())):
                p = analisar(base, detectar(base.columns))
                arquivo = Path(pasta)/f"exemplo{i}.html"
                salvar_html(arquivo, p)
                html = arquivo.read_text(encoding="utf-8")
                self.assertIn("color-scheme:dark", html)
                self.assertIn("<svg", html)
                self.assertIn("Linhas selecionadas", html)
                for item in ("Resumo da limpeza", "Linhas antes", "Linhas depois", "Linhas removidas", 'class="limpeza"'):
                    self.assertNotIn(item, html)
                self.assertNotIn("<script", html)
                if i < 2:
                    self.assertIn("Comparação de preços", html)
                    self.assertIn("Horizonte", html)


# Cada exemplo traz o resultado esperado escrito à mão. Não o calcule com o motor testado.
# Cenário, colunas, linhas, nome do cartão, resultado e tipo numérico conferido no Excel.
CASOS = [
    ("Financeiro", "Data|Entradas|Saídas", [["01/02/2025","1.200,50",""],["02/02/2025","","(200,25)"]],
     "Resultado líquido", "R$ 1.000,25", "Saídas", [None,-200.25]),
    ("Financeiro", "Natureza|Valor", [["Crédito","1.000,01"],["Débito","99,99"]],
     "Resultado líquido", "R$ 900,02", "Valor", [1000.01,99.99]),
    ("Financeiro", "Capital|Taxa mensal (%)|Meses|Regime", [["1.000,00","2","3","simples"],["1000","2","3","composto"]],
     "Juros","R$ 121,21","Capital",[1000,1000]),
    ("Financeiro", "Capital|Taxa decimal|Anos|Regime", [["R$ 500,00","0,10","2","compostos"]],
     "Montante","R$ 605,00","Anos",[2]),
    ("Financeiro", "Capital|Taxa anual|Meses|Regime", [["1000","10%","6","simples"]],
     "Sem juros apurados","1","Capital",[1000]),
    ("Financeiro", "Produto|À vista|Entrada|Parcelas|Valor da parcela", [["Mesa","1000","100","4","275"]],
     "Diferença","R$ 200,00","À vista",[1000]),
    ("Financeiro", "Fornecedor|Preço anterior|Preço atual", [["Norte","1.250,00","1.125,00"]],
     "Variação","-10%","Preço atual",[1125]),
    ("Financeiro", "Fornecedor|Produto|Data da compra|Preço unitário", [["Sul","Papel","01/03/2025","15,15"],["Sul","Papel","01/01/2025","10,10"]],
     "Variação","50%","Preço unitário",[15.15,10.1]),
    ("Vendas", "ID venda|Produto|Quantidade|Valor unitário", [["001","Mesa","2","100,25"],["001","Cabo","3","1,50"]],
     "Faturamento","R$ 205,00","Valor unitário",[100.25,1.5]),
    ("Estoque", "Data do estoque|SKU|Estoque atual|Custo unitário", [["01/02/2025","0007","6","20"],["02/02/2025","0007","4","20"]],
     "Valor em estoque","R$ 80,00","Estoque atual",[6,4]),
    ("Recursos Humanos", "Matrícula|Departamento|Salário|Situação", [["001","RH","2.500,50","Ativo"],["002","RH","1.499,50","Inativo"]],
     "Salário médio","R$ 2.000,00","Salário",[2500.5,1499.5]),
    ("Comercial", "Oportunidade|Etapa|Valor da proposta", [["A","Ganha","7,25"],["B","Perdida","8,50"],["C","Aberta","30"]],
     "Valor ganho","R$ 7,25","Valor da proposta",[7.25,8.5,30]),
    ("Educação", "Turma|Nota final|Resultado", [["A","8,75","Aprovado"],["A","4,25","Reprovado"]],
     "Nota média","6,50","Nota final",[8.75,4.25]),
    ("Logística", "Entrega prevista|Entrega realizada|Frete", [["01/02/2025","02/02/2025","2,99"],["01/02/2025","31/01/2025","3,01"]],
     "No prazo","50%","Frete",[2.99,3.01]),
    ("Genérico", "Categoria|Data|Valor", [["A","29/02/2024","10,02"],["B","31/02/2024","-0,01"]],
     "Soma dos valores","10,01","Valor",[10.02,-0.01]),
    ("Pessoas", "Nome|CPF|Cidade", [["Ana","00000000000","Belém"]],
     None,None,"CPF",["000.000.000-00"]),
]


class LeituraCompleta(unittest.TestCase):
    def test_moedas_e_taxas_no_excel(self):
        from scripts import motor
        with TemporaryDirectory() as pasta:
            p = Path(pasta) / "contratos.xlsx"
            livro = Workbook()
            aba = livro.active
            aba.append(["Capital", "Taxa mensal", "Meses", "Regime"])
            aba.append([1000, .02, 3, "compostos"])
            aba["A2"].number_format = '"USD" #,##0.00'
            aba["B2"].number_format = "0.00%"
            livro.save(p)
            livro.close()
            for area in (None, (1, 2, 1, 4)):
                dados, _ = ler_arquivo(p, permitir_primeira=True, intervalo=area)
                tipos = {c: motor.sugerir_tipo(c) for c in dados}
                r = motor.limpar(dados, tipos, list(dados), dict(converter_valores=True, revisar_campos=True))
                self.assertEqual(dict(painel(r.dados)["cartoes"])["Juros"], "USD 61,21")
                self.assertFalse(r.problemas)
        misto = pd.DataFrame({"Entradas":["R$ 200", "USD 30"], "Saídas":["2","10"]})
        resultado = painel(misto)
        self.assertFalse(resultado["series"])
        self.assertTrue(any("Moedas" in a for a in resultado["avisos"]))

    def test_data_com_hora_e_contrato_incompativel(self):
        from scripts import motor
        serie = pd.Series(["01/15/2025 12:40", "02/03/2025 20:05"], name="Date")
        self.assertEqual(motor.datas_da_fonte(serie)[0].dt.strftime("%d/%m/%Y").tolist(),
                         ["15/01/2025", "03/02/2025"])
        dados = pd.DataFrame({"Capital":["1000"], "Taxa anual":["6%"], "Meses":["2"], "Regime":["simples"]})
        tipos = {c:motor.sugerir_tipo(c) for c in dados}
        r = motor.limpar(dados, tipos, list(dados), dict(converter_valores=True, revisar_campos=True))
        self.assertTrue(any("unidades diferentes" in x["problema"] for x in r.problemas))


    def test_arquivos_ate_o_excel_e_painel(self):
        import csv
        import json
        import sqlite3
        from openpyxl import load_workbook
        from scripts import motor, perfis
        regras = {op: op != "revisar_rh" for op in perfis.REGRAS}
        with TemporaryDirectory() as pasta:
            for n, (cenario, nomes, linhas, titulo, valor, conferir, esperado) in enumerate(CASOS):
                colunas = nomes.split("|")
                for formato in ("csv", "xlsx", "json", "sqlite", "tsv", "txt"):
                    with self.subTest(caso=n, formato=formato):
                        origem = Path(pasta) / f"entrada{n}.{formato}"
                        if formato == "xlsx":
                            livro = Workbook()
                            livro.active.append(colunas)
                            for linha in linhas:
                                livro.active.append(linha)
                            livro.save(origem)
                            livro.close()
                        elif formato in ("csv", "tsv", "txt"):
                            with origem.open("w", encoding="utf-8-sig", newline="") as arquivo:
                                csv.writer(arquivo, delimiter={"csv": ";", "txt": "|", "tsv": "\t"}[formato]).writerows([colunas, *linhas])
                        elif formato == "json":
                            itens = [dict(zip(colunas, x)) for x in linhas]
                            origem.write_text(json.dumps(itens), encoding="utf-8")
                        else:
                            banco = sqlite3.connect(origem)
                            try:
                                pd.DataFrame(linhas, columns=colunas).to_sql("Teste", banco, index=False)
                            finally:
                                banco.close()
                        antes = origem.read_bytes()
                        dados, _ = ler_arquivo(origem, permitir_primeira=True)
                        self.assertEqual(dados.values.tolist(), linhas)
                        self.assertEqual(detectar(dados.columns), cenario)
                        tipos = {c: motor.sugerir_tipo(c) for c in colunas}
                        r = motor.limpar(dados, tipos, colunas, regras, arquivos=[origem])
                        painel = analisar(r.dados, cenario, tipos=tipos)
                        if titulo:
                            self.assertEqual(dict(painel["cartoes"])[titulo], valor)
                        else:
                            self.assertEqual(r.resumo["cpfs_invalidos"], 1)
                        if cenario == "Genérico":
                            self.assertEqual(r.resumo["datas_invalidas"], 1)
                        saida = origem.with_suffix(".limpo.xlsx")
                        motor.salvar_excel(saida, r.dados, r.resumo, r.problemas, tipos, [origem], substituir=True)
                        livro = load_workbook(saida, read_only=True)
                        try:
                            tabela = list(livro["Dados limpos"].values)
                            self.assertEqual(list(tabela[0][:len(colunas)]), colunas)
                            self.assertEqual([l[colunas.index(conferir)] for l in tabela[1:]], esperado)
                            for codigo in ("SKU", "Matrícula", "ID venda"):
                                if codigo in colunas:
                                    i = colunas.index(codigo)
                                    self.assertEqual([l[i] for l in tabela[1:]], [l[i] for l in linhas])
                        finally:
                            livro.close()
                        self.assertEqual(origem.read_bytes(), antes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
