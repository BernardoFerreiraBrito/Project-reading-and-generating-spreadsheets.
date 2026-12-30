"""Fase 3. A inspeção só lê arquivos. A execução exige a confirmação de cada item."""
from __future__ import annotations

import codecs
import csv
from datetime import datetime
import hashlib
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from scripts import perfis, series_sgs


def detectar_csv(caminho) -> tuple[str, str]:
    """Escolhe separador e codificação para a janela principal e para os lotes."""
    with Path(caminho).open("rb") as arquivo:
        bloco = arquivo.read(8192)
    try:
        # Um acento pode começar no último byte do bloco e terminar no próximo.
        decodificar = codecs.getincrementaldecoder("utf-8-sig")()
        amostra = decodificar.decode(bloco, final=len(bloco) < 8192)
        codificacao = "utf-8-sig"
    except UnicodeDecodeError:
        amostra = bloco.decode("latin-1")
        codificacao = "latin-1"
    try:
        separador = csv.Sniffer().sniff(amostra, delimiters=";,").delimiter
    except csv.Error:
        cabecalho = amostra.partition("\n")[0]
        separador = ";" if cabecalho.count(";") > cabecalho.count(",") else ","
    return separador, codificacao


class _Aviso(ValueError):
    """Somente mensagens controladas pelo aplicativo podem ir para o resumo."""


def _assinatura(caminho, perfil):
    """Detecta até trocas de conteúdo que mantêm o tamanho e a data do arquivo."""
    if caminho.is_symlink() or not caminho.is_file():
        raise _Aviso("Arquivo ausente ou substituído. Faça uma nova prévia.")
    marca = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            marca.update(bloco)
    return caminho, marca.digest(), perfil.get("aba", "")


def _ler(caminho, perfil, limite=None):
    # Lemos o cabeçalho como linha para não deixar o pandas esconder colunas
    # duplicadas com nomes como Total.1. Preservamos os zeros de identificadores.
    opcoes = dict(header=None, dtype=str, keep_default_na=False,
                  nrows=limite + 1 if limite is not None else None)
    if caminho.suffix.lower() == ".xlsx":
        with pd.ExcelFile(caminho, engine="openpyxl") as livro:
            aba = perfil.get("aba") or livro.sheet_names[0]
            if aba not in livro.sheet_names:
                raise _Aviso("A aba indicada pelo perfil não existe nesta planilha.")
            dados = pd.read_excel(livro, sheet_name=aba, **opcoes)
    else:
        sep, codificacao = detectar_csv(caminho)
        dados = pd.read_csv(caminho, sep=sep, encoding=codificacao, engine="python", **opcoes)
    if dados.empty or len(dados) == 1:
        raise _Aviso("Não há linhas de dados abaixo do cabeçalho.")
    colunas = dados.iloc[0].tolist()
    if any(not isinstance(c, str) or not c.strip() for c in colunas):
        raise _Aviso("Há uma coluna sem nome. Confira o cabeçalho.")
    if len(set(colunas)) != len(colunas):
        raise _Aviso("Existem cabeçalhos repetidos. Diferencie os nomes antes de continuar.")
    dados = dados.iloc[1:].reset_index(drop=True)
    dados.columns = colunas

    # A série é identificada antes de sugerir o mapa e antes de remover duplicatas.
    codigo = series_sgs.codigo_sgs(caminho)
    if codigo:
        dados.columns = [c.strip().casefold() for c in dados.columns]
        if len(colunas) != 2 or set(dados.columns) != {"data", "valor"}:
            raise _Aviso("O CSV do Banco Central precisa das colunas data e valor.")
        dados.insert(0, series_sgs.COLUNA, codigo)
        dados = dados[[series_sgs.COLUNA, "data", "valor"]]
    return dados


def _motivo(erro, lendo=True):
    # Exceções de bibliotecas podem conter caminhos inteiros e trechos das células.
    if isinstance(erro, _Aviso):
        return str(erro)
    if isinstance(erro, PermissionError):
        return "Acesso negado. Confira as permissões e feche o arquivo se estiver em uso."
    if isinstance(erro, FileNotFoundError):
        return "Arquivo ou pasta não encontrado. Faça outra prévia."
    if isinstance(erro, pd.errors.EmptyDataError):
        return "O arquivo está vazio."
    if isinstance(erro, (UnicodeError, pd.errors.ParserError, csv.Error)):
        return "Não foi possível ler o CSV. Confira separador, codificação e colunas."
    if lendo:
        return "Leitura falhou. Confira o formato e se o arquivo está íntegro e sem senha."
    return "Falha no processamento. Confira as regras, a pasta de saída e o espaço disponível."


