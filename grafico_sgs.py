"""Séries temporais SGS para o relatório local. Sem scripts ou recursos externos."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from html import escape


def _ler_data(texto):
    """Datas desconhecidas permanecem na tabela, sem posição no eixo do tempo."""
    try:
        return datetime.strptime(str(texto), "%d/%m/%Y").date()
    except ValueError:
        return None


def _ler_numero(valor):
    try:
        numero = Decimal(str(valor))
        return numero if numero.is_finite() else None
    except InvalidOperation:
        return None


def _br(numero):
    """Preserva os decimais da observação e mostra no mínimo duas casas."""
    if numero is None:
        return "Sem valor"
    inteiro, _, fracao = f"{numero:,f}".partition(".")
    return inteiro.replace(",", ".") + "," + fracao.rstrip("0").ljust(2, "0")


def _svg(linhas, titulo, chave):
    datas = [dia for dia, _, _ in linhas if dia is not None]
    valores = [n for dia, _, n in linhas if dia is not None and n is not None]
    if not valores:
        return "<p>Sem observações com data e valor para desenhar a linha.</p>"

    inicio, fim = min(datas), max(datas)
    minimo, maximo = min(valores), max(valores)
    # Uma série constante fica no centro do quadro. Não inventamos variação.
    if minimo == maximo:
        margem = max(abs(minimo) / 10, Decimal("0.01"))
        minimo, maximo = minimo - margem, maximo + margem

    # A distância horizontal é proporcional aos dias decorridos.
    esquerda, direita, topo, base = 108, 544, 21, 205
    dias = (fim - inicio).days

    def x(dia):
        fracao = (dia - inicio).days / dias if dias else 0.5
        return esquerda + fracao * (direita - esquerda)

    def y(valor):
        return topo + float((maximo - valor) / (maximo - minimo)) * (base - topo)

    grade = []
    for i in range(5):
        nivel = maximo - i * (maximo - minimo) / 4
        altura = y(nivel)
        rotulo = _br(nivel)
        # Apenas o eixo pode usar notação científica. A tabela sempre é exata.
        if len(rotulo) > 11:
            rotulo = f"{nivel:.3E}".replace(".", ",")
        grade.extend([
            f'<line x1="{esquerda}" y1="{altura:.2f}" x2="{direita}" y2="{altura:.2f}"/>',
            f'<text x="{esquerda - 10}" y="{altura + 5:.2f}" text-anchor="end">{rotulo}</text>',
        ])
    if minimo < 0 < maximo:
        grade.append(f'<line class="sgs-zero" x1="{esquerda}" x2="{direita}" '
                     f'y1="{y(0):.2f}" y2="{y(0):.2f}"/>')
    marcas = [(inicio, "start"), (fim, "end")] if dias else [(inicio, "middle")]
    if dias >= 2:
        marcas.insert(1, (inicio + (fim - inicio) / 2, "middle"))
    for dia, ancora in marcas:
        posicao = x(dia)
        grade.extend([
            f'<line x1="{posicao:.2f}" y1="{topo}" x2="{posicao:.2f}" y2="{base}"/>',
            f'<text x="{posicao:.2f}" y="230" text-anchor="{ancora}">{dia:%d/%m/%Y}</text>',
        ])

    # Cada valor ausente interrompe o traço. Um trecho isolado aparece como ponto.
    trechos, pontos = [], []
    for dia, rotulo, valor in linhas:
        if dia is None or valor is None:
            pontos = []
            continue
        if not pontos:
            trechos.append(pontos)
        pontos.append((x(dia), y(valor), f"{rotulo} · {_br(valor)}"))

    desenho = []
    for trecho in trechos:
        if len(trecho) > 1:
            pares = " ".join(f"{px:.2f},{py:.2f}" for px, py, _ in trecho)
            desenho.append(f'<polyline points="{pares}"/>')
        for ponto in trecho:
            px, py, dica = ponto
            ultimo = ponto is trechos[-1][-1]
            if ultimo or len(trecho) == 1 or len(valores) <= 40:
                raio = 5 if ultimo else 3
                desenho.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{raio}">'
                               f'<title>{dica}</title></circle>')

    return f"""
    <svg class="sgs-linha" viewBox="0 0 560 248" role="img"
         aria-labelledby="{chave}-nome {chave}-descricao">
      <title id="{chave}-nome">{titulo} · Valores por data</title>
      <desc id="{chave}-descricao">Eixo horizontal de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}.
        Eixo vertical em valores da série. Mínimo de {_br(min(valores))} e máximo de {_br(max(valores))}.
        A tabela abaixo apresenta todas as observações.</desc>
      <g class="sgs-grade">{''.join(grade)}</g>
      <path class="sgs-eixo" d="M{esquerda},{topo} V{base} H{direita}"/>
      <g class="sgs-dados">{''.join(desenho)}</g>
    </svg>"""


def bloco_sgs(serie: dict, indice: int) -> str:
    """Exibe uma série sem somar ou preencher os valores originais."""
    chave = f"sgs-{int(indice)}"
    cor = "ciano" if int(indice) % 2 else "lilas"
    titulo = escape(str(serie["titulo"]))
    linhas = []
    for texto, valor in serie["itens"]:
        dia = _ler_data(texto)
        rotulo = dia.strftime("%d/%m/%Y") if dia else "Sem data"
        linhas.append((dia, rotulo, _ler_numero(valor)))
    # Mantemos a ordem recebida, inclusive as linhas que não podem ser desenhadas.
    datas = [rotulo for dia, rotulo, _ in linhas if dia is not None]
    periodo = "Sem data"
    if datas:
        periodo = datas[0] if datas[0] == datas[-1] else f"{datas[0]} a {datas[-1]}"
    ultimo = next(((data, n) for dia, data, n in reversed(linhas)
                   if dia is not None and n is not None), None)
    atual = "Sem valor disponível"
    if ultimo:
        atual = f'<strong>{_br(ultimo[1])}</strong> <span>em {ultimo[0]}</span>'
    notas = []
    if any(n is None for _, _, n in linhas):
        notas.append("O traço é interrompido onde falta um valor.")
    if len(datas) < len(linhas):
        notas.append("Registros sem data aparecem apenas na tabela.")
    aviso = f'<p class="sgs-nota">{" ".join(notas)}</p>' if notas else ""
    corpo = "".join(
        f'<tr><th scope="row">{data}</th><td>{_br(n)}</td></tr>'
        for _, data, n in linhas
    )
    return f"""
    <section class="grafico sgs sgs-{cor}" aria-labelledby="{chave}">
      <h2 id="{chave}">{titulo}</h2>
      <p class="sgs-periodo">{periodo}</p>
      <p class="sgs-atual">Último valor disponível<br>{atual}</p>
      {_svg(linhas, titulo, chave)}
      {aviso}
      <div class="sgs-tabela" tabindex="0" role="region" aria-labelledby="{chave}-lista">
        <table>
          <caption id="{chave}-lista">{titulo} · Série completa ({len(linhas)})</caption>
          <thead><tr><th scope="col">Data</th><th scope="col">Valor</th></tr></thead>
          <tbody>{corpo}</tbody>
        </table>
      </div>
    </section>"""


ESTILO_SGS = """
.sgs.sgs-ciano{--cor:var(--ciano)}.sgs.sgs-lilas{--cor:var(--lilas)}
.sgs{min-width:0;border-top:4px solid var(--cor)}
.sgs-periodo,.sgs-nota{font-size:.94rem}
.sgs-atual{font-size:.93rem;margin:1.1rem 0 .5rem}
.sgs-atual strong{font-size:1.75rem;line-height:1.2;color:var(--cor)}
.sgs-atual span{white-space:nowrap}
.sgs-linha{width:100%;max-width:50rem;height:auto;display:block;margin:.75rem auto}
.sgs-grade line{stroke:var(--borda);stroke-dasharray:4 4}
.sgs-grade text{font:16px "Segoe UI",sans-serif;fill:var(--suave)}
.sgs-grade .sgs-zero{stroke:var(--suave);stroke-dasharray:6 3}
.sgs-eixo{stroke:var(--suave);stroke-width:1.25;fill:none}
.sgs-dados polyline{stroke:var(--cor);stroke-width:3;fill:none;stroke-linejoin:round;stroke-linecap:round}
.sgs-dados circle{fill:var(--cor);stroke:var(--papel);stroke-width:1.3}
.sgs-tabela{max-height:19rem;overflow-y:auto;scrollbar-gutter:stable;margin-top:1rem}
.sgs-tabela:focus-visible{outline:3px solid var(--cor);outline-offset:3px}
.sgs-tabela caption{color:var(--texto);font-weight:600}
.sgs-tabela thead th{position:sticky;top:0;background:var(--papel);padding:.55rem 0}
.sgs-tabela th:last-child,.sgs-tabela td{width:53%;padding-right:.4rem}
.sgs-tabela tbody th,.sgs-tabela td{padding-block:.55rem}
@media(forced-colors:active){
 .sgs-dados polyline,.sgs-eixo,.sgs-grade line{stroke:CanvasText}
 .sgs-dados circle,.sgs-grade text{fill:CanvasText}
}
@media print{
 .sgs{break-inside:auto}
 .sgs-linha{max-width:35rem;break-inside:avoid}
 .sgs-atual,.sgs-periodo{break-after:avoid}
 .sgs-tabela{height:auto;max-height:none;overflow:visible;scrollbar-gutter:auto}
 .sgs-tabela thead{display:table-header-group}
 .sgs-tabela thead th{position:static}
 .sgs-tabela tbody th,.sgs-tabela td{padding-block:.3rem}
}
"""
