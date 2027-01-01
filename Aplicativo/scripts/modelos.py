"""Estilos e desenhos comuns à janela (Canvas) e à página salva (SVG)."""
import math
from scripts import periodos


if __package__:
    from .indicadores import formatar
else:
    from indicadores import formatar

# Título, superfície, cartão, borda, texto, legenda, cabeçalho, texto do topo e destaques.
MODELOS = {
    "Estoque": ("Estoque e reposição", "#071918", "#102A29", "#284845", "#F0FFFB",
                "#AECEC6", "#103630", "#BEFFEF", ("#43E7C6", "#FFBB60", "#84B9FF", "#F9908B", "#BCF188")),
    "Recursos Humanos": ("Recursos humanos", "#181326", "#251C39", "#46355B", "#FFF6FE",
                "#D9CEE9", "#302049", "#F1DDFF", ("#D3A5FF", "#FF91B0", "#5DE1C7", "#85BFFF", "#FFDB86")),
    "Comercial": ("Comercial · Oportunidades", "#09112B", "#151F42", "#354679", "#F7F8FF",
                "#CCD8F5", "#192658", "#DEEAFF", ("#7BA9FF", "#6DF0CE", "#FFB96F", "#C4A4FF", "#FD91AB")),
    "Educação": ("Educação · Desempenho", "#0A1727", "#102A3F", "#355774", "#F0FBFF",
                "#B9D4E9", "#193958", "#FFF3BA", ("#FFDB78", "#5DD5F9", "#9AE7AB", "#ECA8FF", "#FFA184")),
    "Logística": ("Logística · Entregas", "#10151F", "#202936", "#394E65", "#FAFCFF",
                "#C0D4E9", "#243344", "#FFE3CA", ("#FFAD67", "#79CEFF", "#74E6C1", "#FF8FA1", "#C9B7FF")),
    "Pessoas": ("Gestão de pessoas", "#0B1226", "#151F38", "#2B3B61", "#F3F6FF",
                "#BCC9E8", "#18254A", "#F3F6FF", ("#BAA3FF", "#FF8DB7", "#4FE0B3", "#80BAFF", "#FFC674")),
    "Financeiro": ("Financeiro", "#0D1021", "#181D35", "#323955", "#F6F4FF",
                   "#C4C7E2", "#141930", "#DEC9FF", ("#C598FF", "#FF9497", "#68C9FF", "#FFC578", "#52D6AC")),
    "Vendas": ("Vendas e faturamento", "#090D17", "#131B2C", "#26334A", "#F6FAFF",
               "#B0C1D8", "#0E1422", "#F6FAFF", ("#FF903C", "#36CEFC", "#56E5AD", "#AFA1FF", "#528FFF")),
}
BLOCOS_PESSOAS = ("#5830AE", "#A62B5D", "#086C5C", "#214283")
CONTRASTE = ("#000000", "#000000", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#000000",
             "#FFFFFF", ("#00FFFF", "#FFD956", "#6BFF9C", "#F1C9FF", "#FFFFFF"))


PALETAS = {
    "Azul e âmbar": ("#8DD1FF", "#FFD373", "#EBD9FF", "#FFECAD", "#99ADFF"),
    "Oceano": ("#66DDEE", "#B0CAFF", "#D5BFFF", "#F0F5FF", "#A7FFF4"),
    "Contraste": CONTRASTE[-1],
}


def pintar(tema_base, paleta):
    if paleta not in PALETAS:
        return tema_base
    return dict(tema_base, fundo="#070F20", papel="#112440", borda="#53678C",
                texto="#FFFFFF", suave="#D5E3F5", topo="#091428", chamada="#FFFFFF",
                cores=PALETAS[paleta]) if paleta != "Contraste" else tema("Genérico", True) | {"titulo": tema_base["titulo"]}


def tema(tipo, contraste=False):
    titulo, *cores = MODELOS.get(tipo, ("Visão geral", *MODELOS["Vendas"][1:]))
    return dict(zip(("titulo", "fundo", "papel", "borda", "texto", "suave", "topo", "chamada", "cores"),
                    (titulo, *(CONTRASTE if contraste else cores))))


def estilo_serie(tipo, i, serie, contraste=False):
    """A coluna lateral de Pessoas destaca a distribuição de cadastros."""
    t = tema(tipo, contraste)
    if tipo == "Pessoas" and serie.get("grafico") == "rosca" and not contraste:
        t.update(papel="#132648", texto="#F6FBFF", suave="#D2DFF5", borda="#2C4367",
                 cores=("#46C6FF", "#FF8AB6", "#5DE4BB", "#BAA0FF", "#FFC468"))
    return t