def _inspecionar_arquivo(caminho, perfil):
    item = dict(caminho=caminho, colunas=[], amostra=pd.DataFrame(), mapa={},
                estado="Ignorado", motivo="", confirmado=False, _assinatura=None)
    if caminho.is_symlink() or not caminho.is_file():
        item["motivo"] = "Atalho ou item que não é um arquivo comum."
    elif caminho.name.startswith(("~", ".")):
        item["motivo"] = "Arquivo temporário ou oculto."
    elif caminho.suffix.lower() not in {".csv", ".xlsx"}:
        item["motivo"] = "Formato fora do lote. São aceitos CSV e XLSX."
    else:
        try:
            assinatura = _assinatura(caminho, perfil)
            amostra = _ler(caminho, perfil, limite=5)
            colunas = list(amostra.columns)
            mapa = perfis.sugerir_mapa(perfil, colunas)
            item.update(colunas=colunas, amostra=amostra, mapa=mapa, _assinatura=assinatura)
            try:
                perfis.validar_mapa(perfil, colunas, mapa)
            except ValueError:
                item.update(estado="Revisar", motivo="Confira os campos ausentes ou ambíguos.")
            else:
                mudou = any(mapa.get(c) != c for c in perfil["selecionadas"])
                if mudou:
                    item.update(estado="Revisar", motivo="Confirme os nomes sugeridos para as colunas.")
                else:
                    item.update(estado="Pronto", motivo="Confira a amostra antes de confirmar.")
        except Exception as erro:
            item.update(estado="Erro", motivo=_motivo(erro))
    return item


def inspecionar(pasta, perfil, notificar=None, cancelar=None) -> list[dict]:
    """Lista o primeiro nível da pasta. Nenhum arquivo é gravado nesta etapa."""
    pasta = Path(pasta).resolve()
    arquivos = sorted((p for p in pasta.iterdir() if not p.is_dir()),
                      key=lambda p: p.name.casefold())
    itens = []
    for numero, caminho in enumerate(arquivos, start=1):
        if cancelar and cancelar():
            break
        itens.append(_inspecionar_arquivo(caminho, perfil))
        if notificar:
            notificar(numero, len(arquivos))
    return itens


def _nova_pasta(destino):
    base = Path(destino).resolve()
    base.mkdir(parents=True, exist_ok=True)
    nome = datetime.now().strftime("Lote_%Y%m%d_%H%M%S_%f")
    pasta = base / nome
    pasta.mkdir(exist_ok=False)
    return pasta


def _reservar_nome(pasta, caminho):
    # Janeiro.csv e Janeiro.xlsx são entradas diferentes, ambas geram Excel.
    base = caminho.stem[:75].rstrip(". ") or "Planilha"
    nome = pasta / f"{base}_limpo.xlsx"
    numero = 2
    while nome.exists():
        nome = pasta / f"{base}_limpo_{numero}.xlsx"
        numero += 1
    return nome


def _preparar(item, perfil):
    caminho = item["caminho"]
    assinatura = item.get("_assinatura")
    if not assinatura or assinatura != _assinatura(caminho, perfil):
        raise _Aviso("Arquivo ou aba mudou após a prévia. Confira novamente.")
    dados = _ler(caminho, perfil)
    if list(dados.columns) != item["colunas"] or assinatura != _assinatura(caminho, perfil):
        raise _Aviso("Arquivo mudou durante a leitura. Faça outra prévia.")
    try:
        perfis.validar_mapa(perfil, item["colunas"], item["mapa"])
        return perfis.aplicar_mapa(dados, perfil, item["mapa"])
    except ValueError as erro:
        raise _Aviso("Confirme as correspondências e os campos obrigatórios do perfil.") from erro


def _gravar(dados, perfil, caminho, pasta, processar):
    # Se a limpeza parar no meio, o Excel incompleto não aparece na pasta final.
    saida = _reservar_nome(pasta, caminho)
    with TemporaryDirectory(dir=pasta) as temporaria:
        novo = Path(temporaria) / "novo.xlsx"
        contagens = processar(dados, perfil, caminho, novo)
        linhas = int(contagens["linhas"])
        ocorrencias = int(contagens["ocorrencias"])
        with novo.open("rb") as origem, saida.open("xb") as destino:
            try:
                copyfileobj(origem, destino)
                destino.flush()
            except OSError:
                destino.close()
                saida.unlink(missing_ok=True)
                raise
    return saida, linhas, ocorrencias


