"""Períodos civis. O ano faz parte da chave para não misturar exercícios."""
import re
from decimal import Decimal, ROUND_HALF_UP

LEGENDA = "mi = milhões   ·   bi = bilhões   ·   tri = trilhões"


def cartao(rotulo,valor,abreviar=True):
    """Na folha de pagamento, exiba até os centavos mesmo em painéis compactos."""
    return valor if rotulo=="Salário médio" else compacto(valor,abreviar)


def legenda(p):
    if p.get("abreviar",True) and any(cartao(k,v) != v for k,v in p["cartoes"]):
        return LEGENDA
    return ""


FREQUENCIAS = ("Mensal", "Trimestral", "Semestral")
INTERVALOS = {"T": ("jan–mar", "abr–jun", "jul–set", "out–dez"), "S": ("jan–jun", "jul–dez")}


def agrupar(meses, frequencia):
    if frequencia not in FREQUENCIAS:
        raise ValueError("Escolha Mensal, Trimestral ou Semestral.")
    if meses is None or frequencia == "Mensal":
        return meses
    tamanho, letra = (3, "T") if frequencia == "Trimestral" else (6, "S")
    def converter(mes):
        if mes == "Sem data":
            return mes
        numero = (int(mes[5:]) - 1) // tamanho + 1
        return f"{mes[:4]}-{letra}{numero}"
    # A conversão é feita uma vez por mês, mesmo em arquivos grandes.
    return meses.map({m: converter(m) for m in meses.unique()})


def rotulo(periodo):
    if re.fullmatch(r"\d{4}-(T[1-4]|S[12])", periodo):
        meses = INTERVALOS[periodo[5]][int(periodo[6])-1]
        return f"{periodo} ({meses})"
    return periodo


def descricao(p):
    inicio, fim = p.get("periodo") or "Todos", p.get("ate")
    texto = rotulo(inicio)
    if fim and fim != "Mesmo mês":
        texto += " a " + rotulo(fim)
    if p.get("moeda", "Todas") != "Todas":
        texto += " · " + p["moeda"]
    return (p["frequencia"] + " · " if p.get("frequencia", "Mensal") != "Mensal" else "") + texto


def conferir(meses, periodos, filtro, frequencia, avisos):
    if meses is None or frequencia == "Mensal":
        return
    presentes = meses[filtro & meses.ne("Sem data")]
    if presentes.empty:
        return
    contagens = presentes.groupby(periodos.loc[presentes.index]).nunique()
    n = 3 if frequencia == "Trimestral" else 6
    faltam = contagens[contagens.lt(n)]
    if len(faltam):
        amostra = ", ".join(f"{k} ({v} de {n} meses)" for k,v in faltam.head(3).items())
        aviso = f"Há meses sem registros na seleção de {amostra}."
        if len(faltam)>3:
            aviso += f" Outros {len(faltam)-3} períodos também estão incompletos."
        avisos.append(aviso + " Confira a cobertura antes de comparar os períodos.")


def eixo(chave):
    """Ordem e rótulo compacto. O gráfico deixa uma lacuna entre períodos ausentes."""
    ano = int(chave[:4])
    parte = chave[5:]
    tamanho = {"T":4, "S":2}.get(parte[0],12)
    return ano*tamanho + int(parte.lstrip("TS")), parte + "/" + chave[2:4]


# Os valores originais e os cálculos continuam com sua precisão normal.
# A abreviação é aplicada só no momento de desenhar ou exportar um cartão.
_QUANTIA = re.compile(r"^(?P<prefixo>(?:R\$|[A-Z]{3}|\$|¥|u\.m\.) )?(?P<numero>-?\d{1,3}(?:\.\d{3})+(?:,\d+)?)$")


def compacto(texto, ativo=True):
    if not ativo or not isinstance(texto, str):
        return texto
    m = _QUANTIA.fullmatch(texto)
    if not m:
        return texto
    valor = Decimal(m["numero"].replace(".", "").replace(",", "."))
    for escala, nome in ((12,"tri"), (9,"bi"), (6,"mi"), (3,"mil")):
        if abs(valor) >= 10**escala:
            curto = (valor/Decimal(10**escala)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
            if abs(curto) >= 1000 and escala < 12:
                nome = {3:"mi", 6:"bi", 9:"tri"}[escala]
                curto /= 1000
            numero = format(curto,"f").rstrip("0").rstrip(".") if "." in format(curto,"f") else str(curto)
            return (m["prefixo"] or "") + numero.replace(".", ",") + " " + nome
    return texto
