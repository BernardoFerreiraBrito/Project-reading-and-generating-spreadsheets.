"""Prepara uma cópia local e personalizável do painel de Vendas no Windows."""
import json
from pathlib import Path
import re
import shutil
from zipfile import BadZipFile

RAIZ = Path(__file__).resolve().parents[1]
MODELO = RAIZ / "modelos" / "vendas"
PLANILHA = RAIZ / "dados" / "saida" / "dados_limpos.xlsx"
CAMPOS = ["ID venda", "Data da venda", "Produto", "Vendedor", "UF", "Quantidade", "Total"]

# Mude os valores abaixo para criar outra versão. Salve o arquivo e execute de novo.
TITULO = "Painel de vendas"
CORES = {
    "ciano": "#28E3EB",   # Faturamento e linha mensal
    "lilas": "#B497FF",   # Produtos
    "menta": "#43E3B3",   # Vendedores e ticket médio
    "laranja": "#FFB260", # Avisos
}
PADRAO = dict(ciano="#28E3EB", lilas="#B497FF", menta="#43E3B3", laranja="#FFB260")


def conferir_planilha():
    """Apenas lê os títulos. A planilha original permanece intacta."""
    if not PLANILHA.is_file():
        raise ValueError("Exporte primeiro as vendas pelo aplicativo para " + str(PLANILHA))
    # O gerador também pode ser usado com o Python do Windows, fora do ambiente do app.
    # Nesse caso, o próprio Power Query confere os cabeçalhos na atualização.
    try:
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
    except ModuleNotFoundError as erro:
        if erro.name != "openpyxl":
            raise
        print("O Power BI vai conferir as colunas ao atualizar.")
        return
    try:
        livro = load_workbook(PLANILHA, read_only=True, data_only=True)
    except InvalidFileException as erro:
        raise ValueError("Confira se o arquivo exportado é uma pasta de trabalho Excel.") from erro
    try:
        if "Dados limpos" not in livro.sheetnames:
            raise ValueError("Falta a aba Dados limpos. Use o Excel gerado pelo aplicativo.")
        primeira = next(livro["Dados limpos"].values, ())
        ausentes = [campo for campo in CAMPOS if campo not in primeira]
        if ausentes:
            print("Atenção! Confira as colunas ausentes na planilha:", ", ".join(ausentes))
    finally:
        livro.close()


def proxima_pasta():
    """Nunca substitui um projeto que já contém as suas edições."""
    numero = 1
    while (RAIZ / "local" / f"v{numero}").exists():
        numero += 1
    return RAIZ / "local" / f"v{numero}"


def montar():
    conferir_planilha()
    if set(CORES) != set(PADRAO) or any(not re.fullmatch(r"#[a-fA-F0-9]{6}", x) for x in CORES.values()):
        raise ValueError("Use quatro cores no formato #28E3EB. Mantenha os nomes em CORES.")
    if not TITULO.strip() or len(TITULO) > 18:
        raise ValueError("Escolha um título com 1 a 18 caracteres para caber no cabeçalho.")
    personalizar = CORES != PADRAO or TITULO != "Painel de vendas"
    if personalizar:
        # Só precisamos de Pillow ao redesenhar os fundos.
        from fundos_vendas import gerar_fundos

    pasta = proxima_pasta()
    shutil.copytree(MODELO, pasta, ignore=shutil.ignore_patterns(".pbi", "*.abf", "*.pbix"))
    # O caminho do computador aparece apenas na cópia de trabalho, ignorada pelo Git.
    consulta = pasta / "Vendas.SemanticModel" / "definition" / "expressions.tmdl"
    texto = consulta.read_text(encoding="utf-8-sig")
    caminho = str(PLANILHA).replace("#(", "#(#)(")
    if "__PLANILHA__" not in texto:
        raise ValueError("Use o modelo original de modelos/vendas, com o marcador __PLANILHA__.")
    consulta.write_text(texto.replace("__PLANILHA__", caminho), encoding="utf-8")

    if personalizar:
        relatorio = pasta / "Vendas.Report"
        recursos = relatorio / "StaticResources" / "RegisteredResources"
        gerar_fundos(recursos, TITULO, CORES)
        # Troca os tons dos gráficos e do tema, preservando as medidas e os campos.
        troca = {PADRAO[chave]: cor for chave, cor in CORES.items()}
        arquivos = list((relatorio / "definition").rglob("visual.json")) + [recursos / "Noite.json"]
        for arquivo in arquivos:
            texto = arquivo.read_text(encoding="utf-8-sig")
            texto = re.sub(r"#[0-9A-Fa-f]{6}", lambda m: troca.get(m[0].upper(), m[0]), texto)
            json.loads(texto)  # Confere a estrutura antes de gravar a cópia.
            arquivo.write_text(texto, encoding="utf-8")

    return pasta / "Vendas.pbip"


if __name__ == "__main__":
    try:
        projeto = montar()
        print("Abra este arquivo no Power BI Desktop e clique em Atualizar:")
        print(projeto)
        print("Para usar no aplicativo, salve uma cópia como Relatorio_Vendas.pbix em relatorios_power_bi.")
    except ModuleNotFoundError as erro:
        if erro.name != "PIL":
            raise
        raise SystemExit("Para personalizar o fundo, instale Pillow no Python selecionado no VS Code.")
    except (BadZipFile, ValueError, OSError) as erro:
        raise SystemExit(f"Não foi possível preparar o painel. {erro}") from erro
