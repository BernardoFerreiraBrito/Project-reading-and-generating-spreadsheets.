"""Aprendizado supervisionado local de formatos, separado das regras que alteram dados."""
from collections import Counter, defaultdict
from functools import lru_cache
import json
import math
from heapq import nsmallest
import os
from pathlib import Path
import random
import re

import pandas as pd
from scripts import moedas, protecao, modelo_geral
from scripts.cenarios import significado
from scripts.inclusao import identificar

# Cada observação é o perfil de uma coluna, nunca uma pessoa ou transação.
# O treino combina formatos limpos, misturas e uma parcela de erros de digitação.
EXEMPLOS = {
    "Data": ("25/01/2025", "2023-10-10", "1.9.2024", "20-4-23", "02/21/2022"),
    "Número": ("-2,75", "9.2", "10", "42", "9,05", "+0.76", "12,4", "0.025", "1.25e-3"),
    "Valor": ("R$ 10,90", "CHF 1'200", "US$ 15", "$99.50", "€12,00", "21.00 USD", "3,50", "25"),
    "CPF": ("000.000.000-00", "111.111.111-11", "222.222.222-22", "00000000000"),
    "E-mail": ("a@example.test", "b.2@example.test", "c+1@empresa.test"),
    "Percentual": ("3,9%", "40 %", "0.25%", "-2,5 %", "100%"),
    "Sim/não": ("Sim", "Não", "true", "false", "yes", "no", "verdadeiro", "falso"),
    "Horário": ("08:00", "9:10:44", "23:30", "20:00:00"),
    "Identificador": ("001", "00232", "0001", "12345678901", "9876543210123"),
    "Texto": ("P01", "Norte", "Sul", "Em curso", "ok", "Principal", "A", "B"),
}
PADROES = tuple(map(re.compile, (
    r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-]\d{1,2}[./-]\d{1,2})",
    r"[+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)(?:[eE][+-]?\d+)?",
    r"[+-]?\d+[.,]\d+(?:[eE][+-]?\d+)?",
    r"\d{3}\.\d{3}\.\d{3}-\d{2}",
    r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+",
    r"[+-]?\d+(?:[.,]\d+)?\s*%",
    r"(?i:sim|não|nao|true|false|yes|no|verdadeiro|falso)",
    r"(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?",
    r"(?:0\d+|\d{9,})",
)))
# Em números com agrupamento, exija milhares completos e parte decimal.
# Um separador isolado pode ter mais de uma interpretação.
AGRUPADO = re.compile(r"[+-]?\d{1,3}(?:(?:\.\d{3})+,\d+|(?:,\d{3})+\.\d+|(?:[ \u00a0\u202f]\d{3})+[.,]\d+)")
LIMITE = 512
TIPOS = ("Texto", "Número", "Valor", "Data", "CPF")
MEMORIA = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "Task automation project" / "formatos-v1.bin"
_MARCA = b"TAP-FORMATOS-1\n"


def reservado(nome):
    """Cabeçalhos de identificação não viram medidas por se parecerem com números."""
    tokens = set(re.findall("[a-z0-9]+", significado(str(nome))))
    return bool(identificar(nome) or tokens & {
        "id","cod","codigo","code","sku","cep","fone","telefone","phone","celular","matricula",
        "cnpj","conta","chave","documento","agencia","cpf","gtin","zip","pedido","registro",
        "rg","serial","barcode","referencia","moeda","cnh","ean","year","ano","timestamp",
        "original","origem","valido","valida","repetido","repetida","password","senha",
    })


# Períodos e instantes são observados separadamente para não inventar dias nem perder horas.
PERIODO = re.compile(
    r"(?:\d{4}[-/](?:0[1-9]|1[0-2])|(?:0[1-9]|1[0-2])[-/]\d{4}|"
    r"\d{4}[- ]?[TtQq][1-4]|[1-4][TtQq][ -]?\d{4})")
INSTANTE = re.compile(PADROES[0].pattern +
    r"[ T](?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?")
UNIDADES = {"kg","mm","cm","g","km","kwh","ml","litros","liters","toneladas","unidades","units",
            "quantidade","quantities","quantity","qtd","qtde","qty","massa","peso","weight","volume"}


