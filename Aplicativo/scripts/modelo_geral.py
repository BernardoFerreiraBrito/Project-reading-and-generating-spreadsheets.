"""Modelo de formatos distribuído com o aplicativo. Não acessa a conta do usuário."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

VERSAO = "1.1.0"
ESQUEMA = 2
ARQUIVO = "recursos/modelo-geral.json"
CAMINHO = Path(__file__).resolve().parents[1] / ARQUIVO
# Hash do recurso aprovado para esta versão. O atualizador verifica o ZIP separadamente.
RESUMO = "fabf81ac869b3cdeb680d2ff3c296308bea0ca1a160e70c8ef0c00ebc857e84a"
CLASSES = ("Data", "Número", "Valor", "CPF", "E-mail", "Percentual", "Sim/não",
           "Horário", "Identificador", "Texto", "Período", "Data e hora")


@dataclass(frozen=True)
class Modelo:
    exemplos: tuple
    sinteticos: int
    publicos: int


def validar(conteudo):
    """Somente um recurso de dados com o formato previsto. Não interpreta código."""
    if len(conteudo)>262144 or sha256(conteudo).hexdigest()!=RESUMO:
        raise ValueError("O modelo geral não corresponde a esta edição.")
    objeto=json.loads(conteudo)
    if objeto["versao"]!=VERSAO or objeto["esquema"]!=ESQUEMA:
        raise ValueError("Versão incompatível do modelo de formatos.")
    exemplos=[]
    contagem=Counter()
    # Cada linha reúne vetores iguais. O peso preserva os votos dos sete vizinhos.
    for origem,classe,peso,vetor in objeto["perfis"]:
        if (origem not in ("sintetico","publico") or classe not in CLASSES or
                type(peso) is not int or not 1<=peso<=5000 or len(exemplos)+peso>10000 or
                len(vetor)!=12 or any(type(x) is not int or not 0<=x<=100 for x in vetor)):
            raise ValueError("Perfil incompatível no modelo geral.")
        exemplos.extend([(tuple(x/100 for x in vetor),classe)]*peso)
        contagem[origem]+=peso
    if {t for _,t in exemplos}!=set(CLASSES) or not contagem["publico"]:
        raise ValueError("Faltam exemplos no modelo geral.")
    return Modelo(tuple(exemplos),contagem["sintetico"],contagem["publico"])


@lru_cache(maxsize=1)
def obter():
    """Se o recurso estiver ausente ou corrompido, a limpeza básica continua disponível."""
    try:
        with CAMINHO.open("rb") as origem:
            return validar(origem.read(262145))
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        return None


def titulo():
    modelo=obter()
    return (f"Modelo geral {VERSAO} · {len(modelo.exemplos)} perfis" if modelo
            else "Modelo geral indisponível · usando exemplos de reserva")


def conferir_pacote(pasta):
    """A compilação para Windows só é liberada com o recurso validado no pacote."""
    arquivo=Path(pasta)/ARQUIVO
    validar(arquivo.read_bytes())
    return {"versao":VERSAO, "sha256":RESUMO, "arquivo":ARQUIVO}
