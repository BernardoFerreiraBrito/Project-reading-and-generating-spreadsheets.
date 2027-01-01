"""Verifica o visual do Excel exportado usando somente dados fictícios."""

from __future__ import annotations

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pandas as pd
from openpyxl import load_workbook

PASTA_PROJETO = Path(__file__).resolve().parents[1]
if str(PASTA_PROJETO) not in sys.path:
    sys.path.insert(0, str(PASTA_PROJETO))

from app import AplicativoPlanilhas


def verificar_estilo() -> None:
    """Cria um Excel temporário e confere cores, filtros e painéis congelados."""
    dados = pd.DataFrame(
        {
            "Produto": ["Café fictício", "Caneta fictícia"],
            "Valor": [12.5, 3.75],
            "CPF": ["000.000.000-00", "111.111.111-11"],
            "CPF_valido": [False, False],
            "CPF_repetido": [False, True],
        }
    )
    resumo = pd.DataFrame(
        {
            "Indicador": ["Linhas exportadas", "CPFs inválidos"],
            "Resultado": [2, 2],
        }
    )
    problemas = pd.DataFrame(
        {
            "arquivo": ["pessoas_ficticias.xlsx"],
            "linha": [2],
            "coluna": ["CPF"],
            "problema": ["CPF inválido"],
            "valor_original": ["00000000000"],
        }
    )

    # Usa uma pasta temporária para não deixar arquivos de teste no projeto.
    with TemporaryDirectory() as pasta_temporaria:
        caminho = Path(pasta_temporaria) / "exportacao_ficticia.xlsx"
        with pd.ExcelWriter(caminho, engine="openpyxl") as escritor:
            dados.to_excel(escritor, index=False, sheet_name="Dados limpos")
            resumo.to_excel(escritor, index=False, sheet_name="Resumo", startrow=3)
            problemas.to_excel(escritor, index=False, sheet_name="Linhas com problema")

        # O formatador só precisa dos tipos e dos arquivos para montar o resumo.
        contexto = SimpleNamespace(
            tipos_colunas={"Produto": "Produto", "Valor": "Valor", "CPF": "CPF"},
            arquivos_ativos=["pessoas_ficticias.xlsx"],
        )
        AplicativoPlanilhas._aplicar_estilo_excel(contexto, caminho)

        livro = load_workbook(caminho)
        aba_dados = livro["Dados limpos"]
        aba_resumo = livro["Resumo"]
        aba_problemas = livro["Linhas com problema"]

        assert aba_dados["A1"].fill.fgColor.rgb.endswith("008F5A")
        assert aba_dados.freeze_panes == "A2"
        assert aba_dados.auto_filter.ref == "A1:E3"
        assert '"R$"' in aba_dados["B2"].number_format
        # A validade recebe os destaques de certo e errado. A coluna de
        # repetição é apenas informativa, sem alerta de inconsistência.
        regras = {
            str(intervalo.sqref): {formula for regra in intervalo.rules for formula in regra.formula}
            for intervalo in aba_dados.conditional_formatting
        }
        assert regras["D2:D3"] == {"D2=TRUE", "AND(ISLOGICAL(D2),D2=FALSE)"}
        assert regras["A2:E3"] == {"MOD(ROW(),2)=0"}
        assert "E2:E3" not in regras
        assert aba_resumo["A1"].value == "RESUMO DA LIMPEZA"
        assert aba_resumo.freeze_panes == "A5"
        assert aba_problemas.freeze_panes == "A2"
        assert aba_problemas.auto_filter.ref == "A1:E2"
        assert aba_problemas["D2"].fill.fgColor.rgb.endswith("FCE4D6")

        print("Verificação concluída: cores, abas, filtros e painéis estão configurados.")


if __name__ == "__main__":
    verificar_estilo()
