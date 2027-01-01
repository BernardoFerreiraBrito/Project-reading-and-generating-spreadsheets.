"""Perfis locais de limpeza. O arquivo JSON guarda escolhas e cabeçalhos."""
from __future__ import annotations

from collections import defaultdict
import json
import os
from pathlib import Path
import re
import unicodedata


from scripts.setores import ARQUIVOS

VERSAO = 1
TIPOS = {"Texto", "Nome", "CPF", "Data", "Data BR", "Data Europa", "Data EUA", "Data Excel", "Valor", "Produto", "Vendedor", "Cidade", "Estado", "Número"}
MODELOS = {"Vendas", "Pessoas", "Financeiro", "Genérico", *ARQUIVOS}
REGRAS = (
    "remover_vazias", "remover_duplicadas", "tirar_espacos", "padronizar_nomes",
    "tratar_cpf", "padronizar_datas", "converter_valores", "revisar_rh", "revisar_campos",
    "detectar_padroes", "remover_invisiveis", "ajustar_numeros", "normalizar_email",
    "unificar_categorias", "limpar_marcadores",
)
_CHAVES = {"versao", "nome", "tipos", "selecionadas", "regras", "modelo", "aba"}

# A pasta de configurações pertence ao usuário e fica fora do código do projeto.
PASTA_PERFIS = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "Task automation project" / "perfis"


def _rotulo(texto, campo, limite):
    """Barra exemplos comuns de dados colados no lugar de um cabeçalho."""
    if not isinstance(texto, str) or not texto.strip() or len(texto) > limite:
        raise ValueError(f"Confira {campo}. Use um texto de 1 a {limite} caracteres.")
    if (not texto.isprintable() or texto.lstrip().startswith("=")
            or re.search(r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)|\S+@\S+\.\S+", texto)
            or re.search(r"\\|://|^[a-zA-Z]:/|^(?:\.{0,2}|~)/|[.](?:xlsx?|csv|json|sqlite3?|db|pbix)$", texto, re.I)):
        raise ValueError(f"Confira {campo}. Evite dados pessoais, nomes de arquivos e caminhos.")


def criar_perfil(nome, tipos, selecionadas, regras, modelo, aba=""):
    """Monta uma cópia das configurações, sem receber células da planilha."""
    _rotulo(nome, "o nome do perfil", 64)
    nome = unicodedata.normalize("NFC", nome.strip())
    if re.search(r'[<>:"/\\|?*]', nome) or nome.endswith("."):
        raise ValueError("Use um nome de perfil sem caracteres especiais de arquivo ou ponto no fim.")
    if not isinstance(modelo, str) or modelo not in MODELOS:
        raise ValueError("Escolha um modelo de relatório disponível.")
    if aba != "":
        _rotulo(aba, "a aba ou tabela", 255)
        if re.search(r"[\[\]:*?/\\]", aba):
            raise ValueError("Confira o nome da aba ou tabela.")
    if not isinstance(tipos, dict) or not tipos:
        raise ValueError("O perfil precisa de colunas com seus respectivos tipos.")
    for coluna, tipo in tipos.items():
        _rotulo(coluna, "o cabeçalho da coluna", 255)
        if not isinstance(tipo, str) or tipo not in TIPOS:
            raise ValueError("Há uma coluna com tipo desconhecido. Confira a aba Colunas.")
    if (not isinstance(selecionadas, list) or not selecionadas
            or any(not isinstance(c, str) or c not in tipos for c in selecionadas)
            or len(set(selecionadas)) != len(selecionadas)):
        raise ValueError("Marque pelo menos uma coluna válida e confira se há repetições.")
    if not isinstance(regras, dict) or any(k not in REGRAS or type(v) is not bool for k, v in regras.items()):
        raise ValueError("Confira os nomes e os estados das regras de limpeza.")
    # Uma regra ausente começa desligada. Nunca ative uma opção por conta própria.
    return {
        "versao": VERSAO, "nome": nome, "tipos": dict(tipos),
        "selecionadas": list(selecionadas), "regras": {k: regras.get(k, False) for k in REGRAS},
        "modelo": modelo, "aba": aba,
    }


def _validar(perfil):
    """Recusa campos adicionais e versões incompatíveis na gravação e na leitura."""
    if (not isinstance(perfil, dict) or set(perfil) != _CHAVES
            or type(perfil["versao"]) is not int or perfil["versao"] != VERSAO):
        raise ValueError("Formato ou versão do perfil incompatível.")
    return criar_perfil(perfil["nome"], perfil["tipos"], perfil["selecionadas"],
                        perfil["regras"], perfil["modelo"], perfil["aba"])


def salvar_perfil(perfil, pasta=None) -> Path:
    """Cria um JSON local. O modo 'x' impede substituir um perfil já salvo."""
    valido = _validar(perfil)
    pasta = PASTA_PERFIS if pasta is None else Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    nome = valido["nome"].casefold()
    destino = pasta / f"perfil-{nome}.json"
    texto = json.dumps(valido, ensure_ascii=False, indent=2) + "\n"
    if len(texto.encode("utf-8")) > 2_000_000:
        raise ValueError("Perfil grande demais. Confira se os cabeçalhos estão corretos.")
    try:
        with destino.open("x", encoding="utf-8", newline="\n") as arquivo:
            arquivo.write(texto)
    except FileExistsError:
        raise FileExistsError("Já existe um perfil com esse nome. Escolha outro nome.") from None
    return destino


