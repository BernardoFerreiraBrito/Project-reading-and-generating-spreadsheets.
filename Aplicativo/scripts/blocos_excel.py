"""Sugestões de regiões no Excel. A pessoa decide quais limites usar."""
from collections import deque
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
from decimal import Decimal
import re

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
import pandas as pd

from scripts.cenarios import chave, TAXA, significado
from scripts import moedas

_TAXAS = {chave(taxa) for taxa in TAXA}
_TOTAL = {"total", "total geral", "totais", "subtotal", "sub total", "soma", "grand total"}
_ROTULOS = {"nome", "id", "cpf", "cnpj", "cep", "codigo", "matricula", "data", "valor",
            "total", "produto", "preco", "quantidade", "qtde", "qtd", "vendedor", "cidade",
            "estado", "uf", "departamento", "cargo", "cliente", "fornecedor", "categoria",
            "descricao", "capital", "taxa", "mes", "dia", "email", "e mail", "pedido"}


@contextmanager
def _aba(caminho, aba, *, resultados=False):
    # Feche também o arquivo de origem se a prévia terminar antes da última linha.
    with open(caminho, "rb") as arquivo:
        livro = load_workbook(arquivo, read_only=True, data_only=resultados, keep_links=False)
        try:
            if aba not in livro.sheetnames:
                raise ValueError("Confira o nome da aba antes de escolher a tabela.")
            folha = livro[aba]
            # Uma linha apenas colorida no fim da planilha não representa dados.
            folha.reset_dimensions()
            yield folha
        finally:
            livro.close()


def _presentes(folha):
    """Percorre a aba em ordem, sem guardar o conteúdo inteiro na memória."""
    for numero, linha in enumerate(folha.iter_rows(values_only=True), 1):
        valores = {j: v for j, v in enumerate(linha, 1)
                   if v is not None and (not isinstance(v, str) or v.strip())}
        if valores:
            yield numero, valores


def _faixas(linha, proximas):
    # Um buraco no cabeçalho pode ser um campo sem nome. Só sugerimos duas
    # tabelas se a coluna separadora também estiver vazia na amostra abaixo.
    ocupadas = set(linha)
    for _, valores in proximas:
        ocupadas.update(valores)
    anterior = inicio = min(linha)
    # Se a coluna da ponta tem dados apenas abaixo do cabeçalho, inclua-a
    # também. Uma coluna vazia entre blocos continua separando as tabelas.
    while inicio - 1 in ocupadas:
        inicio -= 1
    for j in linha:
        if any(k not in ocupadas for k in range(anterior + 1, j)):
            yield inicio, anterior
            inicio = j
        anterior = j
    while anterior + 1 in ocupadas:
        anterior += 1
    yield inicio, anterior


def _nomes(originais, esquerda):
    """Diferencie inclusive nomes que só variam no uso de acentos ou maiúsculas."""
    nomes, usados = [], set()
    for j, valor in enumerate(originais, esquerda):
        base = " ".join(str(valor).split()) if valor is not None else ""
        base = base or "Coluna " + get_column_letter(j)
        nome, n = base, 1
        while chave(nome) in usados:
            n += 1
            nome = f"{base} ({n})"
        nomes.append(nome)
        usados.add(chave(nome))
    return nomes


@dataclass
class _Bloco:
    inicio: int
    fim: int
    esquerda: int
    direita: int
    titulos: tuple
    irregular: bool

    def intervalo(self):
        return self.inicio, self.fim, self.esquerda, self.direita


def _rodape(campos):
    if not campos or not isinstance(campos[0], str) or len(campos[0]) > 24:
        return False
    rotulo = chave(campos[0]).rstrip(":").strip()
    if rotulo not in _TOTAL:
        return False
    # Evite confundir uma empresa ou um produto chamado Total com um rodapé.
    return len(campos) == 1 or any(not isinstance(v, str) or re.match(r"[\d=+(\-]|R\$", v.strip())
                                   for v in campos[1:])


