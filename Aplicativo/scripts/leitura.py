"""Entrada comum para a janela, a união e os lotes. Nunca grava nos originais."""
import re
from decimal import Decimal
from pathlib import Path

import pandas as pd
from scripts.cenarios import TAXA, chave, significado
from scripts import delimitados, leitor_json, leitor_sqlite, blocos_excel

# Um único cadastro serve ao seletor de arquivos, ao gesto de arrastar e ao lote.
SQLITE = (".sqlite", ".sqlite3", ".db")
ESTRUTURADOS = {".json": leitor_json, **{ext: leitor_sqlite for ext in SQLITE}}
TEXTOS = (".csv", ".tsv", ".txt")
SEPARADORES = {"Automático": None, "Ponto e vírgula (;)": ";", "Vírgula (,)": ",",
               "Tabulação": "\t", "Barra vertical (|)": "|"}
EXTENSOES = (".xlsx", *TEXTOS, *ESTRUTURADOS)
FILTROS = [
    ("Todos os formatos aceitos", " ".join("*" + e for e in EXTENSOES)),
    ("Excel", "*.xlsx"), ("Texto delimitado", "*.csv *.tsv *.txt"), ("CSV", "*.csv"), ("JSON", "*.json"),
    ("Banco de dados SQLite", " ".join("*" + e for e in SQLITE)),
]


class ErroLeitura(ValueError):
    """Mensagem curta e compreensível que pode ser exibida também no lote."""


class EscolherArea(ErroLeitura):
    """Não deixe um rodapé ou outra tabela entrar sem conferência."""
    def __init__(self, aba, sugestoes):
        self.aba = aba
        self.sugestoes = sugestoes
        super().__init__("Confira a área dessa aba na janela principal com F7. "
                         "Para o lote, exporte primeiro uma cópia de cada tabela.")


def listar_tabelas(caminho):
    """O mesmo menu exibe abas do Excel, tabelas do SQLite ou listas do JSON."""
    extensao = Path(caminho).suffix.casefold()
    if extensao in TEXTOS:
        return []
    if extensao == ".xlsx":
        with pd.ExcelFile(caminho, engine="openpyxl") as livro:
            nomes = livro.sheet_names
    elif extensao in ESTRUTURADOS:
        try:
            nomes = ESTRUTURADOS[extensao].listar_tabelas(caminho)
        except ValueError as erro:
            raise ErroLeitura(str(erro)) from erro
    else:
        raise ErroLeitura("Use Excel (.xlsx), CSV, TSV, TXT, JSON ou um arquivo SQLite (.sqlite, .sqlite3 ou .db).")
    if not nomes or any(not n.strip() or not n.isprintable() for n in nomes):
        raise ErroLeitura("Confira os nomes das abas ou tabelas. Use nomes visíveis e sem quebras de linha.")
    return nomes


def _selecionar(nomes, aba, permitir_primeira):
    """Na união, evite escolher outra tabela por engano quando há várias opções."""
    if aba in nomes:
        return aba
    if permitir_primeira:
        if len(nomes) == 1:
            return nomes[0]
        raise ErroLeitura("Há várias tabelas. Abra o arquivo, escolha a tabela e tente juntar de novo.")
    if aba:
        raise ErroLeitura("A aba ou tabela indicada não existe neste arquivo. Confira o nome no perfil.")
    return nomes[0]


def origem_registro(caminho, tabela, indice, linhas_fisicas=()):
    """Em JSON e SQLite a referência é a posição do registro, a partir de um."""
    caminho = Path(caminho)
    if caminho.suffix.casefold() in ESTRUTURADOS:
        return {"arquivo": f"{caminho.name} [{tabela}]", "linha": indice + 1}
    # Uma célula entre aspas pode ocupar várias linhas no arquivo de texto.
    linha = linhas_fisicas[indice] if 0 <= indice < len(linhas_fisicas) else indice + 2
    return {"arquivo": caminho.name, "linha": linha}


