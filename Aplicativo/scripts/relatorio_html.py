"""Relatório HTML local. Recebe somente indicadores e totais."""

from __future__ import annotations

from html import escape
from math import isfinite
from pathlib import Path
import re

if __package__:
    from . import modelos
    from .indicadores import formatar as _numero
    from .grafico_sgs import ESTILO_SGS, bloco_sgs
else:
    import modelos
    from indicadores import formatar as _numero
    from grafico_sgs import ESTILO_SGS, bloco_sgs


# Os nomes dos grupos e filtros também podem vir de células preenchidas à mão.
# Oculte o rótulo inteiro se ele contiver um CPF ou caminho de arquivo.
_CPF = re.compile(r"(?<!\d)(?:[\d*]{3}[\s.·-]*){3}[\d*]{2}(?!\d)")
_CAMINHO = re.compile(
    r"""[a-z]:[\\/]|\\|(?:^|[\s(='"])(?:~|\.{0,2})/|(?:file|https?)://"""
    r"|\.(?:xlsx?|xlsm|csv|json|sqlite3?|db|pbix|pbip)\b", re.IGNORECASE,
)


def _texto(valor) -> str:
    """Formata apenas como texto. Uma célula nunca vira código da página."""
    texto = str(valor).strip()
    if _CPF.search(texto) or _CAMINHO.search(texto):
        return "Informação omitida"
    return escape(texto, quote=True)


from scripts import periodos


def _cartoes(itens, abreviar=True) -> str:
    # A lista de definições associa cada nome ao resultado para leitores de tela.
    return "".join(
        f'<div><dt>{_texto(rotulo)}</dt><dd title="{_texto(valor)}" aria-label="{_texto(valor)}">'
        f'{_texto(periodos.cartao(rotulo, valor, abreviar))}</dd></div>' 
        for rotulo, valor in itens
    )


def _grafico(serie: dict, indice: int, tipo: str, paleta="Original") -> str:
    """A tabela e o gráfico usam os mesmos valores. Só a barra é decorativa."""
    titulo = _texto(serie["titulo"])
    estilo = modelos.pintar(modelos.estilo_serie(tipo, indice-1, serie), paleta)
    # Remova informações pessoais antes de abreviar qualquer rótulo desenhado.
    visivel = dict(serie, itens=[("Informação omitida" if _texto(k) == "Informação omitida" else k, v)
                                 for k, v in serie["itens"]])
    figura = modelos.svg(visivel, estilo, indice-1, _texto)
    lateral = " lateral" if tipo == "Pessoas" and serie.get("grafico") == "rosca" else ""
    itens = serie["itens"]
    if serie.get("grafico") == "pares":
        return f'<section class="grafico"><h2>{titulo}</h2>{figura}<p>Valores na tabela de comparação.</p></section>'
    if not itens:
        return f"<section><h2>{titulo}</h2><p>Sem dados para este gráfico.</p></section>"
    moeda = serie["moeda"]
    validos = [v for _, v in itens if isfinite(v)]
    maior = max((abs(v) for v in validos), default=0)
    negativos = any(v < 0 for v in validos)
    escala = 50 if negativos else 100
    origem = 50 if negativos else 0
    if negativos:
        descricao = "O centro marca zero. Valores negativos vão para a esquerda e positivos para a direita."
    elif maior:
        descricao = f"A barra mais longa representa {_numero(maior, moeda)}."
    else:
        descricao = "Não há valores diferentes de zero para desenhar as barras."
    linhas = []
    for categoria, valor in itens:
        tamanho = abs(valor) / maior * escala if maior and isfinite(valor) else 0
        inicio = origem - tamanho if valor < 0 else origem
        classe = "negativo" if valor < 0 else "positivo"
        # Apenas números calculados pelo aplicativo entram no CSS.
        barra = (
            '<span class="trilho" aria-hidden="true">'
            f'<span class="{classe}" style="left:{inicio:.3f}%;width:{tamanho:.3f}%"></span>'
            "</span>"
        )
        linhas.append(
            f'<tr><th scope="row">{_texto(categoria) or "Sem informação"}{barra}</th>'
            f"<td>{_numero(valor, moeda)}</td></tr>"
        )
    unidade = f"Valor em {moeda}" if isinstance(moeda,str) and moeda else "Valor em reais" if moeda else "Variação (%)" if serie.get("percentual") else "Total"
    return f"""
    <section class="grafico{lateral}" aria-labelledby="grafico-{indice}">
      <h2 id="grafico-{indice}">{titulo}</h2>
      {figura}
      <details><summary>Ver tabela · {len(itens)} registros</summary>
      <table class="{'divergente' if negativos else 'simples'}">
        <caption>{descricao}</caption>
        <thead><tr><th scope="col">Grupo</th><th scope="col">{unidade}</th></tr></thead>
        <tbody>{''.join(linhas)}</tbody>
      </table></details>
    </section>"""