def _parece_cabecalho(campos):
    return len(campos) >= 2 and all(isinstance(v, str) and not re.match(r"[=\d]|R\$", v.strip())
                                    for v in campos)


def inspecionar(caminho, aba):
    """Retorna (sugestões, precisa_confirmar). Uma linha vazia isolada fica na tabela."""
    completos, ativos = [], []
    primeiro, ultimo, largura, base = None, 0, 0, None
    primeira_coluna = 16384
    with _aba(caminho, aba) as folha:
        linhas = _presentes(folha)
        janela = deque()
        for proxima in linhas:
            janela.append(proxima)
            if len(janela) == 5:
                break
        while janela:
            i, linha = janela.popleft()
            if primeiro is None:
                primeiro, base = i, linha
            ultimo, largura = i, max(largura, max(linha))
            primeira_coluna = min(primeira_coluna, min(linha))

            # Finalize só a região onde apareceu o total, mesmo se outra tabela
            # ao lado continuar por mais linhas.
            rodapes = []
            for bloco in ativos.copy():
                campos = [v for j, v in linha.items() if bloco.esquerda <= j <= bloco.direita]
                if _rodape(campos):
                    rodapes.append(bloco)
                    ativos.remove(bloco)
                    completos.append(bloco)

            for a, b in _faixas(linha, janela):
                if any(a <= r.direita and b >= r.esquerda for r in rodapes):
                    continue
                anteriores = [r for r in ativos if a <= r.direita and b >= r.esquerda]
                campos = [v for j, v in linha.items() if a <= j <= b]
                if not _parece_cabecalho(campos):
                    continue
                titulos = tuple(linha.get(j) for j in range(a, b + 1))
                chaves = tuple(chave(v) if v is not None else "" for v in titulos)
                fortes = sum(v.partition(" ")[0] in _ROTULOS for v in chaves)
                if anteriores:
                    repetido = any(chaves == r.titulos for r in anteriores)
                    pausa = all(i > r.fim + 1 for r in anteriores)
                    # Textos seguidos, por exemplo nomes de cidades, podem ser registros.
                    if not repetido and not (fortes >= 2 or (pausa and fortes)):
                        continue
                for r in anteriores:
                    ativos.remove(r)
                    completos.append(r)
                renomear = tuple(_nomes(titulos, a)) != titulos
                ativos.append(_Bloco(i, i, a, b, chaves, renomear))

            for bloco in ativos:
                if any(bloco.esquerda <= j <= bloco.direita for j in linha):
                    bloco.fim = i
            proxima = next(linhas, None)
            if proxima is not None:
                janela.append(proxima)

    if primeiro is None or primeiro == ultimo:
        return [], False
    blocos = [r for r in completos + ativos if r.fim > r.inicio]
    # Uma tabela de coluna única ou com nomes numéricos pode não ter indícios
    # suficientes. Ofereça a área inteira quando não houver um recorte melhor.
    if not blocos:
        esquerda = primeira_coluna
        titulos = tuple(base.get(j) for j in range(esquerda, largura + 1))
        return [(primeiro, ultimo, esquerda, largura)], (
            primeiro != 1 or esquerda != 1 or tuple(_nomes(titulos, esquerda)) != titulos)
    regioes = sorted(r.intervalo() for r in blocos)
    confirmar = regioes != [(1, ultimo, 1, largura)] or any(r.irregular for r in blocos)
    return regioes, confirmar


def sugerir(caminho, aba):
    """Os quatro números são linhas inicial e final e colunas inicial e final, inclusivas."""
    return inspecionar(caminho, aba)[0]


def moeda_excel(celula):
    """Só use moedas explícitas da máscara. Um símbolo $ sozinho não define o país."""
    mascara = (celula.number_format or "").upper()
    if not mascara or type(celula.value) not in (int, float):
        return None
    mascara = mascara.replace("[$", "").replace("\\", "")
    m = re.search(moedas.PADRAO, mascara)
    if m:
        # A vírgula aqui mantém os milésimos de um preço unitário em reais.
        valor = format(Decimal(str(celula.value)), "f").replace(".", ",")
        return m[0] + " " + valor if m[0] in ("BRL", "R$", "EUR", "€") else m[0] + " " + valor.replace(",", ".")
    return None