def perfil(valores, *, completo=False):
    """Vetor com frequências arredondadas. Não inclui nomes, valores, mínimo nem máximo."""
    from scripts import motor
    contagem = [0] * (12 if completo else 10)
    n = 0
    for v in valores:
        if pd.isna(v):
            continue
        t = str(v).strip()
        if not t:
            continue
        n += 1
        if len(t) > 128:
            continue
        forma = t
        if completo:
            contagem[10] += bool(PERIODO.fullmatch(t))
            contagem[11] += bool(INSTANTE.fullmatch(t))
            if t.startswith("(") and t.endswith(")") and re.fullmatch(r"[\d., ]+", t[1:-1]):
                forma = "-" + t[1:-1].strip()
            elif " " in t and t[-1].isdigit() and re.search(r"[a-zA-ZÀ-ÿ]{3}", t):
                forma = motor._data_escrita(t)
        for j, padrao in enumerate(PADROES):
            contagem[j] += bool(padrao.fullmatch(forma))
        if AGRUPADO.fullmatch(forma):
            contagem[1] += 1
            contagem[2] += 1
        contagem[9] += bool(moedas.separar(t)[0] and re.search(r"\d",t))
    return tuple(round(v/max(1,n), 2) for v in contagem)


@lru_cache(maxsize=1)
def treinar():
    """Reserva para executar offline se o recurso da edição não estiver disponível."""
    rng = random.Random(173)
    treino = []
    for alvo, padroes in EXEMPLOS.items():
        for i in range(32):
            exemplos = rng.choices(padroes, k=24)
            exemplos += rng.choices(["erro", "?", "#N/A", "outro"], k=i % 7)
            treino.append((perfil(exemplos), alvo))
    return treino


def prever(v, memoria=(), *, medida=False):
    """Vizinhos próximos. As guardas também se aplicam a exemplos ensinados pela pessoa."""
    v = (tuple(v) + (0.,0.))[:12]
    data, numero, decimal, cpf, email, perc, logico, hora, codigo, dinheiro, periodo, instante = v
    if codigo > 0 and cpf < .5:
        return "Identificador", "zeros à esquerda ou números longos"
    if max(max(v), numero+dinheiro) < .5:
        return "Texto", "texto ou formatos mistos"
    # O perfil ensinado com esse formato exato precede os apenas semelhantes.
    # A memória da primeira edição tem dez frequências. Evite colisões com novos formatos.
    proximos = [(math.dist(v[:10],x), tipo) for x,tipo in memoria
                if len(x)==10 and not (periodo or instante)]
    exatos = [t for d,t in proximos if d == 0]
    personalizados = exatos or [t for d,t in proximos if d <= .09]
    if len(set(personalizados)) > 1:
        return "Texto", "exemplos ensinados divergentes"
    if personalizados:
        tipo = personalizados[0]
        motivo = "Preferência local · você ensinou"
    else:
        geral = modelo_geral.obter()
        treino = geral.exemplos if geral else ((x+(0.,0.),t) for x,t in treinar())
        vizinhos = nsmallest(7, ((math.dist(v,x), t) for x,t in treino))
        tipo, votos = Counter(t for d,t in vizinhos).most_common(1)[0]
        if votos < 5 or vizinhos[0][0] > .54:
            return "Texto", "formato incerto"
        origem = "Modelo geral" if geral else "Modelo de reserva"
        motivo = f"{origem} · {votos} de 7 vizinhos"
    if tipo == "Texto":
        return tipo, motivo
    suporte = {"Data":data, "Número":numero, "CPF":cpf, "Valor":dinheiro,
               "Percentual":perc, "E-mail":email, "Horário":hora, "Sim/não":logico,
               "Período":periodo, "Data e hora":instante}
    if tipo == "Valor" and (personalizados or (dinheiro>=.30 and numero+dinheiro>=.78)):
        # Alguns preços trazem a moeda apenas em parte das células.
        suporte["Valor"] = numero+dinheiro
    if tipo == "Número" and decimal < .35 and not medida and not personalizados:
        return "Texto", "inteiros também podem ser códigos"
    if suporte.get(tipo,0) < (.5 if tipo in {"CPF","Valor"} else .7):
        return "Texto", "formatos variados"
    return tipo, motivo