def listar_perfis(pasta=None, avisos=None) -> list[dict]:
    """Lê os JSONs válidos. Passe uma lista vazia em avisos para colher os alertas."""
    pasta = PASTA_PERFIS if pasta is None else Path(pasta)
    encontrados = {}
    for caminho in sorted(pasta.glob("*.json")):
        try:
            if caminho.is_symlink() or not caminho.is_file() or caminho.stat().st_size > 2_000_000:
                raise ValueError("Arquivo fora do formato esperado.")
            perfil = _validar(json.loads(caminho.read_text(encoding="utf-8-sig")))
            chave = perfil["nome"].casefold()
            if chave in encontrados:
                raise ValueError("Nome repetido.")
            encontrados[chave] = perfil
        except (ValueError, OSError, RecursionError):
            # Um perfil corrompido não impede usar os demais.
            if avisos is not None:
                avisos.append(f"Perfil ignorado ({caminho.name}). Confira o formato, a versão e o nome.")
    return [encontrados[chave] for chave in sorted(encontrados)]


def _normalizar(nome):
    """Converte, por exemplo, 'PREÇO_final' e 'Preço final' em 'preco final'."""
    letras = unicodedata.normalize("NFKD", nome.casefold())
    simples = "".join(c for c in letras if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", simples)) or nome


# Termos genéricos como "Valor" e "Data" não identificam sozinhos o tipo de negócio.
# Evitamos, por exemplo, confundir o preço unitário com o total da venda.
_GRUPOS = (
    ("total", "preco final", "valor total", "valor final", "total da venda", "total venda"),
    ("quantidade", "qtd", "qtde"),
    ("cidade", "municipio"),
    ("data da venda", "data venda"),
    ("cpf cliente", "cpf do cliente"),
    ("valor unitario", "preco unitario"),
)
_SINONIMOS = {termo: grupo[0] for grupo in _GRUPOS for termo in grupo}


def _equivalente(nome):
    chave = _normalizar(nome)
    return _SINONIMOS.get(chave, chave)


def sugerir_mapa(perfil, colunas) -> dict[str, str]:
    """Associa nome esperado ao recebido. Em caso de dúvida a sugestão fica vazia."""
    mapa = dict.fromkeys(perfil["tipos"], "")
    usadas = set()
    # O pandas costuma numerar colunas repetidas como Total, Total.1, Total.2.
    # A pessoa precisa escolher explicitamente qual delas corresponde ao perfil.
    repetidas = {re.sub(r"\.\d+$", "", c) for c in colunas if re.search(r"\.\d+$", c)}
    for chave in (str, _normalizar, _equivalente):
        esperadas, recebidas = defaultdict(list), defaultdict(list)
        for nome in mapa:
            if not mapa[nome]:
                esperadas[chave(nome)].append(nome)
        for nome in colunas:
            if nome not in usadas:
                recebidas[chave(nome)].append(nome)
        for grupo, destinos in esperadas.items():
            opcoes = recebidas[grupo]
            if len(destinos) == len(opcoes) == 1 and opcoes[0] not in repetidas:
                mapa[destinos[0]] = opcoes[0]
                usadas.add(opcoes[0])
    return mapa


def validar_mapa(perfil, colunas, mapa) -> None:
    """Valida inclusive as escolhas manuais antes de permitir a renomeação."""
    atuais = set(colunas)
    if len(atuais) != len(colunas):
        raise ValueError("Há cabeçalhos repetidos. Renomeie-os em uma cópia antes de aplicar o perfil.")
    if not isinstance(mapa, dict) or set(mapa) - perfil["tipos"].keys():
        raise ValueError("O mapa contém colunas que não fazem parte do perfil.")
    faltam = [c for c in perfil["selecionadas"] if not mapa.get(c)]
    if faltam:
        raise ValueError("Escolha uma coluna de origem para " + ", ".join(faltam) + ".")
    usadas = set()
    for recebida in mapa.values():
        if recebida == "":
            continue
        if not isinstance(recebida, str) or recebida not in atuais:
            raise ValueError("Uma coluna de origem não está mais disponível. Confira a prévia.")
        if recebida in usadas:
            raise ValueError(f"A coluna {recebida} foi escolhida mais de uma vez.")
        usadas.add(recebida)
    # As extras continuam no arquivo. Nenhuma renomeação pode ocultar uma delas.
    extras = atuais - usadas
    if any(destino in extras for destino, origem in mapa.items() if origem):
        raise ValueError("Uma coluna extra já usa o nome de destino. Revise a correspondência.")


def aplicar_mapa(dados, perfil, mapa):
    """Depois de confirmar na interface, renomeia uma cópia mantendo a ordem original."""
    validar_mapa(perfil, list(dados.columns), mapa)
    renomear = {atual: esperado for esperado, atual in mapa.items() if atual}
    return dados.rename(columns=renomear).copy(deep=True)
