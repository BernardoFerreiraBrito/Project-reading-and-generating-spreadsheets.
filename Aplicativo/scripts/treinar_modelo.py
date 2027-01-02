"""Treino da edição. Não lê arquivos do aplicativo, histórico ou preferências do usuário.

No VS Code, execute para conferir o modelo incluído. Para atualizar as fontes públicas,
forneça os sete CSV conhecidos com --fontes. Não há coleta automática de dados.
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
    "gas.csv": (
        "5c73d75ac51a0288da47dcdaeecfd7b2be147f19b65b9a5d3f490a952c921f09",
        {"Month": "Período", "Price": "Número"}),
    "seattle.csv": (
        "0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be",
        {"date": "Data", "precipitation": "Número", "temp_max": "Número", "temp_min": "Número", "wind": "Número", "weather": "Texto"}),
    "vendas.csv": (
        "f9953ac6693e587476b4ebf2f0b00d9bb95371ca8c39da4cc6155077b3e417cd",
        {"symbol": "Texto", "date": "Data", "price": "Número"}),
    "cambio.csv": (
        "dc10cdb91b2cc94694e7eeea01ffb061ceb00201d16cb50eeced80b26f9447ab",
        {"Date": "Data", "Exchange rate": "Número"}),
}


def extrair(caminhos):
    """Só usa os CSV de estudo revisados. Devolve frequências, sem linhas nem colunas originais."""
    caminhos = list(map(Path,caminhos))
    if len(caminhos)!=len(FONTES) or {p.name for p in caminhos}!=set(FONTES):
        raise ValueError("Forneça apenas os sete arquivos públicos indicados em FONTES.")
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
                    perfis.append((ml.perfil(coluna,completo=True),tipo))
    return perfis


def sinteticos():
    """Gera variações reproduzíveis. Nenhum formato ensinado no aplicativo entra no treino."""
    modelos = [(v+(0.,0.),tipo) for v,tipo in ml.treinar()]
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
            modelos.append((ml.perfil(coluna,completo=True),tipo))
    modelos.extend(rotinas())
    return modelos


def rotinas():
    """Simula colunas de compras, contabilidade, atendimento, estoque e operações."""
    rng = random.Random(37011)
    for rodada in range(180):
        n = rng.randint(36,96)
        grupos = {t:[] for t in geral.CLASSES}
        for i in range(n):
            ano,mes,dia = rng.randrange(2019,2031),rng.randint(1,12),rng.randint(1,28)
            hora = f"{rng.randrange(24):02d}:{rng.randrange(60):02d}:{rng.randrange(60):02d}"
            data = f"{ano}-{mes:02d}-{dia:02d}"
            q,k = rng.randint(1,92000),rng.randint(1,99)
            preco = f"{q},{k:02d}"
            grupos["Data"].append(rng.choice([data,f"{dia} de abril de {ano}",f"June {dia} {ano}",
                                               f"{dia} octubre {ano}",f"{dia} février {ano}"]))
            grupos["Horário"].append(hora)
            grupos["Data e hora"].append(data + rng.choice(["T"+hora+".100-03:00"," "+hora,"T"+hora+"Z"]))
            grupos["Período"].append(rng.choice([f"{ano}-Q{(mes-1)//3+1}",f"{mes:02d}/{ano}",
                                                f"{ano}/{mes:02d}",f"{(mes-1)//3+1}T{ano}"]))
            grupos["Número"].append((str(q),f"({preco})",preco,f"-{q}.{k}",f"{q:,}.{k:02d}")[rodada%5])
            moeda = rng.choice(["R$ ","MXN ","USD ","EUR ","£ "]) if i/n < .30+.03*(rodada%24) else ""
            grupos["Valor"].append(moeda + (preco if rodada%2 else str(q)))
            grupos["E-mail"].append(f"equipe{q}@filial{k}.example.test")
            grupos["Texto"].append(rng.choice(["Expedição 3","Estornado","Prazo 45 dias","B2B","Filial Oeste"]))
            grupos["Sim/não"].append(rng.choice(["não","SIM","Yes","False","TRUE","nao"]))
            grupos["Percentual"].append(rng.choice([f"-{k},05%",f"{k}.7 %",f"{k}%"]))
            grupos["Identificador"].append(f"{q:08d}")
            grupos["CPF"].append(rng.choice(["999.999.999-99","888.888.888-88","444.444.444-44"]))
        for tipo,serie in grupos.items():
            # Cada amostra traz uma proporção diferente de vazios, erros e formatos intrusos.
            rng.shuffle(serie)
            for i in range(rng.randrange(1,n//4)):
                serie[i] = rng.choice(["",None,"-","n/d","#DIV/0!","indisponível","3.4","25/12/20"])
            yield ml.perfil(serie,completo=True),tipo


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
    parser.add_argument("--fontes",nargs=7,type=Path)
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
        parser.error("Informe --fontes com os sete CSV e --destino com um novo arquivo .json.")