_ESTILO = """
*{box-sizing:border-box}
:root{color-scheme:light dark;--fundo:#eff4fa;--papel:#fff;--borda:#c6d3e4;--trilho:#e5ecf6;
 --texto:#102240;--suave:#405472;--ciano:#006974;--verde:#00674d;--lilas:#5a399d;--laranja:#97400b}
@media screen and (prefers-color-scheme:dark){
 :root{--fundo:#090d1b;--papel:#11182c;--borda:#334565;--trilho:#1b2540;
 --texto:#f5f8ff;--suave:#b9c7de;--ciano:#28e3eb;--verde:#43e3b3;--lilas:#c3a9ff;--laranja:#ffb260}
}
body{margin:0;background:var(--fundo);color:var(--texto);font:1rem/1.5 "Segoe UI",sans-serif;
 font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main{max-width:76rem;margin:auto;padding:clamp(.8rem,3vw,2.5rem)}
section,.cartoes>div{border:1px solid var(--borda);border-radius:1rem;background:var(--papel);padding:1.25rem}
header{display:flex;justify-content:space-between;align-items:center;gap:.5rem;flex-wrap:wrap}
.marca{display:flex;align-items:center;gap:.7rem;font-weight:700}
.icone{display:flex;align-items:end;gap:.2rem}
.icone i{background:var(--lilas);height:.65rem;width:.35rem;border-radius:.12rem}
.icone i+i{background:var(--ciano);height:1rem}.icone i+i+i{background:var(--verde);height:1.35rem}
h1,h2,p,dl,dd{margin:0}
h1{font-size:clamp(1.8rem,4vw,2.55rem);line-height:1.2;margin:1.6rem 0 .6rem;letter-spacing:-.025em}
h2{font-size:1.16rem;line-height:1.3}
header small,dt,p,caption,footer{color:var(--suave)}
.filtros{display:flex;flex-wrap:wrap;gap:.5rem 1.5rem}.filtros strong{color:var(--texto)}
.cartoes,.graficos{display:grid;gap:.9rem;grid-template-columns:repeat(4,minmax(0,1fr))}
.cartoes,.graficos,main>section,footer{margin-top:1.1rem}
.cartoes>div{border-top:4px solid var(--cor)}
.cartoes>div,.grafico{--cor:var(--ciano)}
.cartoes>div:nth-child(2),.grafico:nth-child(2){--cor:var(--lilas)}
.cartoes>div:nth-child(3){--cor:var(--verde)}
.cartoes>div:nth-child(4){--cor:var(--laranja)}
dt{font-size:.94rem;font-weight:600}
dd{font-size:clamp(1.35rem,2.35vw,1.8rem);font-weight:700;line-height:1.3;margin-top:.35rem}
.cartoes dd{color:var(--cor)}
.graficos{grid-template-columns:repeat(auto-fit,minmax(min(100%,24rem),1fr));align-items:start}
table{border-collapse:collapse;width:100%;table-layout:fixed}
caption{text-align:left;font-size:.9rem;padding:.5rem 0 .85rem}
th,td{padding:.75rem 0;text-align:left;border-bottom:1px solid var(--borda)}
thead th{font-size:.85rem;color:var(--suave);padding-top:.2rem}
th:last-child,td{text-align:right;width:37%;padding-left:.6rem}
tbody th{font-weight:500}td{font-weight:700}
tbody tr:last-child>*{border:0}
.trilho{display:block;position:relative;background:var(--trilho);height:.55rem;
 border-radius:.45rem;margin-top:.45rem;overflow:hidden}
.trilho>span{position:absolute;top:0;bottom:0;border-radius:inherit;background:var(--cor)}
.trilho>.negativo{background:var(--laranja)}
.divergente .trilho:after{content:"";position:absolute;left:50%;height:100%;border-left:1px solid var(--suave)}
.avisos{border-left:4px solid var(--laranja)}
ul{padding-left:1.25rem;margin:.7rem 0 0}li+li{margin-top:.4rem}
section p{margin-top:.4rem}
footer{font-size:.9rem}
@media(max-width:48rem){.cartoes{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:29rem){.cartoes{grid-template-columns:1fr}section,.cartoes>div{padding:1rem}}
@media(forced-colors:active){.trilho{border:1px solid CanvasText}.trilho>span{background:CanvasText;forced-color-adjust:none}}
@media print{
 :root{color-scheme:light;--fundo:#fff}body{font-size:10pt}main{padding:0}
 .cartoes{grid-template-columns:repeat(4,minmax(0,1fr))}
 .graficos{display:block}.grafico+.grafico{margin-top:1rem}
 section,.cartoes>div{padding:.75rem}.cartoes dd{font-size:1.12rem}
 .trilho,header{-webkit-print-color-adjust:exact;print-color-adjust:exact}
 h1,h2,caption,thead{break-after:avoid}tr,main>section,.cartoes{break-inside:avoid}
 footer{display:none}
}
"""


