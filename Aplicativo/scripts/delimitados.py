"""Leitura local de CSV, TSV e TXT. Nada é convertido em número nesta etapa."""
import csv
from itertools import islice
from pathlib import Path
import re

import pandas as pd


SEPARADORES = (";", ",", "\t", "|")


class LinhasFisicas(tuple):
    """Só contém inteiros imutáveis. O pandas pode compartilhar a mesma numeração."""
    def __deepcopy__(self, memo):
        return self


class Ambiguo(ValueError):
    """A janela pode mostrar uma prévia para cada opção antes de continuar."""

    def __init__(self, opcoes):
        self.opcoes = tuple(opcoes)
        super().__init__("Há mais de um separador possível. Confira a prévia e escolha um deles.")


def _codificacao(caminho):
    # O primeiro acento pode estar bem depois da prévia. Teste o arquivo todo
    # em blocos pequenos, inclusive quando a janela pede só algumas linhas.
    for codigo in ("utf-8-sig", "latin-1"):
        try:
            with caminho.open(encoding=codigo, newline="") as entrada:
                while bloco := entrada.read(65536):
                    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", bloco):
                        raise ValueError("Há dados binários ou caracteres de controle no arquivo. "
                                         "Salve uma cópia em texto UTF-8 ou Latin-1.")
            return codigo
        except UnicodeDecodeError:
            continue


def _amostra(caminho, codigo, separador):
    """Conte campos, respeitando textos entre aspas e quebras dentro das células."""
    largura = 0
    try:
        with caminho.open(encoding=codigo, newline="") as entrada:
            leitor = csv.reader(entrada, delimiter=separador, strict=True)
            largura = len(next(leitor, []))
            for linha in islice(leitor, 40):
                if linha and len(linha) != largura and not _vazia(linha):
                    return largura, False
    except csv.Error:
        return largura, False
    return largura, True


def _vazia(linha):
    # Linhas em branco continuam na base para que a limpeza possa contá-las.
    return not linha or (len(linha) == 1 and not linha[0].strip())


def detectar(caminho):
    """Escolha somente entre os separadores que aparecem no cabeçalho."""
    caminho = Path(caminho)
    codigo = _codificacao(caminho)
    opcoes = {s: _amostra(caminho, codigo, s) for s in SEPARADORES}
    candidatos = [s for s, (largura, _) in opcoes.items() if largura > 1]
    consistentes = [s for s in candidatos if opcoes[s][1]]
    # Se há uma só interpretação do cabeçalho, a leitura completa apontará
    # a linha de qualquer registro malformado em vez de trocar o separador.
    possiveis = consistentes or candidatos
    if len(possiveis) > 1:
        raise Ambiguo(possiveis)
    if possiveis:
        return possiveis[0], codigo
    if caminho.suffix.lower() == ".csv":
        # Sem separador no cabeçalho, um CSV pode ter apenas uma coluna.
        # Se os dados têm vírgula decimal, prefira o ponto e vírgula.
        return ("," if opcoes[","][1] else ";"), codigo
    raise ValueError("Não encontrei colunas no cabeçalho. Use tabulação, barra vertical, "
                     "vírgula ou ponto e vírgula para separar os campos.")


def ler(caminho, limite=None, separador=None):
    """Devolva cabeçalho e dados, separador e codificação. O limite exclui o cabeçalho."""
    caminho = Path(caminho)
    if limite is not None and (type(limite) is not int or limite < 0):
        raise ValueError("A quantidade de linhas da prévia deve ser um inteiro não negativo.")
    manual = separador is not None
    if not manual:
        separador, codigo = detectar(caminho)
    elif separador in SEPARADORES:
        codigo = _codificacao(caminho)
    else:
        raise ValueError("Escolha tabulação, barra vertical, vírgula ou ponto e vírgula.")

    registros, linhas, blocos = [], [], []
    with caminho.open(encoding=codigo, newline="") as entrada:
        leitor = csv.reader(entrada, delimiter=separador, strict=True)
        while limite is None or len(linhas) < limite or not (registros or blocos):
            # Uma única observação entre aspas pode ocupar várias linhas físicas.
            inicio = leitor.line_num + 1
            try:
                linha = next(leitor)
            except StopIteration:
                break
            except csv.Error as erro:
                raise ValueError(f"Não consegui ler o registro que começa na linha {inicio}. "
                                 "Confira as aspas e o tamanho dos campos.") from erro
            if not blocos and not registros:
                if _vazia(linha):
                    raise ValueError("Coloque os nomes das colunas na primeira linha.")
                largura = len(linha)
                if largura == 1 and (caminho.suffix.lower() != ".csv" or manual):
                    raise ValueError("O separador escolhido não dividiu o cabeçalho. "
                                     "Confira o menu Separador.")
            else:
                if _vazia(linha):
                    linha = [""] * largura
                if len(linha) != largura:
                    raise ValueError(f"A linha {inicio} tem {len(linha)} campos. "
                                     f"O cabeçalho tem {largura}. Confira o separador e as aspas.")
                linhas.append(inicio)
            registros.append(linha)
            # Libera as listas de cada bloco enquanto a leitura prossegue.
            if len(registros) == 16384:
                blocos.append(pd.DataFrame(registros, dtype=str))
                registros.clear()
    if registros:
        blocos.append(pd.DataFrame(registros, dtype=str))
    if not blocos:
        raise ValueError("O arquivo está vazio. Escolha outro arquivo.")
    bruto = blocos[0] if len(blocos) == 1 else pd.concat(blocos, ignore_index=True)
    bruto.attrs["linhas_fisicas"] = LinhasFisicas(linhas)
    return bruto, separador, codigo
