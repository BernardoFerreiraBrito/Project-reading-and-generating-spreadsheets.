"""Prepara as três bases fictícias dos painéis sem abrir a janela do app."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from app import AplicativoPlanilhas, sugerir_tipo
from scripts.gerar_dados_teste import criar_dados_pessoas, criar_dados_vendas


def criar_lancamentos() -> pd.DataFrame:
    """Um lançamento por categoria e mês, com o mínimo de erros para estudar."""
    categorias = ["Cursos", "Livros", "Transporte", "Materiais", "Eventos"]
    # Cada linha representa um mês de janeiro a junho de 2025.
    valores = [
        [89000, 22550, 18000, 12590, 29000],
        [120000, 38000, 22010, 19000, 61000],
        [75000, 14500, 12500, 21500, 37500],
        [169990, 42000, 25000, 38000, 91000],
        [116000, 34000, 21000, 15000, 70500],
        [189000, 52000, 34000, 27790, 114000],
    ]
    linhas = []
    for mes, quantias in enumerate(valores, start=1):
        for indice, centavos in enumerate(quantias):
            # O CSV contém preços em texto para exercitar a conversão do app.
            reais, centavos_restantes = divmod(centavos, 100)
            parte_inteira = f"{reais:,}".replace(",", ".")
            preco = f"R$ {parte_inteira},{centavos_restantes:02d}"
            linhas.append(
                {
                    "ID": f"L-{len(linhas) + 1:03d}",
                    "Categoria": categorias[indice],
                    "Data": f"{3 + 5 * indice:02d}/{mes:02d}/2025",
                    "Valor": preco,
                }
            )
    # As cinco pendências ficam em linhas diferentes para facilitar a conferência.
    linhas[7]["Data"] = "31/02/2025"
    linhas[18]["Data"] = "31/04/2025"
    linhas[3]["Valor"] = ""
    linhas[21]["Valor"] = ""
    linhas[12]["Categoria"] = ""
    return pd.DataFrame(linhas)


class LimpezaSemJanela:
    """Reutiliza a limpeza do app e substitui apenas os controles da janela."""

    _valor_vazio = staticmethod(AplicativoPlanilhas._valor_vazio)
    # Usa a mesma etapa final que a prévia do aplicativo, sem abrir a interface.
    _receber_limpeza = AplicativoPlanilhas._receber_limpeza

    def __init__(self, planilha: pd.DataFrame, arquivo: str):
        self.dados = planilha
        self.arquivos_ativos = [arquivo]
        self.origens_linha = {}
        self.caminho_exportado = None
        self.tipos_colunas = {nome: sugerir_tipo(nome) for nome in planilha.columns}
        # Uma caixa marcada devolve True quando o aplicativo chama get().
        marcada = Mock()
        marcada.get.return_value = True
        self.colunas_escolhidas = dict.fromkeys(planilha.columns, marcada)
        opcoes = (
            "tirar_espacos", "remover_vazias", "remover_duplicadas",
            "padronizar_nomes", "tratar_cpf", "padronizar_datas", "converter_valores",
        )
        self.opcoes_limpeza = dict.fromkeys(opcoes, marcada)
        self.botao_exportar = Mock()
        self.botao_relatorio = Mock()
        self.mensagem = Mock()
        self._mostrar_previa = Mock()

    def _caminho_atual(self) -> str:
        return self.arquivos_ativos[0]

    def gerar_excel(self, destino: Path) -> None:
        with patch("app.messagebox.showinfo"):
            AplicativoPlanilhas.limpar_dados(self)

        indicadores = {
            "Linhas exportadas": len(self.dados_limpos),
            **{
                nome.replace("_", " ").capitalize(): contagem
                for nome, contagem in self.resumo_limpeza.items()
            },
        }
        resumo = pd.DataFrame(indicadores.items(), columns=["Indicador", "Resultado"])
        problemas = pd.DataFrame(
            self.linhas_problema,
            columns=["arquivo", "linha", "coluna", "problema", "valor_original"],
        )
        with pd.ExcelWriter(destino, engine="openpyxl") as escritor:
            self.dados_limpos.to_excel(escritor, sheet_name="Dados limpos", index=False)
            resumo.to_excel(escritor, sheet_name="Resumo", index=False, startrow=3)
            problemas.to_excel(escritor, sheet_name="Linhas com problema", index=False)
        AplicativoPlanilhas._aplicar_estilo_excel(self, destino)


def main() -> None:
    entrada = RAIZ / "dados" / "entrada"
    saida = RAIZ / "dados" / "saida"
    entrada.mkdir(parents=True, exist_ok=True)
    saida.mkdir(parents=True, exist_ok=True)
    # Os exemplos são sempre calculados em memória, sem ler dados do usuário.
    with TemporaryDirectory() as pasta:
        temporaria = Path(pasta)
        csv = temporaria / "generico_teste.csv"
        criar_lancamentos().to_csv(csv, index=False, sep=";", encoding="utf-8-sig")
        lancamentos = pd.read_csv(csv, sep=";", dtype=str, keep_default_na=False)
        vendas = temporaria / "dados_limpos.xlsx"
        pessoas = temporaria / "pessoas_limpos.xlsx"
        generico = temporaria / "generico_limpos.xlsx"
        LimpezaSemJanela(criar_dados_vendas(), "vendas_teste.xlsx").gerar_excel(vendas)
        LimpezaSemJanela(criar_dados_pessoas(), "pessoas_teste.xlsx").gerar_excel(pessoas)
        LimpezaSemJanela(lancamentos, csv.name).gerar_excel(generico)

        # O modo xb cria um arquivo novo e falha se o nome já estiver em uso.
        for arquivo, pasta_final in [(csv, entrada), (vendas, saida), (pessoas, saida), (generico, saida)]:
            destino = pasta_final / arquivo.name
            try:
                with arquivo.open("rb") as origem, destino.open("xb") as novo:
                    shutil.copyfileobj(origem, novo)
            except FileExistsError:
                print("Arquivo já existente preservado:", destino)
            else:
                print("Exemplo criado:", destino)


if __name__ == "__main__":
    main()