def obter(serie, nome, memoria=()):
    protegido = reservado(nome)
    if protegido and significado(nome) not in {"ano","year","timestamp"}:
        return "Texto", "coluna reservada", ()
    if len(serie) > LIMITE:
        posicoes = [(len(serie)-1)*i//(LIMITE-1) for i in range(LIMITE)]
        serie = serie.iloc[posicoes] if hasattr(serie,"iloc") else [serie[i] for i in posicoes]
    amostra = [str(v).strip() for v in serie if not pd.isna(v) and str(v).strip()]
    if len(amostra) < 2:
        return "Texto", "poucos exemplos", ()
    vetor = perfil(amostra, completo=True)
    unidade = re.split("[^a-z0-9]+", significado(nome).strip(" ()"))[-1]
    tipo, motivo = prever(vetor, memoria, medida=unidade in UNIDADES)
    if protegido and tipo not in {"Data e hora", "Período"}:
        return "Texto", "coluna reservada", ()
    return tipo, motivo, (() if any(vetor[10:]) else vetor[:10])


def carregar():
    if not MEMORIA.exists():
        return []
    try:
        if MEMORIA.is_symlink() or MEMORIA.stat().st_size > 131072:
            raise ValueError
        dados = protecao.abrir(protecao.ler(MEMORIA), protecao.DOCUMENTO)
        if not dados.startswith(_MARCA):
            raise ValueError
        itens = json.loads(dados[len(_MARCA):])
        if not isinstance(itens,list) or len(itens) > 100:
            raise ValueError
        resultado = []
        for v,t in itens:
            if (t not in TIPOS or len(v)!=len(PADROES)+1 or
                    any(type(x) not in (int,float) or not 0<=x<=1 for x in v)):
                raise ValueError
            resultado.append((tuple(v),t))
        return resultado
    except (TypeError,ValueError,OSError,RecursionError) as erro:
        raise ValueError("Não consegui ler os formatos ensinados. A análise padrão continua disponível.") from erro


def ensinar(exemplos):
    """Só é chamado mediante confirmação. Reensinar o mesmo perfil atualiza o rótulo."""
    MEMORIA.parent.mkdir(exist_ok=True,parents=True)
    with protecao.exclusivo(MEMORIA):
        memoria = dict(carregar())
        for vetor,tipo in exemplos:
            if tipo not in TIPOS or not vetor or len(vetor)!=len(PADROES)+1 or any(not 0<=x<=1 for x in vetor):
                raise ValueError("Confira o formato antes de ensinar.")
            memoria.pop(vetor,None)
            memoria[vetor]=tipo
        dados = _MARCA + json.dumps(list(memoria.items())[-100:]).encode()
        protecao.gravar(MEMORIA, protecao.selar(dados, protecao.DOCUMENTO), substituir=True)


def esquecer():
    if MEMORIA.exists():
        with protecao.exclusivo(MEMORIA):
            MEMORIA.unlink(missing_ok=True)


def estrutura(dados, colunas):
    """Confirma coincidências no conjunto inteiro, incluindo a posição de cada vazio."""
    similares = defaultdict(list)
    resultado = {}
    for c in colunas:
        if reservado(c):
            continue
        serie = dados[c]
        if not len(serie):
            continue
        texto = serie.astype("string").fillna("").str.strip()
        faltas = int(texto.eq("").sum())
        if faltas == len(serie):
            resultado[c] = ("vazia", "coluna vazia")
            continue
        nome = significado(c)
        if (re.match(r"^(?:unnamed|index|indice|sem titulo|level 0)\b",nome) and len(serie)>=3
                and texto.iloc[0] in {"0","1"}):
            inicio = int(texto.iloc[0])
            if all(s == str(i) for i,s in enumerate(texto,inicio)):
                resultado[c] = ("índice", "sequência de índice da exportação")
                continue
        # Um resumo filtra candidatas sem criar cópias de todas as colunas.
        chave = (faltas, str(serie.iloc[0]), str(serie.iloc[len(serie)//2]), str(serie.iloc[-1]))
        igual = next((d for d in similares[chave] if serie.equals(dados[d])),None)
        if igual is not None:
            resultado[c] = ("cópia", igual)
            continue
        similares[chave].append(c)
        if faltas >= .9*len(serie):
            resultado[c] = ("aviso", f"{faltas} de {len(serie)} vazios")
        elif len(serie)>=3 and texto.nunique()==1:
            resultado[c] = ("aviso", "valor constante, confira a finalidade")
    return resultado


OPCOES = {
    "detectar_padroes": "Detectar formatos e valores atípicos",
    "remover_invisiveis": "Remover caracteres invisíveis",
    "ajustar_numeros": "Ajustar espaços em números",
    "normalizar_email": "Padronizar domínio de e-mail",
    "unificar_categorias": "Unificar grafias de categorias",
    "limpar_marcadores": "Esvaziar marcadores de erro",
}
INVISIVEIS = r"[\ufeff\u200b\u2060]"
ERROS = {"#N/A","#REF!","#DIV/0!","#VALOR!","#VALUE!","#NUM!","#NAME?","#NOME?","#NULL!"}


def aplicar(dados, colunas, tipos, regras):
    """Regras opcionais, independentes do classificador. Contagem por regra aplicada."""
    from scripts import correcoes
    resumo = Counter()
    for c in colunas:
        tipo = tipos.get(c)
        if reservado(c) or tipo=="CPF":
            continue
        def trocar(chave, nova):
            atual = dados[c]
            iguais = (atual.isna() & nova.isna()) | atual.eq(nova).fillna(False)
            n = int((~iguais).sum())
            if n:
                dados[c] = nova
                resumo[OPCOES[chave]] += n
        if regras.get("remover_invisiveis"):
            trocar("remover_invisiveis", dados[c].map(lambda x: re.sub(INVISIVEIS,"",x) if isinstance(x,str) else x))
        if regras.get("ajustar_numeros") and tipo in {"Número","Valor"}:
            def corrigir(x):
                if not isinstance(x,str) or not (" " in x or "−" in x):
                    return x
                return correcoes._numero(x.strip()) or x
            trocar("ajustar_numeros",dados[c].map(corrigir))
        if regras.get("normalizar_email") and tipo == "Texto":
            def email(x):
                if isinstance(x,str) and PADROES[4].fullmatch(x.strip()):
                    nome,dominio = x.strip().split("@")
                    return nome+"@"+dominio.lower()
                return x
            trocar("normalizar_email",dados[c].map(email))
        if regras.get("unificar_categorias") and tipo == "Texto" and significado(c) in {
                "categoria","category","classe","grupo","status","setor","departamento","situacao","canal","segmento","tipo"}:
            # Só muda maiúsculas/minúsculas quando há uma grafia predominante.
            grafias = defaultdict(Counter)
            for x in dados[c]:
                if isinstance(x,str) and x.strip():
                    grafias[x.casefold()][x]+=1
            mapa = {}
            for k,grupo in grafias.items():
                valor,n = grupo.most_common(1)[0]
                if len(grupo)>1 and n*2 > sum(grupo.values()):
                    mapa[k] = valor
            if mapa:
                trocar("unificar_categorias",dados[c].map(lambda x: mapa.get(x.casefold(),x) if isinstance(x,str) else x))
        if regras.get("limpar_marcadores"):
            trocar("limpar_marcadores",dados[c].map(lambda x: "" if isinstance(x,str) and x.strip().upper() in ERROS else x))
    return dict(resumo)


def extremos(nums, grupos):
    """Cercas externas de Tukey. Faixa constante requer um desvio grande da mediana."""
    nums = nums.dropna()
    if len(nums)<12:
        return []
    parcelas = [nums] if not grupos else (g for _,g in nums.groupby(
        [s.reindex(nums.index).fillna("") for s in grupos], sort=False, observed=True))
    indices = []
    for g in parcelas:
        if len(g)<12:
            continue
        q1,mediana,q3 = g.quantile([.25,.50,.75]).tolist()
        amplitude = q3-q1
        if amplitude:
            fora = (g<q1-3*amplitude)|(g>q3+3*amplitude)
        else:
            fora = (g-mediana).abs() > max(10*abs(mediana), 1)
        indices.extend(g.index[fora])
    return indices


def verificar(dados, limpos, colunas, tipos, alertar, origens, memoria=()):
    """O formato vem da amostra. Cada verificação percorre a coluna inteira."""
    from scripts import motor, series_sgs
    grupos = []
    if series_sgs.COLUNA in limpos:
        grupos.append(limpos[series_sgs.COLUNA])
    if origens:
        fontes = {v.get("arquivo","") for v in origens.values()}
        if len(fontes)>1:
            grupos.append(pd.Series([origens.get(i,{}).get("arquivo","") for i in limpos.index],index=limpos.index))
    unidade = next((c for c in colunas if significado(c)=="moeda"),None)
    for c in colunas:
        tipo = tipos.get(c)
        if (reservado(c) and significado(c) not in {"ano","year","timestamp"}) or tipo not in {"Texto","Valor","Número"} or c not in limpos:
            continue
        serie = limpos[c]
        numeros = None
        chaves = list(grupos)
        if c+"_moeda" in limpos:
            chaves.append(limpos[c+"_moeda"])
        elif unidade is not None:
            chaves.append(limpos[unidade])
        if tipo in {"Número","Valor"} and pd.api.types.is_numeric_dtype(serie):
            numeros = serie
        elif tipo=="Texto":
            nome = significado(c)
            previsto,_,vetor = obter(serie,c,memoria)
            if nome in {"e mail","email","mail","correio eletronico","endereco de email"}:
                previsto="E-mail"
            if previsto in {"Identificador","CPF"}:
                continue
            texto = serie.astype("string").str.strip().fillna("")
            vazio = texto.eq("")
            for i in texto.index[texto.str.contains(INVISIVEIS, regex=True)]:
                alertar(i,c,"Formato diferente. Há um caractere invisível no texto.")
            if previsto in {"E-mail","Percentual","Sim/não","Horário"}:
                pos = {"E-mail":4,"Percentual":5,"Sim/não":6,"Horário":7}[previsto]
                invalidos = ~vazio & ~texto.str.fullmatch(PADROES[pos],na=False)
                for i in texto.index[invalidos]:
                    alertar(i,c,f"Formato diferente. Confira o campo de {previsto.lower()}.")
                if previsto=="Percentual":
                    numeros = pd.to_numeric(texto.where(~invalidos).str.rstrip("% ").str.replace(",",".",regex=False), errors="coerce")
            elif previsto in {"Data e hora","Período"}:
                formato = PERIODO if previsto=="Período" else INSTANTE
                invalidos = ~vazio & ~texto.str.fullmatch(formato,na=False)
                if previsto=="Data e hora":
                    dias = texto.str.split(r"[ T]", n=1, regex=True).str[0]
                    datas, duvidas = motor.datas_da_fonte(dias, "Data", c)
                    invalidos |= ~vazio & (datas.isna() | duvidas)
                for i in texto.index[invalidos]:
                    alertar(i,c,f"Formato diferente. Confira o campo de {previsto.lower()}.")
            elif previsto=="Data":
                datas,duvidas = motor.datas_da_fonte(texto,"Data",c)
                for i in texto.index[~vazio & (datas.isna() | duvidas)]:
                    alertar(i,c,"Formato diferente. Possível data inválida ou ambígua. Confira o tipo da coluna.")
            elif previsto in {"Número","Valor"} or (vetor and vetor[1]>=.9 and not vetor[8] and
                        nome not in {"sem titulo 1","indice","index","unnamed 0","categoria","numero"}):
                if previsto=="Valor":
                    codigos,ativas=moedas.identificar(texto,limpos[unidade] if unidade else None,c)
                    chaves.append(codigos)
                    numeros = pd.to_numeric(texto.map(motor.converter_valor),errors="coerce")
                else:
                    simples = texto.str.fullmatch(PADROES[1],na=False)
                    numeros = pd.to_numeric(texto.where(simples).str.replace(",",".",regex=False),errors="coerce").astype("float64")
                    for i in texto.index[~simples & ~vazio]:
                        v = motor.converter_valor(texto[i])
                        if v is not None:
                            numeros.loc[i] = v
                for i in texto.index[~vazio & numeros.isna()]:
                    alertar(i,c,"Formato diferente. Esperava um número. Confira os separadores ou o tipo.")
        if numeros is not None:
            for i in extremos(numeros,chaves):
                alertar(i,c,"Valor fora do padrão. Distante da faixa habitual da coluna. Confira a unidade e a escala.")


def retirar(dados, resultado, colunas, pedidos):
    """Reconfira a estrutura após cada edição. Uma coluna que ganhou dados volta à cópia."""
    if not pedidos:
        return
    achados = estrutura(dados,colunas)
    limpos = resultado.dados
    remover = []
    for c in colunas:
        if c not in pedidos or c not in limpos or c not in achados or achados[c]!=pedidos[c]:
            continue
        categoria,origem = achados[c]
        if categoria not in {"vazia","índice","cópia"}:
            continue
        if categoria=="cópia" and (origem not in limpos or origem in pedidos or not limpos[c].equals(limpos[origem])):
            continue
        if any(c+s in limpos for s in ("_valido","_valida","_repetido","_moeda")):
            continue
        if any(coluna==c for _,coluna in resultado.motivos):
            continue
        remover.append(c)
    if remover and len(remover)>=len(colunas):
        raise ValueError("Mantenha ao menos uma coluna marcada na cópia.")
    if remover:
        resultado.dados = limpos.drop(columns=remover)
        resultado.resumo["Colunas retiradas da cópia"]=len(remover)
    if len(remover)!=len(pedidos):
        resultado.resumo["Colunas mantidas para revisão"]=len(pedidos)-len(remover)

