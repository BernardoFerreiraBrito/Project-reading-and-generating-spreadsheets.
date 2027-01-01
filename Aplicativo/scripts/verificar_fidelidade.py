"""Confere cada valor dos exemplos, da limpeza até a reabertura do Excel.

O gabarito abaixo foi calculado à mão a partir dos arquivos fictícios. Assim,
um erro no cálculo do aplicativo não muda também os números esperados.
"""
from datetime import datetime
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import motor
from scripts.gerar_dados_teste import gerar_arquivos


REGRAS = dict.fromkeys((
    "tirar_espacos", "remover_vazias", "remover_duplicadas", "padronizar_nomes",
    "tratar_cpf", "padronizar_datas", "converter_valores",
), True)

# Além do conteúdo, a ordem dos campos deve ser a mesma em todas as linhas.
VENDAS = [
    ("ID venda", "Data da venda", "CPF cliente", "Produto", "Vendedor", "Cidade", "UF",
     "Quantidade", "Valor unitário", "Total", "CPF cliente_valido", "CPF cliente_repetido",
     "Data da venda_valida", "Valor unitário_valido", "Total_valido"),
    ("V-001", "05/01/2025", "314.159.265-90", "Notebook", "Maria Almeida", "São Paulo", "SP",
     1, 3499.90, 3499.90, True, True, True, True, True),
    ("V-002", "15/01/2025", "271.828.182-05", "Mouse Sem Fio", "João Pereira", "Campinas", "SP",
     2, 89.90, 179.80, True, True, True, True, True),
    ("V-003", "31/02/2025", "141.421.356-52", "Teclado", "Ana Costa", "Curitiba", "PR",
     1, 150, 150, False, False, False, True, True),
    ("V-004", "14/02/2025", "161.803.398-05", 'Monitor 24"', "Marina Costa", "São Paulo", "SP",
     1, 899, 899, True, False, True, True, True),
    ("V-005", "10/03/2025", "314.159.265-90", "Cadeira", "Maria Almeida", "Santos", "SP",
     1, 1250, 1250, True, True, True, True, True),
    ("V-006", "sem data", "12.345.678", "Fone De Ouvido", "Pedro Santos", "Recife", "PE",
     1, None, None, False, False, False, False, None),
    ("V-007", "18/03/2025", "271.828.182-05", "Hub Usb", "João Pereira", "Rio De Janeiro", "RJ",
     None, 79.90, 79.90, True, True, True, True, True),
]

PESSOAS = [
    ("ID pessoa", "Nome", "CPF", "Data de cadastro", "Cidade", "Estado", "Email",
     "CPF_valido", "CPF_repetido", "Data de cadastro_valida"),
    ("P-001", "Ana Souza", "314.159.265-90", "03/01/2025", "São Paulo", "SP",
     "ana.souza@exemplo.invalid", True, True, True),
    ("P-002", "Bruno Lima", "001.234.567-97", "12/01/2025", "Campinas", "SP",
     "bruno.lima@exemplo.invalid", True, False, True),
    ("P-003", "Carolina Dias", "141.421.356-52", "31/02/2025", "Curitiba", "PR",
     "carol.dias@exemplo.invalid", False, False, False),
    ("P-004", "Marcos Oliveira", "12.345.678", "08/02/2025", "Recife", "PE",
     "marcos.oliveira@exemplo.invalid", False, False, True),
    ("P-005", None, "314.159.265-90", "20/02/2025", "Santos", "SP", None, True, True, True),
    ("P-006", "Rafael Nunes", "161.803.398-05", "data desconhecida", None, "RJ",
     "rafael.nunes@exemplo.invalid", True, False, False),
]

# A numeração é a do arquivo original, incluindo o cabeçalho e a linha vazia.
DATA_RUIM = "Data impossível ou não reconhecida"
ERROS_VENDAS = [
    (4, "CPF cliente", "CPF inválido", "141.421.356-52"),
    (8, "CPF cliente", "CPF inválido", "12.345.678"),
    (2, "CPF cliente", "CPF repetido", "314.159.265-90"),
    (3, "CPF cliente", "CPF repetido", "271.828.182-05"),
    (7, "CPF cliente", "CPF repetido", "314.159.265-90"),
    (9, "CPF cliente", "CPF repetido", "271.828.182-05"),
    (4, "Data da venda", DATA_RUIM, "31/02/2025"),
    (8, "Data da venda", DATA_RUIM, "sem data"),
    (8, "Valor unitário", "Valor não reconhecido", "R$ -"),
]
ERROS_PESSOAS = [
    (4, "CPF", "CPF inválido", "141.421.356-52"),
    (6, "CPF", "CPF inválido", "12.345.678"),
    (2, "CPF", "CPF repetido", "314.159.265-90"),
    (7, "CPF", "CPF repetido", "314.159.265-90"),
    (4, "Data de cadastro", DATA_RUIM, "31/02/2025"),
    (8, "Data de cadastro", DATA_RUIM, "data desconhecida"),
]