def _comparacao(detalhe):
    if not detalhe or not detalhe["linhas"]:
        return ""
    cab = "".join(f'<th scope="col">{_texto(c)}</th>' for c in detalhe["colunas"])
    linhas = "".join("<tr>" + "".join(f"<td>{_texto(v)}</td>" for v in linha) + "</tr>"
                     for linha in detalhe["linhas"])
    return (f'<section class="compras"><h2>Comparação de preços</h2><table><thead><tr>{cab}</tr></thead>'
            f'<tbody>{linhas}</tbody></table></section>')


def _cores(t):
    a, b, c, d, _ = t["cores"]
    return (f':root{{color-scheme:dark;--papel:{t["papel"]};--texto:{t["texto"]};--borda:{t["borda"]};'
            f'--trilho:{t["borda"]};--fundo:{t["fundo"]};--suave:{t["suave"]};--ciano:{a};'
            f'--lilas:{b};--verde:{c};--laranja:{d};--topo:{t["topo"]};--chamada:{t["chamada"]}}}')


_PAINEL = """
main{max-width:88rem;padding:1.6rem 2.2rem}
header{padding:.9rem 1.2rem;background:var(--topo);color:var(--chamada);border-radius:.8rem}
header small{color:inherit}.marca{letter-spacing:-.02em}.icone i{background:#ff884a}.icone i+i{background:#16b8e6}
.icone i+i+i{background:#1dc199}
h1{font-size:clamp(1.45rem,3vw,2.25rem);margin:1.1rem 0 .65rem}
.filtros{font-size:.88rem;gap:.6rem}.filtros span{border-radius:.45rem;background:var(--papel);padding:.45rem .8rem}
.filtros strong{margin-left:.55rem}
section,.cartoes>div{border-radius:.85rem;padding:1.05rem 1.25rem}
.cartoes>div{border-top:1px solid var(--borda);border-left:.3rem solid var(--cor)}
.cartoes,.graficos,main>section,footer{margin-top:.85rem}
.graficos{grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:.85rem}
.grafico svg{display:block;width:100%;margin:.85rem auto .5rem;max-width:34rem}
.grafico h2{font-size:1.03rem;font-weight:650}
summary{cursor:pointer;font-size:.84rem;color:var(--suave);padding:.4rem 0 .1rem;font-weight:600}
summary:hover,summary:focus{color:var(--texto);text-decoration:underline}
.avisos{font-size:.93rem}.avisos h2{font-size:1rem}
.compras{overflow-x:auto}.compras table{table-layout:auto;min-width:46rem;margin-top:.75rem}
.compras th,.compras td{text-align:right;width:auto;padding:.75rem .5rem}
.compras th:first-child,.compras td:first-child{text-align:left}
.compras td{font-size:.93rem;font-weight:500}.compras td:nth-child(5){font-weight:700;color:var(--ciano)}
.pessoas .cartoes>div{background:var(--bloco);border:0;box-shadow:0 .25rem .65rem #14194020}
.pessoas .cartoes>div{--bloco:#5830AE}.pessoas .cartoes>div:nth-child(2){--bloco:#A62B5D}
.pessoas .cartoes>div:nth-child(3){--bloco:#086C5C}.pessoas .cartoes>div:nth-child(4){--bloco:#214283}
.pessoas .cartoes dd,.pessoas .cartoes dt{color:white}
.lateral{--papel:#132648;--texto:#f6fbff;--suave:#D2DFF5;--borda:#2C4367;--cor:#46C6FF;color:var(--texto);background:var(--papel)}
.financeiro section,.financeiro .cartoes>div,.financeiro header{box-shadow:0 .18rem .45rem #34204b16}
.financeiro .filtros span{background:#302238;color:#FFB2B7}.financeiro h1,.financeiro h2{color:#D9BAFF}
.estoque .cartoes>div,.logistica .cartoes>div{border:1px solid var(--borda);border-top:4px solid var(--cor)}
.rh .cartoes>div,.comercial .cartoes>div{background:linear-gradient(130deg,var(--papel),var(--topo,var(--papel)))}
.educacao .grafico h2,.estoque .grafico h2{color:var(--ciano)}
.rh h1,.educacao h1,.logistica h1{color:var(--ciano)}
.vendas h1{font-size:1.65rem}.vendas header{border-left:4px solid var(--ciano)}
.vendas .cartoes>div,.vendas section{background:linear-gradient(140deg,#172035,#101726);border-radius:.6rem}
.vendas dt{font-weight:650;font-size:.78rem;text-transform:uppercase;letter-spacing:.04em}
@media(min-width:76rem){.graficos{grid-template-columns:repeat(3,minmax(0,1fr))}
.graficos:has(>section:nth-child(4):last-child){grid-template-columns:repeat(2,minmax(0,1fr))}
.pessoas .graficos:has(>section:nth-child(6)) .lateral:nth-child(2){grid-row:1;grid-column:3}
.pessoas .graficos:has(>section:nth-child(6)) .lateral:nth-child(4){grid-row:2;grid-column:3}}
@media(max-width:43rem){main{padding:.85rem}.cartoes>div{padding:.85rem}.grafico{padding:1rem}}
@media print{main{padding:0}.graficos{display:grid;grid-template-columns:1fr 1fr}
 *{print-color-adjust:exact;-webkit-print-color-adjust:exact}.grafico{break-inside:avoid}.grafico summary{display:none}
 .compras table{min-width:0}.compras td{font-size:8pt}.compras{overflow:visible}}
"""


