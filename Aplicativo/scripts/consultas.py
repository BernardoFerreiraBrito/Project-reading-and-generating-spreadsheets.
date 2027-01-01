"""Assistente sem rede. Separa a interpretação em português do cálculo dos indicadores."""
from collections import Counter
from decimal import Decimal, InvalidOperation
import re
from scripts.cenarios import chave
from scripts.indicadores import analisar, formatar
from scripts.inclusao import identificar

MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
# Exemplos inventados. A proximidade entre frases ajuda a interpretar perguntas curtas.
EXEMPLOS = {
    "Faturamento": ["quanto vendi", "qual foi o faturamento", "quanto faturamos", "valor das vendas",
                    "receita de vendas", "quanto a loja vendeu", "quanto faturei", "quem mais faturou"],
    "Vendas": ["quantas vendas", "quantos pedidos", "quantas vendas fizemos", "numero de vendas"],
    "Ticket médio": ["ticket medio", "valor medio por venda", "em media quanto vale cada pedido"],
    "Cadastros": ["quantas pessoas", "quantos cadastros", "total de pessoas"],
    "Resumo": ["resuma a planilha", "resumo", "visao geral", "o que mostram os dados", "resuma os dados"],
    "Ajuda": ["ajuda", "o que posso perguntar", "como usar", "quais perguntas posso fazer"],
}


def normalizar(s):
    return " ".join(re.findall(r"[a-z0-9]+",chave(s)))


def _partes(frase):
    # Trigramas de caracteres toleram pequenos erros sem enviar a frase para uma API.
    frase = " "+normalizar(frase)+" "
    return Counter(frase[i:i+3] for i in range(len(frase)-2))


def _proximidade(a,b):
    return 2*sum((a & b).values()) / max(1,sum(a.values())+sum(b.values()))


def intencao(pergunta, opcoes):
    """Vizinhos mais próximos entre intenções disponíveis. Não invente uma resposta ambígua."""
    alvo = _partes(pergunta)
    candidatos = []
    for opcao in opcoes:
        amostras = [opcao,*EXEMPLOS.get(opcao,[])]
        nota = max(_proximidade(alvo,_partes(exemplo)) for exemplo in amostras)
        candidatos.append((nota,opcao))
    candidatos.sort(reverse=True)
    if candidatos and candidatos[0][0]>=.68 and (len(candidatos)==1 or candidatos[0][0]-candidatos[1][0]>.10):
        return candidatos[0][1]


def _valor(texto):
    t = re.sub(r"^(?:[A-Z]{3}|u\.m\.|R?\$)\s+", "", str(texto)).replace("%","").replace(".","").replace(",",".").strip()
    try:
        v = Decimal(t)
        return v if v.is_finite() else None
    except InvalidOperation:
        return None


def _periodos(frase, disponiveis):
    padrao = r"\b(" + "|".join(chave(m) for m in MESES) + r")(?: (?:de )?(\d{4}))?\b|\b(\d{4}) (0[1-9]|1[012])\b"
    saida=[]
    for m in re.finditer(padrao,frase):
        mes, ano, ano_iso, numero = m.groups()
        if mes:
            numero = str([chave(x) for x in MESES].index(mes)+1).zfill(2)
        ano = ano or ano_iso
        opcoes = [p for p in disponiveis if p.endswith("-"+numero) and (not ano or p.startswith(ano+"-"))]
        if len(opcoes)>1:
            raise ValueError("Encontrei mais de um ano. Inclua o ano junto ao mês.")
        if not opcoes:
            raise ValueError("Esse mês não tem registros na seleção. Confira a data e o ano.")
        saida.append(opcoes[0])
    if len(saida)>2:
        raise ValueError("Escolha no máximo dois meses para comparar.")
    return saida


