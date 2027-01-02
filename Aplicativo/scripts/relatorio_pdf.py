"""Gera um PDF local, com indicadores e valores em texto selecionável."""
from html import unescape
from io import BytesIO
from pathlib import Path
from scripts import modelos, periodos
from scripts.indicadores import formatar
from scripts.relatorio_html import _texto
from scripts.series_sgs import formatar_medida


def seguro(valor):
    return " ".join(unescape(_texto(valor)).split())


def salvar(destino, p):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import os
    destino = Path(destino)
    if destino.suffix.lower() != ".pdf":
        raise ValueError("Escolha um arquivo .pdf.")
    normal, forte = "Helvetica", "Helvetica-Bold"
    pasta = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
    if all((pasta / arq).is_file() for arq in ["arial.ttf", "arialbd.ttf"]):
        for nome, arq in [("TapTexto", "arial.ttf"), ("TapForte", "arialbd.ttf")]:
            if nome not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(nome, str(pasta / arq)))
        normal, forte = "TapTexto", "TapForte"
    buffer = BytesIO()
    c = Canvas(buffer, pagesize=A4, pageCompression=1)
    largura, altura = A4
    c.setTitle("Task automation project - " + p["tipo"])
    c.setAuthor("Task automation project")
    tinta, suave, papel = "#132744", "#445C75", "#EDF3F9"
    paleta = p.get("paleta", "Original")
    cor = modelos.pintar(modelos.tema(p["tipo"]), paleta)["cores"]
    y = 0

    def caixa(x, base, w, h, fundo, raio=5):
        c.setFillColor(HexColor(fundo))
        c.roundRect(x, base, w, h, raio, fill=1, stroke=0)

    def escrever(x, base, texto, tam=10, fonte=normal, tom=tinta, limite=510, direita=False):
        texto = seguro(texto)
        while tam > 8 and c.stringWidth(texto, fonte, tam) > limite:
            tam -= 1
        if c.stringWidth(texto, fonte, tam) > limite:
            texto = texto[:int(limite/3)]
            while texto and c.stringWidth(texto + "...", fonte, tam) > limite:
                texto = texto[:-1]
            texto += "..."
        c.setFillColor(HexColor(tom))
        c.setFont(fonte, tam)
        (c.drawRightString if direita else c.drawString)(x, base, texto)

    def quebrar(rotulo, largura_max, fonte=normal, tamanho=10):
        # Meça o texto real. Um nome comprido pode ocupar mais de uma linha.
        resto = seguro(rotulo)
        linhas = []
        while resto:
            n = min(128, len(resto))
            while n>1 and c.stringWidth(resto[:n], fonte, tamanho)>largura_max:
                n -= 1
            if n<len(resto) and resto[n]!=" ":
                n = max(0,resto.rfind(" ",0,n)) or n
            linhas.append(resto[:n])
            resto = resto[n:].lstrip()
        return linhas or [""]

    def pagina():
        nonlocal y
        if y:
            c.showPage()
        caixa(0, altura-95, largura, 95, tinta, 0)
        caixa(36, altura-36, 14, 14, cor[0], 3)
        escrever(58, altura-33, "TASK AUTOMATION PROJECT     ·     RELATÓRIO", 9, forte, "#E2EDFA")
        escrever(36, altura-72, modelos.tema(p["tipo"])["titulo"] if not p.get("sgs") else
                 "Banco Central  ·  Séries temporais", 23, forte, "#FFFFFF")
        escrever(36, 23, "Relatório local    ·    Confira os filtros antes de compartilhar.", 9, normal, suave)
        escrever(558, 23, f"Página {c.getPageNumber()}", 9, forte, tinta, direita=True)
        y = altura-118

    def titulo(nome):
        nonlocal y
        if y < 112:
            pagina()
        escrever(36, y, nome, 14, forte)
        y -= 13

    def grafico(serie, indice):
        # Reaproveita as mesmas formas da janela e mantém a tabela com valores completos.
        nonlocal y
        t = modelos.pintar(modelos.estilo_serie(p["tipo"], indice, serie), paleta)
        visivel = dict(serie, itens=[(seguro(k), v) for k, v in serie["itens"]])
        c.saveState()
        caixa(36, y-174, 522, 174, t["papel"])
        for tipo, xy, tom, *extra in modelos.desenhar(visivel, t, indice, 500):
            x, base = 47 + xy[0], y - 5 - xy[1]
            c.setFillColor(HexColor(tom))
            c.setStrokeColor(HexColor(tom))
            if tipo == "texto":
                texto, lado, tam, negrito = extra
                c.setFont(forte if negrito else normal, tam * .9)
                imprimir = {"start":c.drawString, "middle":c.drawCentredString, "end":c.drawRightString}
                imprimir[lado](x, base - tam*.3, texto)
            elif tipo == "linha":
                c.setLineWidth(extra[0])
                c.line(x, base, 47+xy[2], y-5-xy[3])
            elif tipo == "ret":
                c.rect(x, base-xy[3], xy[2], xy[3], fill=1, stroke=0)
            elif tipo == "ponto":
                c.circle(x, base, xy[2], fill=1, stroke=0)
            else:
                r = xy[2]
                c.setLineWidth(extra[0])
                c.arc(x-r, base-r, x+r, base+r, startAng=90-xy[3], extent=-min(359.99,xy[4]))
        c.restoreState()
        y -= 183

    pagina()
    periodo = periodos.descricao(p)
    escrever(36, y, f"Período   {periodo}     ·     {p.get('dimensao') or 'Grupo'}   "
             f"{p.get('categoria') or 'Todas'}     ·     Linhas   {p['linhas']}", 10, forte, suave)
    y -= 16
    for i, (nome, v) in enumerate(p["cartoes"]):
        if not i % 2 and y < 130:
            pagina()
        x = 36 + (i % 2)*267
        caixa(x, y-60, 255, 60, tinta)
        caixa(x+11, y-49, 3, 38, cor[i % len(cor)], 1)
        escrever(x+23, y-20, nome, 10, forte, "#DFECF9", 219)
        escrever(x+23, y-45, periodos.cartao(nome,v,p.get("abreviar", True)), 18, forte, "#FFFFFF", 219)
        if i % 2 or i == len(p["cartoes"])-1:
            y -= 68
    if periodos.legenda(p):
        escrever(36,y-6,periodos.legenda(p),9,normal,suave)
    y -= 20
    for i, serie in enumerate(p["series"]):
        itens = serie["itens"]
        if not itens:
            continue
        if y < (90 if p.get("sgs") else 275) + min(len(itens), 5)*24:
            pagina()
        titulo(serie["titulo"])
        if not p.get("sgs"):
            grafico(serie,i)
        pares = serie.get("grafico") == "pares"
        maior = max((abs(v) for _, v in itens if v is not None), default=0) or 1
        negativos = any(v is not None and v < 0 for _, v in itens)
        for k, (nome, valor) in enumerate(itens):
            linhas = quebrar(nome,185)
            altura_linha = 24 + (len(linhas)-1)*13
            if y < 48 + altura_linha:
                pagina()
                titulo(serie["titulo"] + "   ·   continuação")
            if not k % 2:
                caixa(36, y-altura_linha+4, 522, altura_linha-1, papel, 2)
            for j, linha in enumerate(linhas):
                escrever(44, y-13-13*j, linha, 10, normal, tinta, 185)
            numero = formatar_medida(valor) if p.get("sgs") else formatar(valor, serie.get("moeda", False))
            if serie.get("percentual") and valor is not None:
                numero += "%"
            if pares:
                a, b = serie["legendas"]
                numero = f'{a}   {formatar(serie["par"][k], serie.get("moeda",True))}     ·     {b}   {numero}'
            elif valor is not None:
                origem = 320 if negativos else 240
                tamanho = abs(valor)/maior * (80 if negativos else 160)
                caixa(240, y-13, 160, 8, "#DCE5EF", 2)
                if tamanho:
                    caixa(origem - tamanho if valor < 0 else origem, y-13, tamanho, 8,
                          "#84520C" if valor < 0 else "#205C98", 1)
            escrever(550, y-13, numero, 10, forte, tinta, 308 if pares else 140, True)
            y -= altura_linha
        y -= 23
    if p.get("detalhe"):
        detalhe = p["detalhe"]
        for k, fila in enumerate(detalhe["linhas"]):
            if not k or y < 72:
                if y < 125:
                    pagina()
                titulo("Comparação de preços")
                escrever(38, y-12, "    ·    ".join(detalhe["colunas"]), 9, forte)
                y -= 21
            for linha in quebrar("    ·    ".join(map(str, fila)),510,tamanho=9):
                if y<65:
                    pagina()
                    titulo("Comparação de preços   ·   continuação")
                escrever(38, y-12, linha, 9)
                y -= 14
            y -= 6
    if p["avisos"]:
        titulo("Como interpretar os dados")
        from textwrap import wrap
        for aviso in p["avisos"]:
            for linha in wrap(seguro(aviso), 95):
                if y < 63:
                    pagina()
                escrever(38, y-10, linha, 10, normal, suave)
                y -= 15
    c.save()
    with destino.open("xb") as arquivo:
        arquivo.write(buffer.getvalue())
    return destino
