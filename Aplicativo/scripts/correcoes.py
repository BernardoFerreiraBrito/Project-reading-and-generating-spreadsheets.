"""Planeja as mudanças antes da confirmação. Este módulo não conhece janelas nem arquivos."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import re

from scripts import motor, moedas
from scripts.cenarios import significado

AUTO = "Ajustes de formato"
IGUAIS = "Substituir valores iguais"
ORDENS = ("Manter em revisão", "Dia / mês", "Mês / dia")


def _data(texto, tipo, ordem, ambigua):
    """Uma data só tem sugestão automática quando há uma leitura válida inequívoca."""
    if ambigua and ordem == ORDENS[0]:
        return
    partes = re.fullmatch(r"(\d{1,4})[\s./\\-]+(\d{1,2})[\s./\\-]+(\d{1,4})", texto)
    if not partes:
        return
    a, b, c = partes.groups()
    if len(a) == 4 and len(c) <= 2:
        candidatos = [(a,b,c)]
    elif len(a) <= 2 and len(c) == 4:
        dia, mes = [(c,b,a)], [(c,a,b)]
        if ambigua:
            candidatos = dia if ordem == ORDENS[1] else mes
        elif tipo in ("Data BR","Data Europa"):
            candidatos = dia
        elif tipo == "Data EUA":
            candidatos = mes
        else:
            candidatos = dia + mes
    else:
        return
    datas = set()
    for campos in candidatos:
        try:
            datas.add(date(*map(int, campos)))
        except ValueError:
            continue
    if len(datas) == 1:
        return datas.pop().isoformat()


def _numero(texto):
    # Só ajustes de escrita. Não deslocar vírgulas nem escolher outra moeda.
    novo = re.sub(r"\s+", " ", texto.replace("−", "-"))
    novo = re.sub(r"(?<=\d) *([.,]) +(?=\d)", r"\1", novo)
    novo = re.sub(r"(?<=\d) +([.,])(?=\d)", r"\1", novo)
    # Sem unidade, 1, 234 pode significar 1,234 ou 1234. Deixe para revisão.
    if re.fullmatch(r"[+-]?\d{1,3}[,.]\d{3}", novo):
        return
    if novo != texto and motor.converter_valor(novo) is not None:
        return novo


def _campos_total(tipos):
    def unico(nomes, tipo):
        candidatos = [c for c,t in tipos.items() if t == tipo and significado(c) in nomes]
        return candidatos[0] if len(candidatos) == 1 else None
    return (unico({"quantidade","qtd","qtde"}, "Número"),
            unico({"preco","valor unitario","preco unitario"}, "Valor"),
            unico({"total","valor total","total da venda"}, "Valor"))


def _calcular(limpos, i, campos, motivos):
    qtd, preco, total = campos
    if not all(campos) or (i,qtd) in motivos or (i,preco) in motivos:
        return
    q, p = limpos.at[i,qtd], limpos.at[i,preco]
    if motor.valor_vazio(q) or motor.valor_vazio(p) or isinstance(q,str) or isinstance(p,str):
        return
    def sigla(c):
        if c+"_moeda" in limpos:
            return moedas.codigo(limpos.at[i,c+"_moeda"])
        return moedas.cabecalho(c)[1] or "BRL"
    unidade = sigla(preco)
    if unidade not in moedas.ACEITAS or unidade != sigla(total) or unidade in {"$", "¥"}:
        return
    valor = Decimal(str(q)) * Decimal(str(p))
    if valor <= 0 or valor >= Decimal("1e12") or valor != valor.quantize(Decimal(".01")):
        return
    # Uma coluna sem sigla continua sem sigla.
    prefixo = unidade+" " if total+"_moeda" in limpos or moedas.cabecalho(total)[1] else ""
    texto = prefixo + f"{valor:.2f}".replace(".", ",")
    if motor.converter_valor(texto) is not None:
        return texto


def sugerir(dados, limpos, tipos, motivos, itens, *, ordem=ORDENS[0], totais=False):
    """Aplica as regras ao filtro completo, inclusive às páginas não exibidas."""
    plano = {}
    campos = _campos_total(tipos) if totais else None
    for i, c, aviso, grupo in itens:
        chave = (i,c)
        if chave in plano or c not in tipos or c not in dados:
            continue
        tipo = tipos[c]
        if grupo == "data" and tipo in motor.TIPOS_DATA:
            novo = _data(str(dados.at[i,c]).strip(), tipo, ordem, aviso.startswith("Data ambígua"))
        elif aviso == "Valor não reconhecido" and tipo in {"Valor", "Número"}:
            novo = _numero(str(dados.at[i,c]).strip())
        elif campos and c == campos[2] and aviso == "Campo sem informação" and motor.valor_vazio(dados.at[i,c]):
            novo = _calcular(limpos, i, campos, motivos)
        else:
            continue
        if novo is not None and novo != str(dados.at[i,c]).strip():
            plano[chave] = novo
    return plano


def substituir(dados, tipos, itens, selecionado, novo):
    """A troca manual exige o mesmo campo, o mesmo motivo e o mesmo valor de origem."""
    i, c, motivo, _ = selecionado
    if c not in dados or c not in tipos:
        raise ValueError("Selecione uma ocorrência de uma coluna editável.")
    if tipos[c] == "CPF" or significado(c) in {"cpf","cnpj","matricula","id","id venda","id cliente","id pedido"}:
        raise ValueError("Confira identificadores individualmente para não atribuir o mesmo código a pessoas ou vendas diferentes.")
    anterior = dados.at[i,c]
    novo = novo.strip()
    if not novo:
        raise ValueError("Digite o valor correto para as ocorrências iguais.")
    if str(anterior) == novo and not motor.valor_vazio(anterior):
        raise ValueError("O novo valor é igual ao original.")
    if tipos[c] in ("Valor", "Número") and motor.converter_valor(novo) is None:
        raise ValueError("O valor informado não é um número reconhecido.")
    def igual(valor):
        if motor.valor_vazio(anterior):
            return motor.valor_vazio(valor)
        return not motor.valor_vazio(valor) and str(valor) == str(anterior)
    return {(j,c): novo for j,campo,aviso,_ in itens
            if campo == c and aviso == motivo and igual(dados.at[j,c])}


def preparar(dados, plano):
    """Copia só as colunas que mudam. Toda edição preserva o índice e a ordem originais."""
    if not plano or not dados.index.is_unique:
        raise ValueError("Não há correções válidas para esta planilha.")
    por_coluna = defaultdict(dict)
    for (i,c), novo in plano.items():
        if c not in dados or i not in dados.index:
            raise ValueError("A seleção mudou. Abra novamente a central.")
        por_coluna[c][i] = novo
    copia = dados.copy(deep=False)
    for c, valores in por_coluna.items():
        coluna = dados[c].astype(object, copy=True)
        coluna.loc[list(valores)] = list(valores.values())
        copia[c] = coluna
    return copia