class Fidelidade(unittest.TestCase):
    def conferir_celulas(self, etapa, obtidas, esperadas):
        self.assertEqual(len(obtidas), len(esperadas), etapa)
        for i, (linha, gabarito) in enumerate(zip(obtidas, esperadas), 1):
            self.assertEqual(len(linha), len(gabarito), (etapa, i))
            for j, (valor, esperado) in enumerate(zip(linha, gabarito), 1):
                with self.subTest(etapa=etapa, linha=i, coluna=j):
                    if pd.isna(valor) or valor == "":
                        valor = None
                    # Em Python True == 1. Confira o tipo para não confundir os dois.
                    if type(esperado) in (int, float):
                        self.assertIn(type(valor), (int, float))
                    else:
                        self.assertIs(type(valor), type(esperado))
                    self.assertEqual(valor, esperado)

    def conferir(self, aba, esperado, erros, repetidos, valores_invalidos):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        gerar_arquivos(Path(pasta.name))
        nome = f"{aba.lower()}_teste.xlsx"
        origem = Path(pasta.name) / nome
        antes = origem.read_bytes()
        dados = pd.read_excel(origem, sheet_name=aba, dtype=str, keep_default_na=False)
        tipos = {c: motor.sugerir_tipo(c) for c in dados.columns}
        resultado = motor.limpar(dados, tipos, list(dados.columns), REGRAS, arquivos=[nome])
        em_memoria = [tuple(resultado.dados.columns), *resultado.dados.to_dict("split")["data"]]
        self.conferir_celulas("Prévia limpa", em_memoria, esperado)
        self.assertEqual(resultado.excluidas, {3: "Linha vazia", len(esperado): "Linha duplicada"})
        self.assertEqual(resultado.resumo, {
            "linhas_vazias_removidas": 1, "linhas_duplicadas_removidas": 1,
            "cpfs_invalidos": 2, "cpfs_repetidos": repetidos, "datas_invalidas": 2,
            "valores_invalidos": valores_invalidos, "problemas_registrados": len(erros),
        })
        problemas = [("arquivo", "linha", "coluna", "problema", "valor_original")]
        problemas.extend((nome, *item) for item in erros)
        self.assertEqual(resultado.problemas, [dict(zip(problemas[0], p)) for p in problemas[1:]])
        resumo = [
            ("RESUMO DA LIMPEZA", None),
            (f"Arquivos de origem: {nome}", None),
            ("Confira os indicadores abaixo e investigue as ocorrências na aba seguinte.", None),
            ("Indicador", "Resultado"), ("Arquivos de origem", nome),
            ("Linhas exportadas", len(esperado) - 1), ("Colunas exportadas", len(esperado[0])),
            ("Ordenação aplicada", "sem ordenação"), ("Filtro aplicado", "sem filtro"),
            ("Linhas vazias removidas", 1), ("Linhas duplicadas removidas", 1),
            ("CPFs inválidos", 2), ("CPFs repetidos", repetidos),
            ("Datas impossíveis ou não reconhecidas", 2),
            ("Valores não reconhecidos", valores_invalidos), ("Ocorrências registradas", len(erros)),
        ]
        # As orientações ficam no fim da aba de resumo. Validamos as contagens
        # separadamente das mensagens de cada célula da tabela de problemas.
        resumo.append(("Conferência antes dos filtros", "Veja arquivo, linha e campo na aba Linhas com problema."))
        cpf = ("CPF para conferir (2)", "Confira o documento no cadastro de origem. Não deduza os dígitos ausentes.")
        repeticao = (f"Identificação repetida ({repetidos})", "Pode haver mais de um item ou vínculo para o mesmo código. Confira antes de excluir.")
        resumo.extend([repeticao, cpf] if repetidos > 2 else [cpf, repeticao])
        resumo.append(("Data para revisar (2)", "O registro pode ficar fora do mês escolhido. Confira dia e mês ou selecione Data BR, Data Europa ou Data EUA."))
        if valores_invalidos:
            resumo.append(("Valor não reconhecido (1)", "O valor ficou em branco e pode faltar na soma. Confira o separador decimal e a moeda."))
        destino = Path(pasta.name) / "resultado.xlsx"
        motor.salvar_excel(destino, resultado.dados, resultado.resumo, resultado.problemas, tipos, [nome])
        self.assertEqual(antes, origem.read_bytes())
        livro = load_workbook(destino)
        self.addCleanup(livro.close)
        self.assertEqual(livro.sheetnames, ["Dados limpos", "Resumo", "Linhas com problema"])
        # No Excel, apenas datas válidas passam de texto a data de calendário.
        dados_excel = [list(linha) for linha in esperado]
        coluna_data = 1 if aba == "Vendas" else 3
        for i, linha in enumerate(dados_excel[1:], 2):
            if linha[coluna_data] not in ("31/02/2025", "sem data", "data desconhecida"):
                linha[coluna_data] = datetime.strptime(linha[coluna_data], "%d/%m/%Y")
                with self.subTest(etapa="Formato de data", linha=i):
                    celula = livro["Dados limpos"].cell(i, coluna_data + 1)
                    self.assertEqual(celula.number_format.lower(), "dd/mm/yyyy")
            self.assertEqual(livro["Dados limpos"].cell(i, 3).number_format, "@")
        for guia, gabarito in zip(livro.sheetnames, (dados_excel, resumo, problemas)):
            self.conferir_celulas(guia, list(livro[guia].values), gabarito)

    def test_vendas(self):
        self.conferir("Vendas", VENDAS, ERROS_VENDAS, repetidos=4, valores_invalidos=1)

    def test_pessoas(self):
        self.conferir("Pessoas", PESSOAS, ERROS_PESSOAS, repetidos=2, valores_invalidos=0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
