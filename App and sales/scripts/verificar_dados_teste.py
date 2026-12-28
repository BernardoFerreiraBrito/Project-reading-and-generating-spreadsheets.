"""Confere os arquivos fictícios gerados na etapa 1."""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd


def cpf_valido(cpf: str) -> bool:
    """Valida os dois dígitos verificadores de um CPF fictício."""
    digitos = "".join(caractere for caractere in str(cpf) if caractere.isdigit())
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False

    def calcular(base: str, pesos: range) -> str:
        soma = sum(int(digito) * peso for digito, peso in zip(base, pesos))
        resto = soma % 11
        return str(0 if resto < 2 else 11 - resto)

    primeiro = calcular(digitos[:9], range(10, 1, -1))
    segundo = calcular(digitos[:9] + primeiro, range(11, 1, -1))
    return digitos[-2:] == primeiro + segundo


def verificar() -> None:
    """Lê os quatro arquivos e verifica os casos de estudo esperados."""
    pasta = Path(__file__).resolve().parents[1] / "dados" / "entrada"
    esperados = [
        "vendas_teste.xlsx",
        "pessoas_teste.xlsx",
        "vendas_ponto_virgula_latin1.csv",
        "pessoas_virgula_utf8.csv",
    ]

    for nome in esperados:
        caminho = pasta / nome
        assert caminho.exists(), f"Arquivo não encontrado: {caminho}"
        assert caminho.stat().st_size > 0, f"Arquivo vazio: {caminho}"

    vendas_xlsx = pd.read_excel(
        pasta / "vendas_teste.xlsx", sheet_name="Vendas", dtype=str, keep_default_na=False
    )
    pessoas_xlsx = pd.read_excel(
        pasta / "pessoas_teste.xlsx", sheet_name="Pessoas", dtype=str, keep_default_na=False
    )
    vendas_csv = pd.read_csv(
        pasta / "vendas_ponto_virgula_latin1.csv",
        sep=";", encoding="latin-1", dtype=str, keep_default_na=False,
    )
    pessoas_csv = pd.read_csv(
        pasta / "pessoas_virgula_utf8.csv",
        sep=",", encoding="utf-8", dtype=str, keep_default_na=False,
    )

    # Confirma que as pastas de trabalho oferecem as duas abas planejadas.
    assert pd.ExcelFile(pasta / "vendas_teste.xlsx").sheet_names == ["Vendas", "Instruções"]
    assert pd.ExcelFile(pasta / "pessoas_teste.xlsx").sheet_names == ["Pessoas", "Instruções"]

    # Confirma a mistura de dados corretos e problemas intencionais.
    assert len(vendas_xlsx) == 9, "A planilha de vendas deveria ter 9 linhas, incluindo vazia e repetida."
    assert len(pessoas_xlsx) == 8, "A planilha de pessoas deveria ter 8 linhas, incluindo vazia e repetida."
    assert (vendas_xlsx["Data da venda"] == "31/02/2025").any(), "Faltou a data impossível de teste."
    assert (vendas_xlsx["Valor unitário"] == "R$ -").any(), "Faltou o valor não conversível."
    assert (vendas_xlsx["ID venda"] == "V-002").sum() == 2, "Faltou a linha duplicada de vendas."
    assert (pessoas_xlsx["ID pessoa"] == "P-002").sum() == 2, "Faltou a linha duplicada de pessoas."

    # O CPF começa com zero e precisa continuar como texto depois da leitura.
    cpf_com_zero = pessoas_csv.loc[pessoas_csv["ID pessoa"] == "P-002", "CPF"].iloc[0]
    assert cpf_com_zero.startswith("00") and len(cpf_com_zero) == 11, "O zero inicial do CPF se perdeu."

    cpfs = pessoas_xlsx["CPF"].tolist()
    assert any(cpf_valido(cpf) for cpf in cpfs), "Não encontramos CPF válido para testar."
    assert any(cpf and not cpf_valido(cpf) for cpf in cpfs), "Não encontramos CPF inválido para testar."

    # Sniffer confirma que o separador CSV é identificável pelo conteúdo.
    with (pasta / "vendas_ponto_virgula_latin1.csv").open("r", encoding="latin-1", newline="") as arquivo:
        assert csv.Sniffer().sniff(arquivo.read(2048), delimiters=";,").delimiter == ";"
    with (pasta / "pessoas_virgula_utf8.csv").open("r", encoding="utf-8", newline="") as arquivo:
        assert csv.Sniffer().sniff(arquivo.read(2048), delimiters=";,").delimiter == ","

    assert len(vendas_csv) == len(vendas_xlsx)
    assert len(pessoas_csv) == len(pessoas_xlsx)
    print("Verificação concluída: os 4 arquivos foram gerados e passaram nas conferências.")
    print("Incluem abas extras, CSVs com separadores/codificações diferentes, CPF com zero inicial,")
    print("CPFs válidos e inválidos, datas impossíveis, valores ruins, linhas vazias e duplicadas.")


if __name__ == "__main__":
    verificar()