def desenhar(serie, t, indice, largura=360):
    """Monta figuras simples em uma área de 360 × 164. O Canvas pode variar de largura."""
    formas = []
    w = max(278, largura)
    cores = t["cores"]
    principal = cores[indice % 4]
    def texto(x, y, valor, cor=None, lado="start", tamanho=12, forte=False):
        formas.append(("texto", (x, y), cor or t["texto"], str(valor), lado, tamanho, forte))
    def linha(x, y, x2, y2, cor, espessura=1):
        formas.append(("linha", (x, y, x2, y2), cor, espessura))
    def ret(x, y, a, h, cor):
        formas.append(("ret", (x, y, max(0, a), h), cor))

    def abreviar(nome, limite):
        return nome[:limite-1] + "…" if len(nome) > limite else nome
    def valor(v):
        texto = formatar(v, serie["moeda"]) + ("%" if serie.get("percentual") else "")
        return periodos.compacto(texto, serie.get("abreviar",True))

    itens = serie["itens"]
    estilo = serie.get("grafico", "barras")
    if not itens:
        return formas
    if estilo == "pares":
        # Preços comparados na mesma escala, sem somar propostas concorrentes.
        par = serie["par"]
        nomes = serie["legendas"]
        for i, nome in enumerate(nomes):
            ret(i*w/2 + 1, 6, 9, 9, cores[i])
            texto(i*w/2 + 16, 11, nome, forte=True)
        maior = max([v for _, v in itens] + par) or 1
        for i, (nome, v) in enumerate(itens[:5]):
            y = 33 + i*26
            limite = max(9, int(w*.38/6))
            texto(1, y, abreviar(nome, limite), tamanho=11)
            for k, preco in enumerate((par[i], v)):
                ret(w*.42, y - 8 + 9*k, (w*.58-4)*preco/maior, 6, cores[k])
        if len(itens) > 5:
            texto(w-1, 157, f"5 de {len(itens)} pares · veja a tabela", t["suave"], "end", 10)
        return formas
    if estilo == "rosca" and min(v for _, v in itens) >= 0 and sum(v for _, v in itens) > 0:
        soma = sum(v for _, v in itens)
        # A fatia Outros preserva a soma mesmo quando há muitas categorias.
        partes = itens if len(itens) <= 5 else itens[:4] + [("Demais grupos", sum(v for _, v in itens[4:]))]
        raio = min(54, w * .14)
        centro = raio + 11
        angulo = 0
        for i, (nome, v) in enumerate(partes):
            fracao = v / soma
            a = 360 * fracao
            if a > 0:
                formas.append(("arco", (centro, 80, raio, angulo, a), cores[i], 16))
            angulo += a
            y = 82 + (i - (len(partes) - 1) / 2) * 27
            x = centro * 2 + 12
            ret(x, y - 4, 8, 8, cores[i])
            texto(x+15, y, abreviar(nome, max(7, int((w-x-70)/7))), tamanho=11)
            texto(w-1, y, f"{fracao:.1%}".replace(".", ","), lado="end", forte=True)
        texto(centro, 73, "Grupos", t["suave"], "middle", 10)
        texto(centro, 92, len(itens), lado="middle", tamanho=17, forte=True)
        return formas
    if estilo in {"linha", "colunas"}:
        temporal = serie.get("temporal", True)
        datas = [(k, v) for k, v in itens if k != "Sem data" or not temporal]
        visiveis = datas[-8:] if temporal else datas[:6]
        if not visiveis:
            texto(w/2, 80, "Sem datas válidas neste filtro", lado="middle")
            return formas
        minimo = min(0, min(v for _, v in visiveis))
        maximo = max(0, max(v for _, v in visiveis))
        def y(v):
            return 122 - (v - minimo) / (maximo - minimo or 1) * 93
        for j in range(4):
            linha(2, 29+31*j, w-2, 29+31*j, t["borda"])
        linha(1, y(0), w-1, y(0), t["suave"])
        passo = (w-8)/len(visiveis)
        anterior = None
        for j, (data, v) in enumerate(visiveis):
            x = 4 + (j+.5)*passo
            cor = principal if v >= 0 else cores[1]
            if estilo == "colunas":
                a = min(44, passo*.54)
                ret(x-a/2, min(y(0),y(v)), a, abs(y(v)-y(0)), cor)
            else:
                numero = periodos.eixo(data)[0] if temporal else j
                if anterior and numero == anterior[2]+1:
                    linha(anterior[0], anterior[1], x, y(v), cor, 3)
                anterior = (x, y(v), numero)
                formas.append(("ponto", (x, y(v), 4), cor))
            if passo >= 49 or j % 2 == 0:
                rotulo = periodos.eixo(data)[1] if temporal else abreviar(data, max(3, int(passo/7)))
                texto(x, 139, rotulo, t["suave"], "middle", 11)
        texto(2, 10, "Maior  " + valor(max(v for _, v in visiveis)), t["texto"], forte=True)
        unidade = "períodos" if temporal else "grupos"
        texto(w-1, 157, f"{len(visiveis)} de {len(datas)} {unidade} com dados", t["suave"], "end", 10)
        return formas

    # Se houver negativos, a origem passa para o centro. Nunca faça uma fatia negativa.
    maior = max(abs(v) for _, v in itens) or 1
    negativo = any(v < 0 for _, v in itens)
    visiveis = itens[:5]
    for i, (nome, v) in enumerate(visiveis):
        y = 9 + i * (147 / len(visiveis))
        texto(1, y, abreviar(nome, int((w-126)/7)), tamanho=12)
        texto(w-1, y, valor(v), lado="end", forte=True)
        ret(1, y+10, w-2, 6, t["borda"])
        largura_barra = (w-2) / (2 if negativo else 1)
        zero = 1 + (largura_barra if negativo else 0)
        a = largura_barra * abs(v) / maior
        ret(zero - a if v < 0 else zero, y+10, a, 6, principal if v >= 0 else cores[1])
        if negativo:
            linha(zero, y+7, zero, y+18, t["texto"])
    if len(itens) > 5:
        texto(w-1, 157, f"5 de {len(itens)} grupos · veja a tabela", t["suave"], "end", 10)
    return formas


