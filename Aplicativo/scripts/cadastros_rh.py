"""Regras opcionais para cadastros de funcionários com matrícula.

O gabarito não é usado pelo aplicativo. As regras só consultam os dados
da seleção. O valor que precisa de revisão vai para a aba de ocorrências.
"""
from datetime import date
import re

from scripts.cenarios import chave, significado

# O prazo faz parte do nome. Não misture remuneração mensal e anual.
SALARIOS = ("salario", "salario base", "remuneracao", "salario bruto", "salario mensal",
            "salario liquido", "remuneracao mensal", "salario anual", "renda mensal", "salario atual")
VALORES = set(SALARIOS) | {"bonus", "bonificacao", "gratificacao", "comissao", "vale transporte",
                          "vale alimentacao", "vale refeicao", "auxilio alimentacao", "decimo terceiro",
                          "total de proventos", "total de descontos", "liquido a receber", "vencimento base"}
def salarial(nome):
    return significado(nome) in SALARIOS


SIGLAS = {"ti": "Tecnologia da Informação", "rh": "Recursos Humanos"}
ESTADOS = dict(zip(
    ("acre", "alagoas", "amapa", "amazonas", "bahia", "ceara", "distrito federal",
     "espirito santo", "goias", "maranhao", "mato grosso", "mato grosso do sul", "minas gerais",
     "para", "paraiba", "parana", "pernambuco", "piaui", "rio de janeiro", "rio grande do norte",
     "rio grande do sul", "rondonia", "roraima", "santa catarina", "sao paulo", "sergipe", "tocantins"),
    "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
))
CAMPOS = {"departamento", "setor", "cargo", "tipo contrato", "tipo de contrato", "status", "situacao",
          "cidade", "municipio", "uf", "estado", "nome", "nome completo", "email", "e mail", "telefone", "celular"}


def aplicavel(colunas):
    nomes = {chave(c) for c in colunas}
    return "matricula" in nomes and bool(nomes & {"cargo", "departamento", "data admissao", "data de admissao", "salario"})


def _titulo(texto):
    palavras = texto.split()
    return " ".join(p.lower() if i and p.lower() in {"de", "da", "do", "das", "dos", "e"}
                    else p.upper() if p.lower() in {"ti", "rh", "clt", "pj"} else p if not (p.isupper() or p.islower()) else p.title()
                    for i, p in enumerate(palavras))


def ajustar(tabela, selecionadas, tipos, regras, registrar, vazio, validar):
    """Normaliza variações de escrita sem inventar dados ausentes."""
    for coluna in selecionadas:
        campo = chave(coluna)
        if campo not in CAMPOS and tipos[coluna] != "CPF":
            continue
        # Em campos categóricos, use uma grafia acentuada já presente no arquivo.
        grafias = {}
        if campo in {"departamento", "setor", "cargo", "cidade", "municipio", "tipo contrato", "tipo de contrato", "status"}:
            for v in tabela[coluna]:
                if not vazio(v):
                    palavra = " ".join(str(v).split())
                    if not palavra.isascii():
                        grafias.setdefault(chave(palavra), set()).add(palavra.casefold())
        def tratar(idx, valor):
            if vazio(valor):
                return valor
            texto = " ".join(str(valor).split())
            nome = chave(texto)
            if tipos[coluna] == "CPF":
                return valor  # A validação comum também recupera zeros nesse perfil.
            if campo in {"email", "e mail"}:
                if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", texto):
                    registrar(idx, coluna, "E-mail com formato inválido", valor)
                    return ""
                return texto.lower()
            if campo in {"telefone", "celular"}:
                digitos = re.sub(r"\D", "", texto)
                if digitos.startswith("55") and len(digitos) in (12, 13):
                    digitos = digitos[2:]
                if len(digitos) in (10, 11) and re.fullmatch(r"[+\d\s().-]+", texto):
                    return f"({digitos[:2]}) {digitos[2:-4]}-{digitos[-4:]}"
                registrar(idx, coluna, "Telefone fora do formato nacional. Confira.", valor)
                return valor
            if not regras.get("padronizar_nomes"):
                return valor
            if campo in {"uf", "estado"}:
                return ESTADOS.get(nome, texto.upper())
            if campo in {"departamento", "setor"} and nome.replace(".", "") in SIGLAS:
                return SIGLAS[nome.replace(".", "")]
            opcoes = grafias.get(nome, set())
            if len(opcoes) == 1:
                texto = next(iter(opcoes))
            return _titulo(texto)
        tabela[coluna] = [tratar(i, v) for i, v in tabela[coluna].items()]


def nascimento_suspeito(data):
    hoje = date.today()
    return data > hoje or hoje.year - data.year > 120


def duplicatas_equivalentes(tabela, selecionadas, tipos, regras, converter_datas, converter_valor, formatar_cpf, origem):
    """Mesmo número de matrícula não basta. Confira também TODAS as demais colunas."""
    campo = next(c for c in tabela if chave(c) == "matricula")
    ids = tabela[campo].astype("string").fillna("").str.strip()
    repetidas = ids.ne("") & ids.duplicated(keep=False)
    comparar = tabela.loc[repetidas].copy()
    if comparar.empty:
        return [], []
    for coluna in selecionadas:
        serie = comparar[coluna]
        if chave(coluna) in {"email", "e mail"}:
            # Dois endereços inválidos distintos ainda são uma divergência.
            comparar[coluna] = serie.where(serie.ne(""), origem.loc[serie.index, coluna].astype("string").str.strip())
        if tipos[coluna] == "CPF" and regras.get("tratar_cpf"):
            comparar[coluna] = serie.map(formatar_cpf)
        if tipos[coluna] == "Data" and regras.get("padronizar_datas"):
            datas = converter_datas(serie)
            comparar[coluna] = serie.where(datas.isna(), datas.dt.strftime("%d/%m/%Y"))
        if tipos[coluna] == "Valor" and regras.get("converter_valores"):
            comparar[coluna] = serie.map(lambda v: str(n) if (n := converter_valor(v)) is not None else v)
    iguais = comparar.duplicated()
    distintas = comparar.loc[~iguais]
    conflito = distintas.duplicated(subset=[campo], keep=False)
    return comparar.index[iguais].tolist(), distintas.index[conflito].tolist()
