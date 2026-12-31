"""Gera planilhas totalmente fictícias para praticar limpeza de dados.

Os arquivos são criados em ../dados/entrada por padrão. Eles são pequenos,
repetíveis e contêm problemas intencionais para os exercícios do projeto.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def calcular_digito(base: str, pesos: range) -> str:
    """Calcula um dígito verificador de CPF a partir de uma sequência de dígitos."""
    soma = sum(int(digito) * peso for digito, peso in zip(base, pesos))
    resto = soma % 11
    return str(0 if resto < 2 else 11 - resto)


def criar_cpf_valido(base: str) -> str:
    """Cria um CPF com dígitos verificadores calculados, usando uma base fictícia."""
    if len(base) != 9 or not base.isdigit():
        raise ValueError("A base do CPF precisa ter exatamente 9 dígitos.")

    primeiro = calcular_digito(base, range(10, 1, -1))
    segundo = calcular_digito(base + primeiro, range(11, 1, -1))
    return base + primeiro + segundo


def formatar_cpf(cpf: str) -> str:
    """Aplica a pontuação tradicional, sem converter o CPF para número."""
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"


def criar_cpf_com_digito_invalido(base: str) -> str:
    """Retorna uma sequência com 11 dígitos, mas com o último dígito errado."""
    cpf_valido = criar_cpf_valido(base)
    ultimo_digito_errado = str((int(cpf_valido[-1]) + 1) % 10)
    return cpf_valido[:-1] + ultimo_digito_errado


def criar_dados_vendas() -> pd.DataFrame:
    """Monta registros fictícios de vendas com erros conhecidos."""
    cpf_ana = criar_cpf_valido("314159265")
    cpf_bruno = criar_cpf_valido("271828182")
    cpf_carol = criar_cpf_valido("161803398")

    vendas = [
        {
            "ID venda": " V-001 ",
            "Data da venda": "05/01/2025",
            "CPF cliente": formatar_cpf(cpf_ana),
            "Produto": " notebook ",
            "Vendedor": "MARIA   ALMEIDA",
            "Cidade": " São Paulo ",
            "UF": "sp",
            "Quantidade": "1",
            "Valor unitário": "R$ 3.499,90",
            "Total": "R$ 3.499,90",
        },
        {
            "ID venda": "V-002",
            "Data da venda": "15/01/2025",
            "CPF cliente": formatar_cpf(cpf_bruno),
            "Produto": "Mouse sem fio",
            "Vendedor": " joão pereira ",
            "Cidade": "Campinas",
            "UF": "SP",
            "Quantidade": "2",
            "Valor unitário": "R$ 89,90",
            "Total": "R$ 179,80",
        },
        {
            "ID venda": "V-003",
            "Data da venda": "31/02/2025",  # Data impossível de propósito.
            "CPF cliente": formatar_cpf(criar_cpf_com_digito_invalido("141421356")),
            "Produto": "Teclado",
            "Vendedor": "ANA COSTA",
            "Cidade": "Curitiba",
            "UF": "PR",
            "Quantidade": "1",
            "Valor unitário": "R$ 150,00",
            "Total": "R$ 150,00",
        },
        {
            "ID venda": "V-004",
            "Data da venda": "2025-02-14",  # Formato diferente para praticar conversão.
            "CPF cliente": cpf_carol,  # Sem pontuação, mas ainda como texto.
            "Produto": "Monitor 24\"",
            "Vendedor": "Marina Costa",
            "Cidade": "São Paulo",
            "UF": "SP",
            "Quantidade": "1",
            "Valor unitário": "R$ 899,00",
            "Total": "R$ 899,00",
        },
        {
            "ID venda": "V-005",
            "Data da venda": "10/03/2025",
            "CPF cliente": formatar_cpf(cpf_ana),  # CPF repetido em outra venda.
            "Produto": "Cadeira",
            "Vendedor": "Maria Almeida",
            "Cidade": "Santos",
            "UF": "SP",
            "Quantidade": "1",
            "Valor unitário": "R$ 1.250,00",
            "Total": "R$ 1.250,00",
        },
        {
            "ID venda": "V-006",
            "Data da venda": "sem data",
            "CPF cliente": "12.345.678",  # CPF incompleto.
            "Produto": "Fone de ouvido",
            "Vendedor": " Pedro Santos ",
            "Cidade": "Recife",
            "UF": "pe",
            "Quantidade": "1",
            "Valor unitário": "R$ -",  # Valor que não pode ser convertido.
            "Total": "",
        },
        {
            "ID venda": "V-007",
            "Data da venda": "2025-03-18",
            "CPF cliente": formatar_cpf(cpf_bruno),
            "Produto": "Hub USB",
            "Vendedor": "João Pereira",
            "Cidade": "Rio de Janeiro",
            "UF": "RJ",
            "Quantidade": "",  # Quantidade ausente.
            "Valor unitário": "R$ 79,90",
            "Total": "R$ 79,90",
        },
    ]

    # A linha vazia fica no meio para continuar visível após salvar o Excel.
    vendas.insert(3, {coluna: "" for coluna in vendas[0]})
    # A cópia exata ajuda a testar a remoção de duplicatas.
    vendas.append(vendas[1].copy())
    return pd.DataFrame(vendas)


def criar_dados_pessoas() -> pd.DataFrame:
    """Monta cadastros fictícios com CPFs bons, ruins e repetidos."""
    cpf_ana = criar_cpf_valido("314159265")
    cpf_bruno_com_zero = criar_cpf_valido("001234567")
    cpf_carol = criar_cpf_valido("161803398")

    pessoas = [
        {
            "ID pessoa": " P-001 ",
            "Nome": "  Ana   Souza ",
            "CPF": formatar_cpf(cpf_ana),
            "Data de cadastro": "03/01/2025",
            "Cidade": " São Paulo ",
            "Estado": "sp",
            "Email": "ana.souza@exemplo.invalid",
        },
        {
            "ID pessoa": "P-002",
            "Nome": "BRUNO LIMA",
            "CPF": cpf_bruno_com_zero,  # O zero inicial precisa ser preservado.
            "Data de cadastro": "2025-01-12",
            "Cidade": "Campinas",
            "Estado": "SP",
            "Email": "bruno.lima@exemplo.invalid",
        },
        {
            "ID pessoa": "P-003",
            "Nome": "Carolina Dias",
            "CPF": formatar_cpf(criar_cpf_com_digito_invalido("141421356")),
            "Data de cadastro": "31/02/2025",  # Data impossível.
            "Cidade": "Curitiba",
            "Estado": "PR",
            "Email": "carol.dias@exemplo.invalid",
        },
        {
            "ID pessoa": "P-004",
            "Nome": "Marcos Oliveira",
            "CPF": "12.345.678",  # CPF incompleto.
            "Data de cadastro": "08/02/2025",
            "Cidade": "Recife",
            "Estado": "PE",
            "Email": "marcos.oliveira@exemplo.invalid",
        },
        {
            "ID pessoa": "P-005",
            "Nome": "",
            "CPF": formatar_cpf(cpf_ana),  # CPF repetido em outro cadastro.
            "Data de cadastro": "2025-02-20",
            "Cidade": "Santos",
            "Estado": "sp",
            "Email": "",  # Campo vazio para contar na qualidade.
        },
        {
            "ID pessoa": "P-006",
            "Nome": "  Rafael   Nunes ",
            "CPF": formatar_cpf(cpf_carol),
            "Data de cadastro": "data desconhecida",
            "Cidade": "",
            "Estado": "RJ",
            "Email": "rafael.nunes@exemplo.invalid",
        },
    ]

    # A linha vazia fica no meio para continuar visível após salvar o Excel.
    pessoas.insert(3, {coluna: "" for coluna in pessoas[0]})
    # A cópia exata ajuda a testar a remoção de duplicatas.
    pessoas.append(pessoas[1].copy())
    return pd.DataFrame(pessoas)


def salvar_excel_com_aba_de_instrucoes(
    dados: pd.DataFrame, caminho: Path, nome_aba: str
) -> None:
    """Salva os dados e uma segunda aba simples para praticar a escolha de aba."""
    instrucoes = pd.DataFrame(
        {
            "Sobre este arquivo": [
                "Dados totalmente fictícios para estudo.",
                "A aba de dados contém erros intencionais.",
                "A aba Instruções não deve ser tratada como tabela de registros.",
            ]
        }
    )
    with pd.ExcelWriter(caminho, engine="openpyxl") as escritor:
        dados.to_excel(escritor, sheet_name=nome_aba, index=False)
        instrucoes.to_excel(escritor, sheet_name="Instruções", index=False)


def gerar_arquivos(pasta_saida: Path) -> list[Path]:
    """Cria dois arquivos Excel e dois CSV com combinações diferentes."""
    pasta_saida.mkdir(parents=True, exist_ok=True)

    vendas = criar_dados_vendas()
    pessoas = criar_dados_pessoas()

    arquivos = [
        pasta_saida / "vendas_teste.xlsx",
        pasta_saida / "pessoas_teste.xlsx",
        pasta_saida / "vendas_ponto_virgula_latin1.csv",
        pasta_saida / "pessoas_virgula_utf8.csv",
    ]

    salvar_excel_com_aba_de_instrucoes(vendas, arquivos[0], "Vendas")
    salvar_excel_com_aba_de_instrucoes(pessoas, arquivos[1], "Pessoas")

    # Este CSV usa ponto e vírgula e Latin-1, comum em algumas planilhas brasileiras.
    vendas.to_csv(arquivos[2], index=False, sep=";", encoding="latin-1")

    # Este CSV usa vírgula e UTF-8, uma combinação comum em outras fontes.
    pessoas.to_csv(arquivos[3], index=False, sep=",", encoding="utf-8")

    return arquivos


def main() -> None:
    """Lê opções da linha de comando e mostra onde os exemplos foram salvos."""
    pasta_projeto = Path(__file__).resolve().parents[1]
    pasta_padrao = pasta_projeto / "dados" / "entrada"

    analisador = argparse.ArgumentParser(
        description="Gera arquivos fictícios para estudar limpeza de planilhas."
    )
    analisador.add_argument(
        "--pasta-saida",
        type=Path,
        default=pasta_padrao,
        help="Pasta para salvar os arquivos (padrão: dados/entrada do projeto).",
    )
    argumentos = analisador.parse_args()

    arquivos = gerar_arquivos(argumentos.pasta_saida.expanduser().resolve())
    print("Arquivos fictícios gerados:")
    for arquivo in arquivos:
        print(f"- {arquivo}")


def criar_propostas():
    """Valores de exemplo, em reais, para comparar compras à vista e parceladas."""
    return pd.DataFrame([
        ["02/01/2025", "Horizonte", "Cadeira", 1000, 100, 10, 110],
        ["06/02/2025", "Pomar", "Cadeira", 1000, 0, 10, 105],
        ["11/03/2025", "Pomar", "Bancada", 1500, 0, 6, 250],
        ["21/03/2025", "Horizonte", "Bancada", 1450, 0, 6, 260],
        ["10/04/2025", "Alameda", "Armário", 1800, 400, 8, 195],
    ], columns=["Data", "Fornecedor", "Produto", "Preço à vista", "Entrada", "Parcelas", "Valor da parcela"])


def criar_precos():
    """Compara o mesmo item em datas diferentes, inclusive quando há uma queda."""
    return pd.DataFrame([
        [f"01/{mes:02d}/2025", empresa, item, "un", valor]
        for empresa, item, precos in (("Horizonte", "Cadeira", [100, 105, 115]),
                                     ("Pomar", "Cadeira", [120, 119, 108]),
                                     ("Horizonte", "Bancada", [200, 200, 200]))
        for mes, valor in enumerate(precos, 1)
    ], columns=["Data", "Fornecedor", "Produto", "Unidade", "Preço unitário"])


def criar_juros():
    return pd.DataFrame([
        ["01/01/2025", "Simples", 1000, "2%", 3],
        ["01/02/2025", "Composto", 1000, "2%", 3],
        ["01/03/2025", "Simples", 1200, "1,5%", 4],
        ["01/04/2025", "Composto", 1500, "1%", 6],
    ], columns=["Data", "Regime", "Capital", "Taxa", "Períodos"])


if __name__ == "__main__":
    main()