def exibir(tela, serie, t, indice, escala):
    """Redesenha o gráfico quando a janela muda de tamanho."""
    def redimensionar(evento):
        tela.delete("all")
        zoom = min(escala, evento.width / 278)
        for tipo, xy, cor, *extra in desenhar(serie, t, indice, evento.width/zoom):
            valores = [x*zoom for x in xy]
            x, y, *resto = valores
            if tipo == "texto":
                texto, lado, tam, forte = extra
                tela.create_text(x, y, anchor={"middle":"center", "start":"w", "end":"e"}[lado],
                                 text=texto, fill=cor, font=("Segoe UI", -max(8, round(tam*zoom)),
                                                             "bold" if forte else "normal"))
            elif tipo == "linha":
                tela.create_line(*valores, width=extra[0]*zoom, fill=cor)
            elif tipo == "ret":
                tela.create_rectangle(x, y, x+resto[0], y+resto[1], fill=cor, outline="")
            elif tipo == "ponto":
                r = resto[0]
                tela.create_oval(x-r, y-r, x+r, y+r, fill=cor, outline=t["papel"], width=1)
            else:
                r = resto[0]
                tela.create_arc(x-r, y-r, x+r, y+r, outline=cor, width=extra[0]*zoom, style="arc",
                                start=90-xy[3], extent=-min(xy[4], 359.99))
    tela.bind("<Configure>", redimensionar)


def svg(serie, t, indice, seguro):
    """Somente números e cores controlados viram atributos do SVG."""
    saida = ['<svg viewBox="0 0 360 168" aria-hidden="true" focusable="false">']
    for tipo, xy, cor, *extra in desenhar(serie, t, indice):
        x, y, *r = xy
        if tipo == "texto":
            valor, lado, tamanho, negrito = extra
            saida.append(f'<text x="{x}" y="{y+4}" text-anchor="{lado}" fill="{cor}" font-size="{tamanho}" font-weight="{700 if negrito else 500}">{seguro(valor)}</text>')
        elif tipo == "linha":
            saida.append(f'<line x1="{x}" y1="{y}" x2="{r[0]}" y2="{r[1]}" stroke="{cor}" stroke-width="{extra[0]}"/>')
        elif tipo == "ret":
            saida.append(f'<rect x="{x}" y="{y}" width="{r[0]}" height="{r[1]}" fill="{cor}" rx="2"/>')
        elif tipo == "ponto":
            saida.append(f'<circle cx="{x}" cy="{y}" r="{r[0]}" fill="{cor}" stroke="{t["papel"]}"/>')
        else:
            raio, inicio, angulo = r
            perimetro = math.tau * raio
            saida.append(f'<circle cx="{x}" cy="{y}" r="{raio}" fill="none" stroke="{cor}" stroke-width="{extra[0]}" stroke-dasharray="{perimetro*angulo/360} {perimetro}" transform="rotate({inicio-90} {x} {y})"/>')
    return "".join(saida) + "</svg>"