def _formatar(aba):
    aba.sheet_view.showGridLines = False
    for linha in aba:
        numero = linha[0].row
        cabecalho = numero == 1
        cor = "006B56" if cabecalho else ("E6F5F3" if numero % 2 == 0 else "FFFFFF")
        for celula in linha:
            celula.fill = PatternFill("solid", fgColor=cor)
            celula.font = Font(name="Calibri", color="FFFFFF" if cabecalho else "163343", bold=cabecalho)
            celula.alignment = Alignment(vertical="center", wrap_text=True)
        aba.row_dimensions[numero].height = 25 if cabecalho else 36


def _salvar_resumo(pasta, resultados):
    """Só inclui nomes locais e contagens. Não copia caminhos ou valores de células."""
    livro = Workbook()
    livro.properties.creator = "Task automation project"
    aba = livro.active
    aba.title = "Resultado por arquivo"
    aba.freeze_panes = "A2"
    aba.append(["Arquivo", "Estado", "Linhas", "Ocorrências", "Saída", "Observação"])
    for numero, resultado in enumerate(resultados, start=2):
        saida = resultado["saida"]
        aba.append([resultado["caminho"].name, resultado["estado"], resultado["linhas"],
                    resultado["ocorrencias"], saida.name if saida else "", resultado["motivo"]])
        # Um nome começando por '=' também deve ser exibido como texto no Excel.
        for coluna in (1, 5):
            aba.cell(numero, coluna).data_type = "s"
    for letra, largura in zip("ABCDEF", (38, 17, 12, 16, 39, 66)):
        aba.column_dimensions[letra].width = largura
    _formatar(aba)
    aba.auto_filter.ref = aba.dimensions

    geral = livro.create_sheet("Visão geral")
    geral.column_dimensions["A"].width = 33
    geral.column_dimensions["B"].width = 16
    geral.append(["Indicador", "Quantidade"])
    geral.append(["Arquivos na prévia", len(resultados)])
    for estado, nome in (("Concluído", "Concluídos"), ("Erro", "Com erro"),
                         ("Ignorado", "Ignorados"), ("Cancelado", "Cancelados")):
        geral.append([nome, sum(r["estado"] == estado for r in resultados)])
    geral.append(["Linhas exportadas", sum(r["linhas"] for r in resultados)])
    geral.append(["Ocorrências", sum(r["ocorrencias"] for r in resultados)])
    _formatar(geral)
    caminho = pasta / "Resumo_do_lote.xlsx"
    with caminho.open("xb") as arquivo:
        livro.save(arquivo)
    return caminho


def executar(entradas, perfil, destino, processar, notificar=None, cancelar=None) -> list[dict]:
    """Usa somente os mapas confirmados e lê novamente um arquivo por vez."""
    resultados = []
    pasta = None
    cancelado = False
    for i, item in enumerate(entradas, start=1):
        caminho = item["caminho"]
        resultado = dict(caminho=caminho, estado="Ignorado", motivo="", saida=None,
                         linhas=0, ocorrencias=0, resumo=None, aviso_resumo="")
        cancelado = cancelado or bool(cancelar and cancelar())
        if item["estado"] in {"Ignorado", "Erro"}:
            resultado.update(estado=item["estado"], motivo=item["motivo"])
        elif cancelado:
            resultado.update(estado="Cancelado", motivo="Lote interrompido antes deste arquivo.")
        elif item.get("confirmado") is not True:
            resultado["motivo"] = "Não confirmado na prévia."
        else:
            lendo = True
            try:
                dados = _preparar(item, perfil)
                lendo = False
                if pasta is None:
                    pasta = _nova_pasta(destino)
                saida, linhas, ocorrencias = _gravar(dados, perfil, caminho, pasta, processar)
                motivo = "Confira a aba de problemas no Excel." if ocorrencias else "Arquivo criado."
                resultado.update(estado="Concluído", motivo=motivo, saida=saida,
                                 linhas=linhas, ocorrencias=ocorrencias)
            except Exception as erro:
                resultado.update(estado="Erro", motivo=_motivo(erro, lendo))
        resultados.append(resultado)
        if notificar:
            notificar(i, len(entradas))
    if pasta is not None:
        try:
            caminho = _salvar_resumo(pasta, resultados)
            for resultado in resultados:
                resultado["resumo"] = caminho
        except Exception:
            for resultado in resultados:
                resultado["aviso_resumo"] = "Não foi possível gravar o resumo. Confira os resultados na tela."
    return resultados
