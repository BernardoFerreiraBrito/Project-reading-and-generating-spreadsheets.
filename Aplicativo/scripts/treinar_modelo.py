"""Treino da edição. Não lê arquivos do aplicativo, histórico ou preferências do usuário.

No VS Code, execute para conferir o modelo incluído. Para atualizar as fontes públicas,
forneça os três CSV conhecidos com --fontes. Não há coleta automática de dados.
"""
from collections import Counter
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import random
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import aprendizado as ml, modelo_geral as geral

# A revisão destas colunas é manual. Documentos, endereços e pessoas não são entradas.
# Os links e o processo de revisão estão em docs/EVOLUCAO.md.
FONTES = {
    "dirty_cafe_sales.csv": (
        "e223ddd46fa4d0f35260ac50b0d1af8d8810f5f03d604385afffcba2b2407ab8",
        {"Transaction Date":"Data","Price Per Unit":"Número","Total Spent":"Número",
         "Payment Method":"Texto"}),
    "br.csv": (
        "baca9a181c03b9976456713f0d2fe988c375eed3830facb016a039233fcb35ea",
        {"data_pedido":"Data","valor_unitario":"Valor","categoria":"Texto"}),
    "products.csv": (
        "ae19b6932cf8c7116e6543bf18f9d555460a1413fb66cbad1cf9c5cacd9cb460",
        {"unit_weight_kg":"Número","case_width_cm":"Número","case_height_cm":"Número",
         "case_length_cm":"Número","category":"Texto"}),
}


def extrair(caminhos):
    """Só usa os CSV de estudo revisados. Devolve frequências, sem linhas nem colunas originais."""
    caminhos = list(map(Path,caminhos))
    if len(caminhos)!=len(FONTES) or {p.name for p in caminhos}!=set(FONTES):
        raise ValueError("Forneça apenas os três arquivos públicos indicados em FONTES.")
    perfis = []
    for p in caminhos:
        esperado,campos = FONTES[p.name]
        if p.is_symlink() or p.stat().st_size>4_000_000:
            raise ValueError("Confira a cópia da fonte pública.")
        dados = p.read_bytes()
        if sha256(dados).hexdigest()!=esperado:
            raise ValueError("A fonte diverge da edição revisada. O modelo foi preservado.")
        tabela = list(csv.DictReader(io.StringIO(dados.decode("utf-8-sig"),newline="")))
        for c,tipo in campos.items():
            for i in range(0,len(tabela),200):
                coluna = [linha[c] for linha in tabela[i:i+200]]
                if len(coluna)>=30:
                    perfis.append((ml.perfil(coluna),tipo))
    return perfis


def sinteticos():
    """Gera variações reproduzíveis. Nenhum formato ensinado no aplicativo entra no treino."""
    modelos = list(ml.treinar())
    rng = random.Random(707)
    for tipo,exemplos in ml.EXEMPLOS.items():
        for i in range(32):
            if tipo=="Valor" and i<20:
                n=9 + i%9
                coluna=rng.choices(("12,50","7.20","26,05"),k=30-n)
                coluna+=rng.choices(("R$ 34,00","USD 25.25","€3,90"),k=n)
            elif tipo=="Número":
                coluna=rng.choices(("1.450,90","-3,456.20","10 400,7","3.5","222,1","18"),k=30)
            else:
                coluna=rng.choices(exemplos,k=30)
            coluna.extend(rng.choices(("?","x","sem dado","#REF!"),k=i%8))
            modelos.append((ml.perfil(coluna),tipo))
    return modelos


def montar(publicos):
    contagem=Counter()
    for origem,perfis in (("sintetico",sinteticos()),("publico",publicos)):
        for vetor,rotulo in perfis:
            percentuais=tuple(round(x*100) for x in vetor)
            contagem[origem,rotulo,percentuais]+=1
    linhas=[[fonte,tipo,n,v] for (fonte,tipo,v),n in sorted(contagem.items())]
    objeto={"versao":geral.VERSAO,"esquema":geral.ESQUEMA,"perfis":linhas}
    return json.dumps(objeto,ensure_ascii=False,separators=(",",":")).encode("utf8")


def conferir():
    """Reproduz o recurso a partir dos exemplos agregados, mesmo sem os CSV de terceiros."""
    conteudo=geral.CAMINHO.read_bytes()
    modelo=geral.validar(conteudo)
    publicos=[]
    for origem,rotulo,peso,v in json.loads(conteudo)["perfis"]:
        if origem=="publico":
            publicos.extend([(tuple(x/100 for x in v),rotulo)]*peso)
    if montar(publicos)!=conteudo:
        raise ValueError("O modelo mudou. Gere e avalie uma nova edição antes de distribuir.")
    print(geral.titulo(),f"· {modelo.sinteticos} sintéticos e {modelo.publicos} públicos")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fontes",nargs=3,type=Path)
    parser.add_argument("--destino",type=Path)
    args=parser.parse_args()
    if not args.fontes and not args.destino:
        conferir()
    elif args.fontes and args.destino and args.destino.suffix==".json":
        conteudo=montar(extrair(args.fontes))
        with args.destino.open("xb") as f:
            f.write(conteudo)
        print("SHA-256 do candidato",sha256(conteudo).hexdigest())
    else:
        parser.error("Informe --fontes com os três CSV e --destino com um novo arquivo .json.")