def detectar_csv(caminho) -> tuple[str, str]:
    """Escolhe separador e codificação para a janela principal e para os lotes."""
    return delimitados.detectar(caminho)


def _conferir_formulas(caminho, livro, aba, limite):
    """Um resultado em branco pode ser uma fórmula que nunca foi calculada."""
    from openpyxl import load_workbook
    # O pandas usa os resultados armazenados pelo editor de planilhas.
    # Confira as fórmulas sem avaliá-las nem tocar no arquivo de origem.
    formulas = load_workbook(caminho, read_only=True, data_only=False, keep_links=False)
    try:
        valores = livro.book[aba].iter_rows(max_row=limite)
        for linha, resultados in zip(formulas[aba].iter_rows(max_row=limite), valores):
            for celula, resultado in zip(linha, resultados):
                if celula.data_type == "f" and resultado.value is None:
                    raise ErroLeitura(f"A fórmula em {celula.coordinate} está sem resultado gravado. "
                                      "Recalcule no editor de planilhas e salve uma cópia antes de importar.")
                if resultado.data_type == "e":
                    raise ErroLeitura(f"O Excel mostra um erro em {resultado.coordinate}. "
                                      "Confira o cálculo numa cópia antes de importar.")
    finally:
        formulas.close()


def ler_excel(livro, aba, **opcoes):
    """O Excel guarda 2% como 0,02. Preserve a unidade da taxa se houver formato percentual."""
    dados = pd.read_excel(livro, sheet_name=aba, **opcoes)
    if dados.empty:
        return dados
    cabecalho = opcoes.get("header", 0) is None
    nomes = list(dados.iloc[0] if cabecalho else dados.columns)
    taxas = {chave(n) for n in TAXA}
    from scripts.motor import sugerir_tipo
    indices = [i for i, nome in enumerate(nomes) if significado(nome) in taxas]
    valores = [i for i, nome in enumerate(nomes) if sugerir_tipo(nome) == "Valor"]
    codigos = [i for i, nome in enumerate(nomes) if set(chave(nome).split()) &
               {"cpf", "cnpj", "codigo", "cep", "id", "matricula", "sku"}]
    if indices or codigos or valores:
        linhas = livro.book[aba].iter_rows(min_row=2, max_row=len(dados) + 1 - int(cabecalho))
        for i, linha in enumerate(linhas, int(cabecalho)):
            for j in codigos:
                if j < len(linha):
                    celula = linha[j]
                    mascara = celula.number_format or ""
                    # Apenas os zeros explícitos na máscara justificam completar o código.
                    if set(chave(nomes[j]).split()) & {"cpf", "cnpj", "cep"}:
                        mascara = re.sub(r'["./\s\\-]', "", mascara)
                    if (isinstance(celula.value, int) and celula.value >= 0
                            and not isinstance(celula.value, bool) and re.fullmatch(r"0{2,32}", mascara)):
                        dados.iat[i, j] = str(celula.value).zfill(len(mascara))
            for j in valores:
                if j < len(linha):
                    texto = blocos_excel.moeda_excel(linha[j])
                    if texto is not None:
                        dados.iat[i, j] = texto
            for j in indices:
                if j < len(linha):
                    celula = linha[j]
                    if isinstance(celula.value, (float, int)) and "%" in (celula.number_format or ""):
                        dados.iat[i, j] = f"{Decimal(str(celula.value))*100:f}%"
    return dados


def _conferir_colunas(colunas):
    if not len(colunas) or any(not isinstance(c, str) or not c.strip() for c in colunas):
        raise ErroLeitura("Há uma coluna sem nome. Confira os cabeçalhos na origem.")
    if len(set(colunas)) != len(colunas):
        raise ErroLeitura("Existem cabeçalhos repetidos. Diferencie os nomes antes de continuar.")
    if any(not c.isprintable() for c in colunas):
        raise ErroLeitura("Há um cabeçalho com caracteres de controle. Revise os nomes das colunas.")


