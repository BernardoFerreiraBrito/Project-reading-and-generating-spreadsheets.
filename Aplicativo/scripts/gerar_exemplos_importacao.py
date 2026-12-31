"""Gera a mesma base fictícia para conferir quatro caminhos de importação."""
from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
from shutil import copyfileobj
import sqlite3
from tempfile import TemporaryDirectory

import pandas as pd

if __package__:
    from .gerar_dados_teste import criar_dados_pessoas, criar_dados_vendas
else:
    from gerar_dados_teste import criar_dados_pessoas, criar_dados_vendas


def gerar(pasta: str | Path) -> list[Path]:
    """Cria quatro arquivos em uma pasta local, sem substituir cópias anteriores."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = [pasta / f"exemplo.{ext}" for ext in ("xlsx", "csv", "json", "sqlite3")]
    for arquivo in arquivos:
        if arquivo.exists() or arquivo.is_symlink():
            raise FileExistsError(f"O arquivo {arquivo.name} já existe. Escolha outra pasta.")

    # Uma única fonte evita que uma correção em um formato mude os resultados dos demais.
    tabelas = {"Vendas": criar_dados_vendas(), "Pessoas": criar_dados_pessoas()}
    with TemporaryDirectory() as temporaria:
        excel, csv, documento, banco = [Path(temporaria) / a.name for a in arquivos]
        with pd.ExcelWriter(excel, engine="openpyxl") as escritor:
            for nome, dados in tabelas.items():
                dados.to_excel(escritor, sheet_name=nome, index=False)

        # O CSV comporta só uma tabela. Use Vendas para comparar os quatro arquivos.
        tabelas["Vendas"].to_csv(csv, sep=";", index=False, encoding="utf-8-sig")

        # JSON e SQLite têm um valor próprio para dados ausentes. O restante
        # continua como texto, inclusive o CPF que começa com dois zeros.
        tabelas_nulas = {nome: dados.astype(object).replace("", None)
                         for nome, dados in tabelas.items()}
        listas = {nome: dados.to_dict(orient="records") for nome, dados in tabelas_nulas.items()}
        documento.write_text(json.dumps(listas, ensure_ascii=False, indent=2, allow_nan=False),
                             encoding="utf-8")
        with closing(sqlite3.connect(banco)) as conexao:
            for nome, dados in tabelas_nulas.items():
                dados.to_sql(nome, conexao, index=False, if_exists="fail")

        # Só copiamos os arquivos prontos. O modo "xb" também protege um arquivo
        # que alguém tenha criado enquanto os exemplos estavam sendo preparados.
        for destino in arquivos:
            with (Path(temporaria) / destino.name).open("rb") as origem, destino.open("xb") as novo:
                copyfileobj(origem, novo)
    return arquivos


def gerar_textos(pasta):
    """Duas cópias da mesma loja. 3 × 2,50 + 4 × 3,00 = 19,50."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    colunas = ["ID venda", "Data da venda", "Produto", "Qtde", "Valor unitário", "Observação"]
    primeira = ["001", "12/01/2025", "Lápis", "3", "2,50", 'Azul | caixa, tamanho "P"']
    segunda = ["002", "14/02/2025", "Café", "4", "3,00", "Entrega\nna loja"]
    loja = pd.DataFrame([primeira, [""] * len(colunas), segunda, primeira], columns=colunas)
    arquivos = []
    for extensao, sep, codigo in (("txt", "|", "latin-1"), ("tsv", "\t", "utf-8-sig")):
        caminho = pasta / f"loja.{extensao}"
        loja.to_csv(caminho, mode="x", sep=sep, encoding=codigo, index=False, lineterminator="\n")
        arquivos.append(caminho)
    return arquivos


if __name__ == "__main__":
    entrada = Path(__file__).resolve().parents[1] / "dados" / "entrada"
    pasta = entrada / f"Importacao_{datetime.now():%Y%m%d_%H%M%S_%f}"
    for arquivo in gerar(pasta):
        print(arquivo)
    print("Abra uma cópia por vez. Após limpar, confira 7 vendas e R$ 6.058,60.")
    print("Na tabela Pessoas, confira 6 cadastros após a limpeza.")
    for arquivo in gerar_textos(pasta / "Textos"):
        print(arquivo)
    print("Em loja.txt e loja.tsv, confira 2 vendas e R$ 19,50 por arquivo.")