def _texto(celula, titulo):
    valor = celula.value
    if valor is None:
        return ""
    if type(valor) in (float, int):
        mascara = celula.number_format or ""
        if significado(titulo) in _TAXAS and "%" in mascara:
            return f"{Decimal(str(valor)) * 100:f}%"
        com_moeda = moeda_excel(celula)
        if com_moeda is not None:
            return com_moeda
        palavras = set(titulo.split())
        if palavras & {"cpf", "cnpj", "cep"}:
            mascara = re.sub(r'["./\s\\-]', "", mascara)
        if (type(valor) is int and valor >= 0 and re.fullmatch(r"0{2,32}", mascara)
                and palavras & {"cpf", "cnpj", "codigo", "cep", "id", "matricula", "sku"}):
            return str(valor).zfill(len(mascara))
    return str(valor)


def ler(caminho, aba, intervalo, limite=None):
    """Lê exclusivamente o retângulo confirmado. Fórmulas nunca são executadas."""
    if not isinstance(intervalo, (list, tuple)) or len(intervalo) != 4 or any(
            type(n) is not int for n in intervalo):
        raise ValueError("Preencha as quatro posições com números inteiros.")
    inicio, fim, a, b = intervalo
    if not (1 <= inicio < fim <= 1048576 and 1 <= a <= b <= 16384):
        raise ValueError("Confira o intervalo. Escolha uma linha de cabeçalho e pelo menos uma linha abaixo.")
    if limite is not None and (type(limite) is not int or limite < 0):
        raise ValueError("Escolha um limite inteiro não negativo.")
    ultima = min(fim, inicio + limite) if limite is not None else fim
    recorte = dict(min_row=inicio, max_row=ultima, min_col=a, max_col=b)
    registros = []
    with ExitStack() as pilha:
        formulas = pilha.enter_context(_aba(caminho, aba))
        dados = pilha.enter_context(_aba(caminho, aba, resultados=True))
        linhas = zip(formulas.iter_rows(**recorte), dados.iter_rows(**recorte))
        nomes = None
        for i, (originais, lidas) in enumerate(linhas, inicio):
            for origem, celula in zip(originais, lidas):
                if origem.data_type == "f" and celula.value is None:
                    raise ValueError(f"A fórmula em {origem.coordinate} está sem resultado gravado. "
                                     "Recalcule e salve uma cópia no editor de planilhas.")
                if celula.data_type == "e":
                    raise ValueError(f"O Excel mostra um erro em {celula.coordinate}. Confira a origem.")
            if i == inicio:
                cabecalho = tuple(c.value for c in lidas)
                if not any(v is not None and str(v).strip() for v in cabecalho):
                    raise ValueError("A linha escolhida para os cabeçalhos está vazia.")
                nomes = _nomes(cabecalho, a)
                campos = [chave(v) if v is not None else "" for v in cabecalho]
            else:
                registros.append(tuple(_texto(c, titulo) for c, titulo in zip(lidas, campos)))
    if nomes is None or len(registros) != ultima - inicio:
        raise ValueError("O intervalo ultrapassa o fim da aba. Confira a última linha.")
    if limite is None and not any(v.strip() for linha in registros for v in linha):
        raise ValueError("Não há dados abaixo do cabeçalho nessa área. Confira os limites.")
    quadro = pd.DataFrame(registros, columns=nomes, dtype=str)
    quadro.attrs.update(tabela=aba, linhas_fisicas=tuple(range(inicio + 1, ultima + 1)),
                        intervalo=tuple(intervalo), cabecalhos_originais=cabecalho)
    return quadro


def previa(caminho, aba, intervalo):
    quadro = ler(caminho, aba, intervalo, limite=4)
    return [tuple(quadro.columns), *quadro.itertuples(index=False, name=None)]