def ler_arquivo(caminho, aba="", permitir_primeira=False, *, limite=None, separador=None, intervalo=None, conferir_areas=False):
    """Devolve a tabela e a descrição. O limite só é usado na conferência do lote."""
    extensao = Path(caminho).suffix.casefold()
    if extensao not in EXTENSOES:
        raise ErroLeitura("Selecione Excel (.xlsx), CSV, TSV, TXT, JSON ou SQLite.")
    if limite is not None and (type(limite) is not int or limite < 0):
        raise ErroLeitura("O limite da prévia deve ser um inteiro não negativo.")
    if extensao in ESTRUTURADOS:
        # O leitor valida o nome. Em uniões, só usamos outra tabela se for a única.
        if not aba or permitir_primeira:
            aba = _selecionar(listar_tabelas(caminho), aba, permitir_primeira)
        try:
            dados = ESTRUTURADOS[extensao].ler(caminho, aba, limite)
        except ValueError as erro:
            raise ErroLeitura(str(erro)) from erro
        _conferir_colunas(dados.columns)
        nome = "JSON" if extensao == ".json" else "SQLite (somente leitura)"
        detalhe = f"{nome} | tabela: {aba}"
    else:
        # Leia a primeira linha como dados para detectar cabeçalhos repetidos
        # antes de o pandas renomeá-los automaticamente.
        opcoes = dict(header=None, dtype=str, keep_default_na=False,
                      nrows=None if limite is None else limite + 1)
        if extensao == ".xlsx":
            with pd.ExcelFile(caminho, engine="openpyxl") as livro:
                aba = _selecionar(livro.sheet_names, aba, permitir_primeira)
                if intervalo is not None:
                    dados = blocos_excel.ler(caminho, aba, intervalo, limite)
                    from scripts.area_excel import endereco
                    return dados, f"Excel | aba {aba} | área {endereco(intervalo)}"
                if conferir_areas:
                    sugestoes, confirmar = blocos_excel.inspecionar(caminho, aba)
                    if confirmar:
                        raise EscolherArea(aba, sugestoes)
                _conferir_formulas(caminho, livro, aba, opcoes["nrows"])
                bruto = ler_excel(livro, aba, **opcoes)
            detalhe = f"Excel | aba: {aba}"
        else:
            aba = ""
            try:
                bruto, sep, cod = delimitados.ler(caminho, limite=limite, separador=separador)
            except delimitados.Ambiguo:
                raise
            except ValueError as erro:
                raise ErroLeitura(str(erro)) from erro
            nome = next(k for k, v in SEPARADORES.items() if v == sep)
            detalhe = f"{extensao[1:].upper()} | separador: {nome} | codificação: {cod}"
        if bruto.empty:
            raise ErroLeitura("O arquivo está vazio. Escolha outra aba ou outro arquivo.")
        colunas = bruto.iloc[0].tolist()
        if extensao in TEXTOS:
            # Exportações de índices e separadores no fim podem deixar títulos vazios.
            usados = set(colunas)
            novos = []
            for pos, titulo in enumerate(colunas):
                if not str(titulo).strip():
                    substituto = f"Sem título {pos + 1}"
                    while substituto in usados:
                        substituto += "_"
                    usados.add(substituto)
                    novos.append(substituto)
                    colunas[pos] = substituto
            if novos:
                detalhe += f" | {len(novos)} coluna(s) sem título numeradas"
        _conferir_colunas(colunas)
        dados = bruto.iloc[1:].reset_index(drop=True).fillna("")
        dados.columns = colunas
        if extensao in TEXTOS:
            dados.attrs["linhas_fisicas"] = bruto.attrs["linhas_fisicas"]
            dados.attrs["separador"] = sep
    if dados.empty and limite != 0:
        raise ErroLeitura("A tabela está vazia. Escolha outra aba, tabela ou arquivo.")
    dados.attrs["tabela"] = aba
    return dados, detalhe