class Conversa:
    """Contexto restrito à janela atual. Guarda somente o último indicador e o período."""
    def __init__(self,dados,tipos,modelo):
        self.base = dados.loc[:,[c for c in dados if not identificar(c)]]
        self.tipos, self.modelo = tipos, modelo
        self.painel = analisar(self.base,modelo,tipos=tipos) if len(self.base.columns) else {}
        self.limpar()

    def limpar(self):
        self.ultimo = None
        self.periodo = None

    def sugestoes(self):
        p = self.painel
        nomes = [n for n,v in p.get("cartoes",[]) if _valor(v) is not None]
        meses = [m for m in p.get("periodos",[]) if m!="Sem data"]
        opcoes = ["Resumo"]
        if nomes and p.get("dimensoes"):
            opcoes.append(f'{nomes[0]} por {p["dimensoes"][0]}')
        if nomes and len(meses)>=2:
            opcoes.append(f'Compare {nomes[0]} em {meses[-2]} e {meses[-1]}')
        opcoes.append("Campos vazios")
        return opcoes

    def _consultar(self, nome, periodo=None, dimensao="", categoria="Todas"):
        p = analisar(self.base,self.modelo,periodo=periodo or "Todos",tipos=self.tipos,
                     dimensao=dimensao,categoria=categoria)
        if periodo and p["periodo"]!=periodo or categoria!=p["categoria"]:
            raise ValueError("O filtro não pôde ser aplicado. Confira o mês e o grupo.")
        return dict(p["cartoes"]).get(nome, "—")

    def _grupos(self, nome, dim, periodo, limite, menor):
        if dim=="mês":
            rotulos = [m for m in self.painel["periodos"] if m!="Sem data"]
        else:
            p = analisar(self.base,self.modelo,tipos=self.tipos,dimensao=dim)
            rotulos = p["categorias"]
        if not rotulos:
            return "Não encontrei grupos ou datas válidas na seleção."
        if len(rotulos)>80 or len(rotulos)*len(self.base)>2_000_000:
            return "A comparação é grande. Filtre a base em Exportar e abra o assistente de novo."
        itens = []
        for k in rotulos:
            v = self._consultar(nome,k) if dim=="mês" else self._consultar(nome,periodo,dim,k)
            numero = _valor(v)
            if numero is not None:
                itens.append((numero,k,v))
        if not itens:
            return "Nenhum valor disponível para esse agrupamento."
        if dim!="mês" or limite:
            itens.sort(key=lambda t:t[0],reverse=not menor)
        cab = f"{nome} por {dim}" + (f" em {periodo}" if periodo and dim!="mês" else "")
        exibidos = itens[:limite or 10]
        if limite==1:
            exibidos = [a for a in itens if a[0]==itens[0][0]][:10]
        linhas = [cab]+[f"{k}    ·    {v}" for _,k,v in exibidos]
        if len(exibidos)<len(itens):
            linhas.append(f"Exibindo {len(exibidos)} de {len(itens)} grupos com resultado.")
        if len(itens)<len(rotulos):
            linhas.append("Grupos sem resultado ficaram fora da lista.")
        if dim=="mês" and "Sem data" in self.painel["periodos"]:
            linhas.append("Registros sem data válida ficaram fora dos meses.")
        return "\n".join(linhas)

    def responder(self,pergunta):
        from scripts.assistente import responder
        p = self.painel
        if not p:
            return "Selecione uma coluna de análise."
        q = normalizar(pergunta[:300])
        if not q:
            return "Digite uma pergunta."
        if len(pergunta)>300:
            return "Faça uma pergunta de até 300 caracteres."
        if q in ("resumo","visao geral","resuma a planilha","resuma os dados"):
            self.limpar()
            return f'{p["tipo"]}   ·   {p["linhas"]} linhas\n' + "\n".join(
                f"{nome}   {v}" for nome,v in p["cartoes"]) + ("\n"+p["avisos"][0] if p["avisos"] else "")
        if q in ("ajuda","o que posso perguntar","como usar"):
            return "Indicadores disponíveis\n" + " · ".join(n for n,_ in p["cartoes"]) + (
                "\nAgrupe por " + ", ".join(p["dimensoes"]) if p["dimensoes"] else "") + (
                "\nVocê também pode perguntar “E por mês?” depois de consultar um indicador." if p["periodos"] else "")
        if q in ("como calculou","como voce calculou","explique","como foi calculado"):
            if self.ultimo == "Ticket médio":
                return "Faturamento dividido pelo número de vendas, inclusive as sem valor. Com ID de venda, conto os IDs distintos e preenchidos."
            if self.ultimo == "Faturamento":
                return "Somo os totais válidos. Se não houver a coluna Total, uso quantidade vezes preço unitário quando ambos estão disponíveis."
            return "Uso os mesmos indicadores do painel e a seleção desta janela. Abra Relatório para ver os critérios e filtros."
        # Perguntas de qualidade e cálculos por coluna continuam disponíveis.
        if re.match(r"^(?:soma|media|distintos|vazios|minimo|maximo) (?:de|em|da|do|na|no) ",q):
            self.limpar()
            return responder(self.base,self.tipos,pergunta,self.modelo)
        if re.search(r"\b(?:apague|exclua|delete|altere|envie|execute|select|insert|drop|update)\b",q):
            return "O assistente só consulta indicadores. Para fazer correções, use F11."
        try:
            meses = _periodos(q,p["periodos"])
        except ValueError as erro:
            return str(erro)
        if re.search(r"\b(?:19|20)\d{2}\b",q) and not meses:
            return "Para filtrar por data, informe mês e ano, por exemplo, janeiro de 2025."
        opcoes = dict(p["cartoes"])
        definidas = [n for n in opcoes if re.search(r"\b"+re.escape(normalizar(n))+r"\b",q)]
        if len(definidas)>1:
            return "Informe apenas um indicador por pergunta."
        nome = definidas[0] if definidas else None
        if self.modelo=="Vendas" and not nome:
            if re.search(r"\b(?:fatur\w*|receita|vendeu|vendi|vendemos|venderam|vendeu|vendas em reais)\b",q):
                nome="Faturamento"
            elif re.search(r"\b(?:ticket|tique|valor medio por venda)\b",q):
                nome="Ticket médio"
            elif re.search(r"\b(?:pedidos|quantas vendas)\b",q):
                nome="Vendas"
        if self.modelo=="Vendas" and (q.startswith("valor das vendas") or "receita de vendas" in q):
            nome="Faturamento"
        continua = bool(re.match(r"^(e |agora |por |compare |comparar |em )",q))
        if not nome and continua:
            nome = self.ultimo
        if not nome:
            nome = intencao(q,opcoes)
        if not nome:
            if continua and (meses or "por " in q):
                return "Pergunte primeiro por um indicador, como " + next(iter(opcoes),"Total") + "."
            return responder(self.base,self.tipos,pergunta,self.modelo)
        dim = ""
        if re.search(r"\b(?:por mes|mensal|mes a mes|qual mes|que mes)\b",q):
            dim = "mês"
        candidatos=[d for d in p["dimensoes"] if re.search(r"\b"+re.escape(normalizar(d))+r"s?\b",q)]
        if "quem" in q and "Vendedor" in p["dimensoes"] and not candidatos:
            candidatos=["Vendedor"]
        if len(candidatos)>1 or dim and candidatos:
            return "Escolha apenas um agrupamento por pergunta."
        if candidatos:
            dim=candidatos[0]
        if " por " in " "+q and not dim and "por venda" not in q:
            return "Escolha um agrupamento disponível. " + ", ".join([*p["dimensoes"],"mês"])
        # Não ignore qualificadores. Uma categoria só vale se houver correspondência exata.
        permitidas = set(("qual quais foi foram houve a o as os meu minha minhas meus de da das do dos "
                          "em no na nos nas e um uma mes meses por agora que quanto quantos quantas "
                          "total top maior menor mais menos compare comparar variacao entre contra "
                          "mensal liderou quem reais geral para este isso essa tem teve").split())
        permitidas.update(normalizar(nome).split())
        permitidas.update(normalizar(dim).split())
        if dim:
            permitidas.add(normalizar(dim)+"s")
        for frase in EXEMPLOS.get(nome,[]):
            permitidas.update(frase.split())
        if nome=="Faturamento":
            permitidas.update(("vendeu","vendemos","venderam","fatura","faturou","faturamos"))
        for mes in MESES:
            permitidas.add(chave(mes))
        restante = re.sub(r"\b(?:19|20)\d\d (?:0[1-9]|1[012])\b|\b(?:19|20)\d\d\b|\btop \d{1,2}\b","",q)
        extras = set(restante.split()) - permitidas
        if extras:
            criterio = re.search(r"\b(?:em|de|da|do|na|no|para) (.+)$",q)
            aviso = ("Não reconheci todo o filtro. Confira a categoria em Relatório ou indique um "
                     "grupo disponível. Nenhum total geral foi usado.")
            if not criterio or dim or meses or len(self.base)>50000:
                return aviso
            candidatos = []
            for eixo in p["dimensoes"]:
                dados = analisar(self.base,self.modelo,dimensao=eixo,tipos=self.tipos)
                for valor in dados["categorias"]:
                    if normalizar(valor)==criterio[1] and valor not in ("Rótulo oculto","Sem categoria"):
                        candidatos.append((eixo,valor))
            if len(candidatos)!=1:
                return aviso
            eixo,valor = candidatos[0]
            resultado = self._consultar(nome,None,eixo,valor)
            self.limpar()
            return f"{nome}   {resultado}   ·   {eixo}   {valor}"
        if re.search(r"\b(?:antes|depois|entre)\b",q) and len(meses)!=2:
            return "Para comparar, indique dois meses que existam na base."
        if (q.startswith(("compare ","comparar ")) or "variacao" in q) and len(meses)!=2:
            return "Para comparar, indique dois meses que existam na base."
        if len(meses)==2 and dim:
            return "Compare os meses sem agrupamento ou escolha um único mês para ver os grupos."
        if len(meses)==2:
            a,b=meses
            va,vb=self._consultar(nome,a),self._consultar(nome,b)
            x,y=_valor(va),_valor(vb)
            if x is None or y is None:
                return "Um dos meses está sem valor. Não calculei a variação."
            delta = y-x
            prefixo = re.match(r"^([A-Z]{3}|u\.m\.|R?\$)\s+", va)
            descricao = formatar(delta, prefixo[1] if prefixo else False) + (" pontos percentuais" if "%" in va else "")
            if "%" not in va:
                descricao += ("   ·   " + formatar(delta/abs(x)*100)+"%" if x else "   ·   base zero, sem variação percentual")
            self.ultimo,self.periodo=nome,None
            return f"{nome}\n{a}    {va}\n{b}    {vb}\nDiferença    {descricao}\nComparação pelos valores exibidos no painel."
        periodo = meses[0] if meses else self.periodo if continua else None
        if dim:
            topo = re.search(r"\btop (\d{1,2})\b",q)
            limite = min(10,int(topo[1])) if topo else (1 if re.search(r"\b(mais|maior|menor|menos|liderou)\b",q) else 0)
            if dim=="mês" and meses:
                return "Escolha um mês ou peça a evolução por mês em toda a seleção."
            if dim=="mês":
                periodo=None
            resposta=self._grupos(nome,dim,periodo,limite,bool(re.search(r"\b(menor|menos)\b",q)))
        else:
            v = self._consultar(nome,periodo) if periodo else opcoes[nome]
            resposta=f"{nome}   {v}"+(f"   ·   {periodo}" if periodo else "   ·   toda a seleção")
        self.ultimo,self.periodo=nome,periodo
        return resposta