def salvar_html(destino: str | Path, painel: dict) -> Path:
    """Salva um retrato dos filtros atuais. O modo 'x' protege arquivos existentes."""
    destino = Path(destino)
    if destino.suffix.lower() not in {".html", ".htm"}:
        raise ValueError("Escolha um nome com a extensão .html para salvar o relatório.")
    sgs = painel.get("sgs", False)
    modelo = painel["tipo"]
    paleta = painel.get("paleta", "Original")
    t = modelos.pintar(modelos.tema(modelo), paleta)
    classe = {"Vendas":"vendas", "Financeiro":"financeiro", "Pessoas":"pessoas"}.get(modelo, "geral")
    classe = {"Recursos Humanos":"rh","Educação":"educacao","Comercial":"comercial",
              "Estoque":"estoque","Logística":"logistica"}.get(modelo,classe)
    if paleta in modelos.PALETAS:
        classe = "geral"
    tipo = "Banco Central · Séries temporais" if sgs else t["titulo"] if modelo in modelos.MODELOS else _texto(modelo)
    periodo = periodos.descricao(painel)
    filtros = (
        ("Período", periodo),
        (painel.get("dimensao") or "Categoria", painel.get("categoria") or "Todas"),
        ("Linhas selecionadas", _numero(painel["linhas"])),
    )
    selecao = "".join(
        f"<span>{_texto(nome)} <strong>{_texto(valor)}</strong></span>" for nome, valor in filtros
    )
    desenhar = bloco_sgs if sgs else lambda serie, i: _grafico(serie, i, modelo, paleta)
    graficos = "".join(desenhar(serie, i) for i, serie in enumerate(painel["series"], 1))
    if not graficos:
        graficos = "<section><h2>Distribuição</h2><p>Sem dados para os gráficos desta seleção.</p></section>"
    avisos = "".join(f"<li>{_texto(item)}</li>" for item in painel["avisos"])
    if avisos:
        avisos = f'<section class="avisos"><h2>Como interpretar os dados</h2><ul>{avisos}</ul></section>'
    pagina = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{tipo} | Task automation project</title>
  <style>{_ESTILO}{_cores(t)}{_PAINEL}{ESTILO_SGS if sgs else ""}</style>
</head>
<body class="{classe}">
<main>
  <header>
    <div class="marca"><span class="icone" aria-hidden="true"><i></i><i></i><i></i></span>Task automation project</div>
    <small>Relatório local · Dados da seleção</small>
  </header>
  <h1>{tipo}</h1>
  <p class="filtros">{selecao}</p>
  <dl class="cartoes">{_cartoes(painel["cartoes"], painel.get("abreviar", True))}</dl>
  {('<small>'+periodos.legenda(painel)+'</small>') if periodos.legenda(painel) else ''}
  <div class="graficos">{graficos}</div>
  {_comparacao(painel.get("detalhe"))}
  {avisos}
  <footer>Para criar um PDF, pressione Ctrl+P e selecione Salvar como PDF.
  Antes de compartilhar, desative cabeçalhos e rodapés da impressão e revise os nomes dos grupos.</footer>
</main>
</body>
</html>
"""
    with destino.open("x", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(pagina)
    return destino
