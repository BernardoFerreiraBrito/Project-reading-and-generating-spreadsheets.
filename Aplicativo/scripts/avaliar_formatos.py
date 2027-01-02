"""Avaliação independente. Os geradores de treino não importam este arquivo."""
from collections import Counter
import csv
from datetime import date, timedelta, datetime
from decimal import Decimal
import hashlib
from pathlib import Path
import random
import sys

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import pandas as pd
from scripts import aprendizado as ml, diagnostico, leitura, motor

# Gabarito na ordem original. Usamos o formato da célula, sem supor moeda pelo preço.
GABARITO = {
    "tempo": ("Texto","Período","Número"),
    "petroleo": ("Data","Número"),
    "voos": ("Texto","Texto","Número"),
    "restaurante": ("Número","Número","Texto","Sim/não","Texto","Texto","Número"),
    "pinguins": ("Texto","Texto","Número","Número","Número","Número","Texto"),
    "programas": ("Data","Número"),
    "carros": ("Número","Número","Número","Número","Número","Número","Texto","Texto","Texto"),
    "varejo": ("Data","Número"),
}
# Estas oito cópias são exclusivas da avaliação.
REFERENCIAS = {
    "tempo":"5020d00235985ec7ddde45395c53b33f95628df9c1592d89a1e98c53c297b649",
    "petroleo":"e22f5871a9940936c9d29e48ebc229156532cfdc278a484dbf07e4dcfc0c9048",
    "voos":"237d834127d9c6355630d8f443a7a2377b5925923010009b59809ba0b67f4fac",
    "restaurante":"e54cc4d2ce1bff65d32ca60b3e4b802e06bde1d7e7caf6f796f6bf7370e863b0",
    "pinguins":"e07636bd8af74260099ea2f8678e2eabbf35def579940cc76f67061ee16c06c1",
    "programas":"8b1bc96432981689eb6d00de1909fb1f61aa82064418a39104ec186dfd22c539",
    "carros":"c14b8b855ea7ee86cb9736bf8caaf281c4685ca08826f3eb2acaccaaf40f0d5a",
    "varejo":"8d1a3310b741565fd2aaf7b9d34030c92b1fbedbc9ba839f4a50dab8b2dd5c3d",
}


def casos(seed=8219):
    """30 colunas por classe. A rotina de treino usa outros textos, tamanhos e sementes."""
    rng=random.Random(seed)
    for j in range(30):
        grupo={t:[] for t in ("Número","Valor","Texto","CPF","Identificador","Período","Data",
                               "Data e hora","E-mail","Percentual","Sim/não","Horário")}
        for i in range(47):
            dia=date(2017,5,1)+timedelta(days=rng.randrange(2294))
            h=f"{rng.randrange(24):02d}:{rng.randrange(60):02d}"
            n=rng.randrange(1,8500)
            d=rng.randrange(100)
            grupo["Número"].append((f"{n}.{d:02}",f"{n},{d:02}",f"{n:,}.{d:02}",f"{n}.{d:02}e-3",f"({n},{d:02})")[j%5])
            grupo["Valor"].append((rng.choice(["USD ","R$ ","CAD ","€ ","GBP "]) if i<17+j%28 else "")+f"{n}.{d:02}")
            grupo["Texto"].append(rng.choice(["Retirada no balcão","Kit 13","Linha B","Campus Sul","Lote 91","Em revisão"]))
            # Máscaras propositadamente fictícias. A classe CPF descreve o formato, não a validade.
            grupo["CPF"].append(f"000.{n%1000:03d}.{d:03d}-00")
            grupo["Identificador"].append(f"{n:07d}")
            grupo["Período"].append((dia.strftime("%Y-%m"),dia.strftime("%m/%Y"),f"{dia.year}-T{1+(dia.month-1)//3}")[j%3])
            grupo["Data"].append((dia.isoformat(),dia.strftime("%d/%m/%Y"),f"{dia.day} de março de {dia.year}",
                                   f"Oct {dia.day}, {dia.year}",dia.strftime("%m-%d-%Y"))[j%5])
            grupo["Data e hora"].append(dia.isoformat()+("T"+h+":09Z" if j%2 else " "+h))
            grupo["E-mail"].append(f"setor-{n}+caixa@departamento.example.org")
            grupo["Percentual"].append(f"{d}.{n%10} %")
            grupo["Sim/não"].append(rng.choice([("TRUE","FALSE"),("Nao","Sim"),("FALSO","VERDADEIRO"),("Yes","No")][j%4]))
            grupo["Horário"].append(h+(":42" if j%2 else ""))
        for t,vs in grupo.items():
            rng.shuffle(vs)
            for i in range(j%10):
                vs[i]=rng.choice(["","sem registro","#REF!","—","?"])
            yield t,vs


def medir(seed=8219):
    matriz=Counter()
    for t,coluna in casos(seed):
        previsto=ml.obter(coluna,"Amostra")[0]
        matriz[t,previsto]+=1
    return matriz


def comparar(valor, esperado, classe):
    if not esperado:
        return pd.isna(valor) or valor==""
    if classe=="Número":
        return not pd.isna(valor) and Decimal(str(valor))==Decimal(esperado)
    if classe=="Data":
        dia=(datetime.strptime(esperado,"%Y-%m-%d") if "-" in esperado
             else datetime.strptime(esperado,"%b %d %Y"))
        return valor==dia.strftime("%d/%m/%Y")
    return valor==esperado


def publicas(pasta):
    """Compara CSV com csv.reader e resultado com Decimal e datetime, fora do conversor do app."""
    for nome,classes in GABARITO.items():
        arquivo=Path(pasta)/(nome+".csv")
        if hashlib.sha256(arquivo.read_bytes()).hexdigest()!=REFERENCIAS[nome]:
            raise ValueError("A base de avaliação não é a versão esperada.")
        with arquivo.open(encoding="utf-8-sig",newline="") as f:
            colunas,*linhas=csv.reader(f)
        df,_=leitura.ler_arquivo(arquivo)
        assert list(df)==colunas and len(classes)==len(colunas) and df.values.tolist()==linhas
        falhas=[]
        for c,t in zip(colunas,classes):
            tipo=ml.obter(df[c],c)[0]
            if t!=tipo:
                falhas.append((c,t,tipo))
        tipos={c:motor.sugerir_tipo(c) for c in df}
        opcoes,_=diagnostico.inspecionar(df,colunas,tipos,[])
        tipos.update({c:s for c,_,s,_,_ in opcoes if s})
        # Somente conversões de formato. Não retirar duplicatas nem alterar a caixa.
        regras=dict(padronizar_datas=True,converter_valores=True,detectar_padroes=True,revisar_campos=True)
        r=motor.limpar(df,tipos,colunas,regras)
        assert r.dados.index.equals(df.index)
        erros=Counter()
        for linha,origem in zip(r.dados[colunas].itertuples(index=False,name=None),linhas):
            for c,t,x,y in zip(colunas,classes,linha,origem):
                if not comparar(x,y,t):
                    erros[c]+=1
        yield dict(base=nome,linhas=len(df),celulas=df.size,colunas=len(colunas),
                   divergencias=erros,formatos= falhas,avisos=len(r.problemas))


if __name__=="__main__":
    resultado=medir()
    print("Acertos no teste sintético",sum(n for (t,r),n in resultado.items() if t==r),"/",sum(resultado.values()))
    print("Divergências",[(t,r,n) for (t,r),n in resultado.items() if t!=r])
    if len(sys.argv)==2:
        for linha in publicas(sys.argv[1]):
            print(linha)
