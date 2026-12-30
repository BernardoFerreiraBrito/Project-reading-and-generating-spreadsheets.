"""Relatório HTML independente do Power BI. Recebe somente indicadores e totais."""

from __future__ import annotations

from html import escape
from math import isfinite
from pathlib import Path
import re

if __package__:
    from .indicadores import formatar as _numero
    from .grafico_sgs import ESTILO_SGS, bloco_sgs
else:
    from indicadores import formatar as _numero
    from grafico_sgs import ESTILO_SGS, bloco_sgs


# Os nomes dos grupos e filtros também podem vir de células preenchidas à mão.
# Oculte o rótulo inteiro se ele contiver um CPF ou caminho de arquivo.
_CPF = re.compile(r"(?<!\d)(?:[\d*]{3}[\s.·-]*){3}[\d*]{2}(?!\d)")
_CAMINHO = re.compile(
    r"""[a-z]:[\\/]|\\|(?:^|[\s(='"])(?:~|\.{0,2})/|(?:file|https?)://"""
    r"|\.(?:xlsx?|xlsm|csv|pbix|pbip)\b", re.IGNORECASE,
)


def _texto(valor) -> str:
    """Formata apenas como texto. Uma célula nunca vira código da página."""
    texto = str(valor).strip()
    if _CPF.search(texto) or _CAMINHO.search(texto):
        return "Informação omitida"
    return escape(texto, quote=True)


def _cartoes(itens) -> str:
    # A lista de definições associa cada nome ao resultado para leitores de tela.
    return "".join(
        f"<div><dt>{_texto(rotulo)}</dt><dd>{_texto(valor)}</dd></div>"
        for rotulo, valor in itens
    )


def _grafico(serie: dict, indice: int) -> str:
    """A tabela e o gráfico usam os mesmos valores. Só a barra é decorativa."""
    titulo = _texto(serie["titulo"])
    itens = serie["itens"]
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
    unidade = "Valor em reais" if moeda else "Total"
    return f"""
    <section class="grafico" aria-labelledby="grafico-{indice}">
      <h2 id="grafico-{indice}">{titulo}</h2>
      <table class="{'divergente' if negativos else 'simples'}">
        <caption>{descricao}</caption>
        <thead><tr><th scope="col">Grupo</th><th scope="col">{unidade}</th></tr></thead>
        <tbody>{''.join(linhas)}</tbody>
      </table>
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
.cartoes,.graficos,.limpeza{display:grid;gap:.9rem;grid-template-columns:repeat(4,minmax(0,1fr))}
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
section p{margin-top:.4rem}.limpeza{margin-top:1rem}
.limpeza dd{font-size:1.2rem}footer{font-size:.9rem}
@media(max-width:48rem){.cartoes,.limpeza{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:29rem){.cartoes,.limpeza{grid-template-columns:1fr}section,.cartoes>div{padding:1rem}}
@media(forced-colors:active){.trilho{border:1px solid CanvasText}.trilho>span{background:CanvasText;forced-color-adjust:none}}
@media print{
 :root{color-scheme:light;--fundo:#fff}body{font-size:10pt}main{padding:0}
 .cartoes,.limpeza{grid-template-columns:repeat(4,minmax(0,1fr))}
 .graficos{display:block}.grafico+.grafico{margin-top:1rem}
 section,.cartoes>div{padding:.75rem}.cartoes dd{font-size:1.12rem}
 .trilho,header{-webkit-print-color-adjust:exact;print-color-adjust:exact}
 h1,h2,caption,thead{break-after:avoid}tr,main>section,.cartoes{break-inside:avoid}
 footer{display:none}
}
"""


def salvar_html(destino: str | Path, painel: dict, resumo: dict) -> Path:
    """Salva um retrato dos filtros atuais. O modo 'x' protege arquivos existentes."""
    destino = Path(destino)
    if destino.suffix.lower() not in {".html", ".htm"}:
        raise ValueError("Escolha um nome com a extensão .html para salvar o relatório.")
    sgs = painel.get("sgs", False)
    tipo = "Banco Central · Séries temporais" if sgs else _texto(painel["tipo"])
    filtros = (
        ("Período", painel.get("periodo") or "Todos"),
        (painel.get("dimensao") or "Categoria", painel.get("categoria") or "Todas"),
        ("Linhas selecionadas", _numero(painel["linhas"])),
    )
    selecao = "".join(
        f"<span>{_texto(nome)} <strong>{_texto(valor)}</strong></span>" for nome, valor in filtros
    )
    desenhar = bloco_sgs if sgs else _grafico
    graficos = "".join(desenhar(serie, i) for i, serie in enumerate(painel["series"], 1))
    if not graficos:
        graficos = "<section><h2>Distribuição</h2><p>Sem dados para os gráficos desta seleção.</p></section>"
    avisos = "".join(f"<li>{_texto(item)}</li>" for item in painel["avisos"])
    if avisos:
        avisos = f'<section class="avisos"><h2>Como interpretar os dados</h2><ul>{avisos}</ul></section>'
    limpeza = _cartoes([
        ("Linhas antes", _numero(resumo["antes"])),
        ("Linhas depois", _numero(resumo["depois"])),
        ("Linhas removidas", _numero(resumo["removidas"])),
        ("Ocorrências", _numero(resumo["ocorrencias"])),
    ])
    pagina = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{tipo} | Task automation project</title>
  <style>{_ESTILO}{ESTILO_SGS if sgs else ""}</style>
</head>
<body>
<main>
  <header>
    <div class="marca"><span class="icone" aria-hidden="true"><i></i><i></i><i></i></span>Task automation project</div>
    <small>Relatório local · Dados da seleção</small>
  </header>
  <h1>{tipo}</h1>
  <p class="filtros">{selecao}</p>
  <dl class="cartoes">{_cartoes(painel["cartoes"])}</dl>
  {avisos}
  <div class="graficos">{graficos}</div>
  <section>
    <h2>Resumo da limpeza</h2>
    <p>Estes números consideram toda a base antes dos filtros. Uma linha pode ter várias ocorrências.</p>
    <dl class="limpeza">{limpeza}</dl>
  </section>
  <footer>Para criar um PDF, pressione Ctrl+P e selecione Salvar como PDF.
  Antes de compartilhar, desative cabeçalhos e rodapés da impressão e revise os nomes dos grupos.</footer>
</main>
</body>
</html>
"""
    with destino.open("x", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(pagina)
    return destino
