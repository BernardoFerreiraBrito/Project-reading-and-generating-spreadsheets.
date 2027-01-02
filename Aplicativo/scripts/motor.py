"""Mesma limpeza e mesmo Excel para a janela e para os perfis de pasta.

Este módulo não abre janelas. Recebe escolhas simples do usuário, em vez de
depender de botões, caixas de seleção ou arquivos específicos da interface.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import re
import math
from functools import lru_cache
from datetime import datetime
from decimal import Decimal
from scripts.cenarios import chave, significado
from scripts import qualidade, cenarios
from scripts.conferencia import verificar_excel
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from scripts import series_sgs as sgs, cadastros_rh as rh


@dataclass
class Resultado:
    """A prévia, a revisão e o Excel usam o mesmo resultado da limpeza."""
    dados: pd.DataFrame
    resumo: dict[str, int]
    problemas: list[dict]
    motivos: dict[tuple, list[str]]
    excluidas: dict[object, str]


def sugerir_tipo(nome_coluna: str) -> str:
    """Sugere um tipo com base em palavras comuns no cabeçalho."""
    nome = significado(nome_coluna)
    if nome in {"percentual de comissao","comissao (%)","reajuste salarial (%)","aumento de salario (%)",
                "variacao de salario (%)","salary increase (%)","percentual de aumento de salario"}:
        return "Texto"
    if nome in rh.VALORES:
        return "Valor"
    if nome in {"gtin","zip","sku","cep","id cliente","codigo do produto","branch name","contact phone"}:
        return "Texto"
    if nome in {"lead time days", "base demand", "unit weight kg", "size sqm", "shelf life days",
                "case pack", "case length cm", "case width cm", "case height cm"}:
        return "Número"
    if nome.endswith(("_moeda", " moeda")) or nome in {"moeda", "taxa de juros", "taxa de juros (%)"}:
        return "Texto"
    if nome in {chave(c) for c in cenarios.LUCRO}:
        return "Valor"
    if nome in {"meses", "anos", "periodos", "numero de periodos", "prazo em meses", "prazo em anos",
                "numero de parcelas", "nº parcelas", "media", "quantidade de parcelas"}:
        return "Número"
    if nome in {"a vista", "a prazo", "credito", "creditos", "debito", "debitos", "saldo",
                "custo anterior", "custo atual", "custo medio", "capital inicial", "salario bruto"}:
        return "Valor"
    if nome == "nome do cliente":
        return "Nome"
    from scripts.inclusao import identificar
    if identificar(nome_coluna):
        return "Texto"
    palavras = set(re.findall(r"[a-z0-9]+", nome))
    if (palavras & {"id", "codigo", "cod", "referencia", "sku", "matricula", "cnpj"}
            or re.search(r" (valido|valida|repetido|repetida|origem|original)$", nome)
            or nome.startswith(("tipo de ", "numero do documento", "numero de documento"))):
        return "Texto"
    if palavras & {"hora", "horario", "horas", "timestamp", "time"}:
        return "Texto"  # Evita perder a hora ao padronizar apenas o dia.
    if nome in {"estoque atual", "estoque", "saldo em estoque", "estoque minimo", "ponto de reposicao",
                "nota", "media final", "nota final", "nota da prova", "saldo atual", "minimo"}:
        return "Número"
    if nome in {"frete", "custo medio", "custo do frete", "custo de transporte"}:
        return "Valor"
    if nome in {"entrega prevista", "entrega realizada", "previsao de entrega", "entrega real"}:
        return "Data"
    if "cpf" in palavras:
        return "CPF"
    if palavras & {"data", "date", "nascimento"} or nome in ("admissao", "desligamento", "vencimento"):
        return "Data"
    if palavras & {"quantidade", "qtd", "qtde", "quant"} or nome in {"total de itens", "total de unidades", "parcelas"}:
        return "Número"
    if (palavras & {"valor", "preco", "salario", "faturamento", "receita", "subtotal", "total", "remuneracao"}
            or nome in {"custo", "custo unitario", "parcela", "prestacao", "capital", "principal", "capital inicial",
                        "montante", "juros", "juros pagos", "juros recebidos", "entrada", "entradas", "saida",
                        "saidas", "despesa", "despesas", "salario base"}):
        return "Valor"
    if palavras & {"produto", "item"}:
        return "Produto"
    if palavras & {"vendedor", "seller"}:
        return "Vendedor"
    if palavras & {"cidade", "municipio"}:
        return "Cidade"
    if nome in {"estado", "uf", "sigla uf"}:
        return "Estado"
    if palavras & {"nome", "name"}:
        return "Nome"
    return "Texto"


def _cpf_numeros(valor):
    """Aceita dígitos, a máscara de CPF e inteiros lidos como decimais pelo Excel."""
    texto = str(valor).strip()
    if re.fullmatch(r"[0-9]{9,11}\.0+", texto):
        texto = texto.split(".")[0]
    if not re.fullmatch(r"[0-9]+(?:-[0-9]{2})?|[0-9]{1,3}[. ][0-9]{3}[. ][0-9]{3}[- ]?[0-9]{2}", texto):
        return ""
    return re.sub("[^0-9]", "", texto)


def recuperar_cpf(valor):
    """Só repõe zeros à esquerda. Os dois verificadores precisam já existir."""
    numeros = _cpf_numeros(valor)
    if len(numeros) in (9,10):
        candidato = numeros.zfill(11)
        if validar_cpf(candidato):
            return candidato
    return None


def validar_cpf(valor: object) -> bool:
    """Confere os dígitos verificadores sem transformar CPF em número."""
    digitos = _cpf_numeros(valor)
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False

    def calcular(base: str, pesos: range) -> str:
        soma = sum(int(digito) * peso for digito, peso in zip(base, pesos))
        resto = soma % 11
        return str(0 if resto < 2 else 11 - resto)

    primeiro = calcular(digitos[:9], range(10, 1, -1))
    segundo = calcular(digitos[:9] + primeiro, range(11, 1, -1))
    return digitos[-2:] == primeiro + segundo


def formatar_cpf(valor: object) -> str:
    """Mantém o CPF como texto e aplica a pontuação quando há 11 dígitos."""
    digitos = _cpf_numeros(valor)
    if len(digitos) == 11:
        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"
    # Guarde a informação incompleta para revisão, sem apagar letras ou pontuação.
    return str(valor).strip()


def converter_datas(coluna: pd.Series) -> pd.Series:
    """Interpreta datas completas sem inventar dia/mês e sem trocar datas americanas."""
    texto = coluna.astype("string").str.strip()
    # O dia é o que aparece no documento, inclusive em datas com fuso horário.
    hora = r"(?:[ T](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?)?"
    base = texto.str.extract(r"^(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})|\d{8})" + hora + r"$", expand=False)
    base = base.str.replace(r"[-.]", "/", regex=True)
    iso = base.str.match(r"^\d{4}/", na=False)
    curta = base.str.match(r"^\d{1,2}/\d{1,2}/\d\d$", na=False)
    compacto = base.str.fullmatch(r"\d{8}", na=False)
    datas = pd.to_datetime(base.mask(iso | curta | compacto), format="%d/%m/%Y", errors="coerce")
    for mascara, formato in ((iso, "%Y/%m/%d"), (curta, "%d/%m/%y"), (compacto, "%Y%m%d")):
        if mascara.any():
            datas.loc[mascara] = pd.to_datetime(base[mascara], format=formato, errors="coerce")
    return datas



TIPOS_DATA = {"Data", "Data BR", "Data Europa", "Data EUA", "Data Excel"}
_MESES = {
    nome: i for i, nomes in enumerate((
        "jan janeiro january", "fev fevereiro feb february", "mar marco march",
        "abr abril apr april", "mai maio may", "jun junho june", "jul julho july",
        "ago agosto aug august", "set setembro sep sept september", "out outubro oct october",
        "nov novembro november", "dez dezembro dec december"), 1)
    for nome in nomes.split()
}


for _indice, _meses in enumerate((
    "janvier januar enero gennaio", "fevrier februar febrero febbraio", "mars marz marzo",
    "avril abril aprile", "mai mayo maggio", "juin juni junio giugno", "juillet juli julio luglio",
    "aout august agosto", "septembre september septiembre settembre", "octobre oktober octubre ottobre",
    "novembre november noviembre", "decembre dezember diciembre dicembre"),1):
    _MESES.update(dict.fromkeys(_meses.split(), _indice))


def _data_escrita(texto):
    partes = chave(texto).replace(",", "").replace(".", "").replace(" de ", " ").split()
    if len(partes) != 3:
        return texto
    a, b, ano = partes
    if a in _MESES:
        a, b = b, a
    if b in _MESES and a.isdigit() and len(ano) == 4 and ano.isdigit():
        return f"{ano}/{_MESES[b]}/{a}"
    return texto


def datas_da_fonte(coluna, tipo="Data", nome=None):
    """Apura a ordem por coluna e padrão. Não mistura 12/03/2025 com 03-12-25."""
    bruto = coluna.astype("string").str.strip().fillna("")
    nome = chave(nome if nome is not None else coluna.name or "")
    texto = bruto.copy()
    escritas = bruto.str.contains(r"[A-Za-zÀ-ÿ]{3,}", regex=True)
    if escritas.any():
        texto.loc[escritas] = bruto[escritas].map(_data_escrita)
    # Datas com hora participam da mesma decisão sobre dia e mês.
    texto = texto.str.replace(r"[ T](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?$", "", regex=True)
    ambiguas = pd.Series(False, index=coluna.index)
    padrao = r"^([0-9]{1,2})([/.-])([0-9]{1,2})\2([0-9]{4}|[0-9]{2})$"
    partes = texto.str.extract(padrao)
    # Uma data válida só numa das ordens é evidência. Uma data impossível nunca decide a ordem.
    numericas = partes[0].notna()
    if numericas.any():
        grupos = partes[1]+partes[3].str.len().astype("Int64").astype("string")
        brasileiro = bool(re.search(r"\b(data|nascimento|admissao|vencimento|desligamento|entrega|previsao)\b", nome))
        for _, sub in partes[numericas].groupby(grupos[numericas], sort=False):
            dmy = converter_datas(texto.loc[sub.index])
            trocada = sub[2]+"/"+sub[0]+"/"+sub[3]
            mdy = converter_datas(trocada)
            so_br = dmy.notna() & mdy.isna()
            so_eua = mdy.notna() & dmy.isna()
            duvida = dmy.notna() & mdy.notna() & dmy.ne(mdy)
            if tipo == "Data EUA":
                texto.loc[sub.index] = trocada
            elif tipo not in ("Data BR","Data Europa"):
                # Sem evidência, cabeçalhos em português mantêm a convenção brasileira.
                if so_eua.any() and not so_br.any():
                    texto.loc[sub.index] = trocada
                elif not so_br.any() and not brasileiro or so_eua.any() and so_br.any():
                    ambiguas.loc[sub.index] = duvida
                    texto.loc[so_eua[so_eua].index] = trocada[so_eua]
    datas = converter_datas(texto.mask(ambiguas))
    # Números soltos também podem ser anos ou códigos. O modo automático exige
    # datas de referência na mesma coluna e seriais próximos a esse período.
    serial = bruto.str.fullmatch(r"[0-9]{1,5}(?:\.0+)?")
    if serial.any():
        dias = pd.to_numeric(bruto[serial], errors="coerce")
        candidatos = pd.to_datetime(dias.where(dias.ge(61)), unit="D", origin="1899-12-30",errors="coerce")
        if tipo == "Data Excel":
            datas.loc[candidatos.index] = candidatos
        elif datas.notna().any():
            perto = candidatos.between(datas.min()-pd.Timedelta(days=366), datas.max()+pd.Timedelta(days=366))
            aceitas = candidatos[perto & dias.ge(10000)]
            datas.loc[aceitas.index] = aceitas
    return datas, ambiguas


# Símbolos são unidades. Em nenhum momento adaptamos um preço usando câmbio.
from scripts import moedas
unidade_e_numero = moedas.separar
unidades = moedas.identificar


def converter_valor(valor: object, *, coluna=None) -> float | None:
    """Aceita agrupamentos completos de milhar e preserva decimais sem símbolo de moeda."""
    texto = str(valor).strip().replace("\u00a0", " ").replace("\u202f", " ")
    unidade, texto = unidade_e_numero(texto)
    moeda = unidade in {"BRL","EUR"}
    if texto.startswith("(") and texto.endswith(")"):
        texto = "-" + texto[1:-1].strip()
    if unidade == "CHF":
        texto = texto.replace("’", " ").replace("'", " ")
    if unidade in {"GBP","USD","$","CAD","AUD","NZD","JPY","HKD","SGD","CNY","MXN"} and re.fullmatch(r"[+-]?[0-9]{1,3}(?:,[0-9]{3})+",texto):
        texto = texto.replace(",", "")
    if "R$" in texto:
        return None
    texto = re.sub(r"^([+-])\s+", r"\1", texto)
    if " " in texto:
        if not re.fullmatch(r"[+-]?\d{1,3}(?: \d{3})+(?:[,.]\d+)?", texto):
            return None
        texto = texto.replace(" ", "")
    if re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+,\d+", texto):
        texto = texto.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+\.\d+", texto):
        texto = texto.replace(",", "")
    elif re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+", texto) and (moeda or texto.count(".") > 1):
        texto = texto.replace(".", "")
    elif re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3}){2,}", texto):
        texto = texto.replace(",", "")
    elif re.fullmatch(r"[+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)(?:[eE][+-]?\d+)?", texto):
        texto = texto.replace(",", ".")
    else:
        return None
    numero = float(texto)
    # A conversão para float pode perder dígitos antes mesmo de escrever o Excel.
    # Confira a representação original, ignorando zeros finais sem significado.
    try:
        exato = Decimal(texto)
    except ArithmeticError:
        return None
    digitos = "".join(str(d) for d in exato.as_tuple().digits).rstrip("0")
    if (len(digitos) > 15 or not math.isfinite(numero) or
            Decimal(str(numero)) != exato or 0 < abs(numero) < 2.2250738585072014e-308):
        if coluna is not None:
            raise ValueError(f"A coluna {coluna} contém um número fora da precisão segura do Excel "
                             "(até 15 algarismos significativos). Escolha Texto para preservar os dígitos.")
        return None
    return numero


def _padronizar_rotulo(valor, produto=False):
    """Respeita siglas, marcas com caixa mista, unidades e códigos dos produtos."""
    if not isinstance(valor,str):
        return valor
    def ajustar(m):
        p = m[0]
        if produto and (any(c.isdigit() for c in p) or (p.isupper() and len(p)<=4)
                        or p in {"m²","m³","kg","cm","mm","mL","ml","km","kWh"}
                        or "-" in p or "/" in p):
            return p
        if not (p.isupper() or p.islower() or p.istitle()):
            return p
        if m.start() and p.lower() in {"de","da","do","das","dos","e"}:
            return p.lower()
        return p.title()
    return re.sub(r"\S+", ajustar, valor.strip())


def valor_vazio(valor: object) -> bool:
    """Considera em branco tanto célula vazia quanto texto só com espaços."""
    return pd.isna(valor) or not str(valor).strip()


def limpar(dados, tipos, selecionadas, regras, origens=None, arquivos=None, *, etapa=None, memoria=()) -> Resultado:
    """Modifica apenas a cópia. As linhas são comparadas com todas as colunas."""
    avisar = etapa or (lambda texto: None)
    avisar("Preparando uma cópia dos dados")
    selecionadas = list(dict.fromkeys(selecionadas))
    if not selecionadas:
        raise ValueError("Marque pelo menos uma coluna antes de limpar.")
    if not dados.columns.is_unique:
        raise ValueError("Há colunas com nomes repetidos. Confira os cabeçalhos.")
    if any(nome not in dados.columns for nome in selecionadas):
        raise ValueError("Faltam colunas selecionadas. Confira a correspondência dos nomes.")

    # As declarações não participam de correções automáticas de nomes, caixa ou categorias.
    from scripts.inclusao import identificar
    selecionadas = [c for c in selecionadas if not identificar(c)]
    limpos = dados.copy(deep=True)
    problemas, motivos, excluidas = [], {}, {}
    origens = origens or {}
    arquivo_padrao = Path(arquivos[0]).name if arquivos else ""

    def registrar(indice, coluna, problema, valor_original):
        # No Excel a primeira linha é o cabeçalho. A primeira linha de dados é a 2.
        origem = origens.get(indice, {})
        try:
            linha = int(origem["linha"]) if "linha" in origem else int(indice) + 2
        except (TypeError, ValueError):
            linha = "desconhecida"
        motivos.setdefault((indice, coluna), []).append(problema)
        problemas.append({
            "arquivo": origem.get("arquivo") or arquivo_padrao,
            "linha": linha, "coluna": coluna, "problema": problema,
            "valor_original": "" if pd.isna(valor_original) else str(valor_original),
        })

    def adicionar_status(nome, valores):
        # Se a origem já tinha esse cabeçalho, preserve os valores que vieram
        # dela e reserve o nome esperado pelo relatório para a análise atual.
        if nome in dados.columns:
            antigo = nome + "_origem"
            while antigo in limpos.columns:
                antigo += "_"
            limpos[antigo] = dados.loc[limpos.index, nome]
        limpos[nome] = valores

    avisar("Conferindo linhas e espaços")
    linhas_vazias_removidas = 0
    duplicadas_removidas = 0

    if regras.get("tirar_espacos", False):
        for coluna in selecionadas:
            agrupar = tipos.get(coluna) in {"Nome", "Vendedor", "Cidade", "Produto"}
            limpos[coluna] = limpos[coluna].map(
                lambda valor: (" ".join(valor.split()) if agrupar else valor.strip())
                if isinstance(valor, str) else valor
            )

    from scripts import aprendizado
    extras = {}
    if any(regras.get(c) for c in aprendizado.OPCOES if c != "detectar_padroes"):
        avisar("Aplicando as regras adicionais")
        extras = aprendizado.aplicar(limpos, selecionadas, tipos, regras)

    if regras.get("remover_vazias", False) and not limpos.empty:
        # Em geral a primeira coluna já resolve quase todas as linhas.
        mascara_com_dados = pd.Series(False, index=limpos.index)
        for coluna in limpos:
            faltam = ~mascara_com_dados
            if not faltam.any():
                break
            mascara_com_dados.loc[faltam] = ~limpos.loc[faltam, coluna].map(valor_vazio).astype(bool)
        linhas_vazias_removidas = int((~mascara_com_dados).sum())
        excluidas.update(dict.fromkeys(limpos.index[~mascara_com_dados], "Linha vazia"))
        if linhas_vazias_removidas:
            limpos = limpos.loc[mascara_com_dados].copy()

    cabecalhos = 0
    if regras.get("remover_duplicadas", False):
        # Só remova uma linha de títulos se todos os campos repetirem o cabeçalho.
        if len(dados.columns) >= 2:
            mascara = pd.Series(True, index=limpos.index)
            for c in dados:
                if not mascara.any():
                    break
                mascara &= limpos[c].astype("string").str.strip().str.casefold().eq(str(c).strip().casefold()).fillna(False)
            cabecalhos = int(mascara.sum())
            excluidas.update(dict.fromkeys(limpos.index[mascara], "Cabeçalho repetido"))
            if cabecalhos:
                limpos = limpos.loc[~mascara].copy()
        total_antes = len(limpos)
        repetidas = limpos.duplicated()
        excluidas.update(dict.fromkeys(limpos.index[repetidas], "Linha duplicada"))
        if repetidas.any():
            limpos = limpos.loc[~repetidas].copy()
        duplicadas_removidas = total_antes - len(limpos)

    tipos_para_padronizar = {"Nome", "Produto", "Vendedor", "Cidade"}
    if regras.get("padronizar_nomes", False):
        for coluna in selecionadas:
            if tipos.get(coluna) in tipos_para_padronizar:
                limpos[coluna] = limpos[coluna].map(
                    lambda valor: _padronizar_rotulo(valor, tipos[coluna]=="Produto")
                )
            elif tipos.get(coluna) == "Estado":
                limpos[coluna] = limpos[coluna].map(
                    lambda valor: valor.strip().upper() if isinstance(valor, str) else valor
                )

    usar_rh = regras.get("revisar_rh", False) and rh.aplicavel(selecionadas)
    if usar_rh:
        rh.ajustar(limpos, selecionadas, tipos, regras, registrar, valor_vazio, validar_cpf)
        if regras.get("remover_duplicadas", False):
            iguais, conflitos = rh.duplicatas_equivalentes(
                limpos, selecionadas, tipos, regras, converter_datas, converter_valor, formatar_cpf, dados)
            excluidas.update(dict.fromkeys(iguais, "Matrícula com todas as colunas equivalentes"))
            limpos = limpos.drop(index=iguais)
            duplicadas_removidas += len(iguais)
            for i in conflitos:
                registrar(i, "Matrícula", "Matrícula repetida com dados diferentes. Ambas as linhas foram mantidas.", "")

    recuperados_cpf = 0
    invalidos_cpf = 0
    repetidos_cpf = 0
    if regras.get("tratar_cpf", False):
        if any(tipos.get(c) == "CPF" for c in selecionadas):
            avisar("Verificando os CPFs")
        for coluna in selecionadas:
            if tipos.get(coluna) != "CPF":
                continue
            original = limpos[coluna].copy()
            # A origem fica intacta. O mesmo tratamento vale para pessoas, RH e vendas.
            digitos = original.map(_cpf_numeros)
            curtos = digitos.map(len).isin([9,10])
            if curtos.any():
                recuperados = digitos[curtos].map(recuperar_cpf).dropna()
                recuperados_cpf += len(recuperados)
                digitos.loc[recuperados.index] = recuperados
            validos = digitos.map(validar_cpf).astype(object)
            validos.loc[original.map(valor_vazio).astype(bool)] = pd.NA
            # A repetição é uma informação estatística do painel, nunca um erro.
            digitos_validos = digitos.where(validos.eq(True).fillna(False), "")
            repetidos = digitos_validos.duplicated(keep=False).astype(object)
            repetidos.loc[digitos.eq("")] = pd.NA
            repetidos.loc[validos.eq(False).fillna(False)] = False
            limpos[coluna] = [pd.NA if valor_vazio(v) else formatar_cpf(d if len(d) == 11 else v)
                              for d, v in zip(digitos, original)]
            adicionar_status(f"{coluna}_valido", validos)
            adicionar_status(f"{coluna}_repetido", repetidos)
            invalidos = validos.eq(False).fillna(False).astype(bool)
            duplicados = repetidos.eq(True).fillna(False).astype(bool)
            for indice in limpos.index[invalidos]:
                registrar(
                    indice, coluna, "CPF inválido", original.loc[indice]
                )
            if usar_rh:
                limpos.loc[invalidos, coluna] = pd.NA
            invalidos_cpf += int(invalidos.sum())
            repetidos_cpf += int(duplicados.sum())

    datas_invalidas = 0
    if regras.get("padronizar_datas", False):
        for coluna in selecionadas:
            if tipos.get(coluna) not in TIPOS_DATA:
                continue
            original = limpos[coluna].copy()
            texto = original.astype("string").str.strip()
            preenchidos = texto.notna() & texto.ne("")
            avisar("Conferindo as datas")
            # Duas planilhas podem adotar convenções opostas para o mesmo cabeçalho.
            if len(arquivos or []) > 1 and origens and len(texto):
                fontes = [origens.get(i, {}).get("arquivo", "") for i in texto.index]
                partes = [datas_da_fonte(grupo, tipos[coluna], coluna)
                          for _, grupo in texto.groupby(fontes, sort=False)]
                datas, ambiguas = (pd.concat(blocos).reindex(texto.index) for blocos in zip(*partes))
            else:
                datas, ambiguas = datas_da_fonte(texto, tipos[coluna], coluna)
            if usar_rh and "nascimento" in chave(coluna):
                suspeitas = datas.map(lambda v: False if pd.isna(v) else rh.nascimento_suspeito(v.date()))
                datas = datas.mask(suspeitas)
            resultado = texto.astype(object)
            validas = datas.notna()
            # Se o relatório usa o dia, conserve também o horário e o fuso da fonte.
            if (validas & texto.str.contains(r"[ T]\d{1,2}:\d{2}",na=False)).any():
                adicionar_status(f"{coluna}_com_hora", original)
            resultado.loc[validas] = datas.loc[validas].dt.strftime("%d/%m/%Y")
            limpos[coluna] = resultado
            status_data = pd.Series(pd.NA, index=limpos.index, dtype="object")
            status_data.loc[preenchidos] = validas.loc[preenchidos]
            adicionar_status(f"{coluna}_valida", status_data)
            invalidas = preenchidos & ~validas
            for indice in limpos.index[invalidas]:
                registrar(
                    indice, coluna, ("Data ambígua. Escolha Data BR, Data Europa, Data EUA ou informe o ano primeiro."
                                     if ambiguas.loc[indice] else "Data impossível ou não reconhecida"), original.loc[indice]
                )
            if usar_rh:
                limpos.loc[invalidas, coluna] = pd.NA
            datas_invalidas += int(invalidas.sum())

    valores_invalidos = 0
    if regras.get("converter_valores", False):
        for coluna in selecionadas:
            if tipos.get(coluna) not in {"Valor", "Número"}:
                continue
            original = limpos[coluna].copy()
            avisar("Verificando números e moedas")
            if tipos.get(coluna) == "Valor":
                declarada = next((limpos[c] for c in selecionadas if significado(c)=="moeda"), None)
                if declarada is None and coluna+"_moeda" in limpos:
                    declarada = limpos[coluna+"_moeda"]
                codigos, ativas = unidades(original, declarada, coluna, completar=len(arquivos or []) <= 1)
                if (ativas and len(arquivos or [])>1) or ativas - {"BRL"} or declarada is not None or moedas.cabecalho(coluna)[1]:
                    adicionar_status(f"{coluna}_moeda", codigos.mask(codigos.eq(""), "Indefinida"))
                if ativas or declarada is not None:
                    for i in original.index[~codigos.isin(moedas.ACEITAS) & ~original.map(valor_vazio).astype(bool)]:
                        registrar(i, coluna, "Moeda ausente ou conflitante. Confira a sigla e o símbolo.", original.at[i])
            para_converter = original
            salario = tipos.get(coluna)=="Valor" and rh.salarial(coluna)
            duvidas_salariais = set()
            if salario:
                if not ativas and declarada is None:
                    extras["Moeda de salários sem sigla"] = "R$ por padrão. Confirme a moeda antes de compartilhar."
                # Um salário com três a cinco dígitos depois de um único separador
                # pode indicar milhar ou erro de digitação. Use a moeda explícita.
                textos = original.astype("string").str.strip()
                possiveis = textos.str.contains(r"[.,]\d{3,}\D*$",na=False)
                if possiveis.any():
                    para_converter = original.astype(object).copy()
                    for i in original.index[possiveis]:
                        if not isinstance(original.at[i],str):
                            continue
                        _, sem_sigla = moedas.separar(textos.at[i])
                        m = re.fullmatch(r"([+-]?\d{1,3})([.,])(\d{3,})",sem_sigla)
                        if not m:
                            continue
                        sigla = codigos.at[i]
                        agrupado = ((m[2]=="." and sigla in {"BRL","EUR"}) or
                                    (m[2]=="," and sigla in {"USD","GBP","CAD","AUD","NZD","HKD","SGD","MXN","$"}))
                        if agrupado and len(m[3])==3:
                            para_converter.at[i] = m[1]+m[3]
                        else:
                            duvidas_salariais.add(i)
                            para_converter.at[i] = None
            if tipos.get(coluna) == "Valor" and not salario and (ativas or declarada is not None):
                # Em valores escritos como texto, a sigla esclarece o separador de milhares.
                # Números nativos já têm precisão definida pela origem.
                milhares = original.astype("string").str.strip().str.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+", na=False)
                usar = milhares & codigos.isin(moedas.ACEITAS)
                if usar.any():
                    para_converter = original.astype(object).copy()
                    para_converter.loc[usar] = codigos[usar]+" "+original[usar].astype(str)
            # Reutilize só textos idênticos desta coluna. Não retenha dados entre tarefas.
            converter_texto = lru_cache(maxsize=4096)(
                lambda texto: converter_valor(texto, coluna=coluna) if texto.strip() else None)
            try:
                convertidos = para_converter.map(
                    lambda v: converter_texto(v) if isinstance(v,str)
                    else None if valor_vazio(v) else converter_valor(v, coluna=coluna))
            finally:
                converter_texto.cache_clear()
            if usar_rh and salario:
                convertidos = pd.to_numeric(convertidos, errors="coerce").where(lambda s: s.gt(0))
            status_valor = pd.Series(pd.NA, index=limpos.index, dtype="object")
            # Uma coluna vazia pode continuar com o tipo texto após map().
            preenchidos = original.map(lambda valor: not valor_vazio(valor)).astype(bool)
            # O pandas pode converter None em NaN quando há números na coluna.
            status_valor.loc[preenchidos] = convertidos.loc[preenchidos].notna()
            limpos[coluna] = pd.to_numeric(convertidos, errors="coerce")
            if tipos.get(coluna) == "Valor":
                adicionar_status(f"{coluna}_valido", status_valor)
            invalidas = preenchidos & convertidos.isna()
            for indice in limpos.index[invalidas]:
                mensagem = ("Salário com separador ambíguo. Confirme o valor e a moeda. Para quatro mil reais, use R$ 4.000,00."
                            if indice in duvidas_salariais else "Salário inválido ou não positivo. Confira."
                            if usar_rh and salario else "Valor não reconhecido")
                registrar(indice, coluna, mensagem, original.loc[indice])
            valores_invalidos += int(invalidas.sum())

    if regras.get("revisar_campos"):
        avisar("Buscando possíveis divergências")
        revisar_campos(dados, limpos, tipos, selecionadas, registrar, motivos, origens,
                       marcadores_limpos=regras.get("limpar_marcadores",False))

    if regras.get("detectar_padroes") and not limpos.empty:
        avisar("Verificando formatos e valores atípicos em todas as linhas")
        def indicar(i,c,motivo):
            if (i,c) not in motivos:
                registrar(i,c,motivo,dados.at[i,c])
        aprendizado.verificar(dados, limpos, selecionadas, tipos, indicar, origens, memoria)
    resumo = {
        **extras,
        "linhas_vazias_removidas": linhas_vazias_removidas,
        "linhas_duplicadas_removidas": duplicadas_removidas,
        "cpfs_invalidos": invalidos_cpf,
        "cpfs_repetidos": repetidos_cpf,
        "datas_invalidas": datas_invalidas,
        "valores_invalidos": valores_invalidos,
        "problemas_registrados": len(problemas),
    }
    if recuperados_cpf:
        resumo["cpfs_zeros_restaurados"] = recuperados_cpf
    if cabecalhos:
        resumo["cabecalhos_removidos"] = cabecalhos
    if usar_rh:
        resumo["Revisão de RH"] = "Ativa. Confira os documentos, datas, salários e contatos na aba de problemas."
    return Resultado(limpos, resumo, problemas, motivos, excluidas)


def revisar_campos(origem, limpos, tipos, selecionadas, registrar, motivos, origens=None, *, marcadores_limpos=False):
    """São alertas. Devoluções, brindes e descontos podem ser legítimos."""
    campos = {significado(c): c for c in selecionadas}
    selecionados = set(selecionadas)
    def localizar(*nomes):
        return next((campos[n] for n in nomes if n in campos), None)
    quantidade = localizar("quantidade", "qtd", "qtde")
    preco = localizar("valor unitario", "preco unitario", "preco")
    total = localizar("total", "valor total", "total da venda")
    def alertar(i, c, motivo):
        if (i, c) not in motivos:
            registrar(i, c, motivo, origem.at[i, c])
    # Em arquivos desconhecidos, só sinalize padrões. Nunca adivinhe uma correção.
    tem_numeros = any(tipos.get(c) in {"Valor", "Número"} for c in selecionadas)
    for c in selecionadas:
        if tipos.get(c) == "CPF":
            # O validador de CPF já registra o único alerta aplicável.
            continue
        nome = significado(c)
        original = origem.loc[limpos.index,c]
        vazios = original.map(valor_vazio).astype(bool)
        if marcadores_limpos:
            from scripts.aprendizado import ERROS, reservado
            if not reservado(c):
                removidos = original.astype("string").str.strip().str.upper().isin(ERROS)
                vazios |= removidos
                original = original.mask(removidos,"")
        # Campos vazios ficam em branco. Nunca complete totais por estimativa.
        if c in (quantidade, preco, total) or tipos.get(c) in TIPOS_DATA or nome in {
                "id pedido", "id venda", "id cliente", "id", "categoria", "contact name"}:
            for i in original.index[vazios]:
                alertar(i, c, "Campo sem informação")
        texto = original.astype("string").str.strip()
        marcadores = texto.str.upper().isin(
            ["UNKNOWN", "ERROR", "#N/A", "#REF!", "#DIV/0!", "N/A", "NULL", "#VALOR!"])
        for i in original.index[marcadores]:
            alertar(i,c,"Marcador de erro ou ausência de informação")
        if tem_numeros and tipos.get(c) in {"Texto", "Produto", "Nome", "Vendedor", "Cidade"}:
            totais = texto.str.fullmatch(r"(?i)(?:sub\s*total|total geral|grand total|total)\s*:?", na=False)
            for i in original.index[totais]:
                alertar(i, c, "Possível subtotal junto com os lançamentos. Confira se deve entrar na soma.")
        if tipos.get(c) == "Texto" and len(original) >= 10:
            # Pelo menos 9 de cada 10 preenchimentos são números. Identificadores,
            # documentos e categorias podem misturar letras e algarismos de propósito.
            if not set(nome.split()) & {"id","cpf","cnpj","sku","cep","codigo","matricula","telefone",
                                        "numero","pedido","documento","categoria","conta","agencia","gtin","zip"}:
                preenchido = ~vazios & ~marcadores
                padrao = texto.str.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", na=False)
                total_campos = int(preenchido.sum())
                normais = int((preenchido & padrao).sum())
                if total_campos >= 10 and 9 * total_campos <= 10 * normais < 10 * total_campos:
                    for i in original.index[preenchido & ~padrao]:
                        alertar(i,c,"Formato diferente. Quase toda a coluna contém números. Confira o campo e seu tipo.")
        if c in (quantidade,preco,total) and tipos.get(c) in {"Número","Valor"}:
            nums = pd.to_numeric(limpos[c],errors="coerce")
            for i in nums.index[nums.le(0)]:
                alertar(i,c,"Zero ou negativo. Confira se é devolução, desconto ou cortesia.")
        if tipos.get(c) == "Valor" and pd.api.types.is_numeric_dtype(limpos[c]):
            # Uma mediana por moeda evita comparar reais com ienes. É só um aviso.
            valores = limpos[c].abs()
            positivos = valores[valores.gt(0)]
            if len(positivos):
                unidades = limpos.get(c+"_moeda", pd.Series("", index=limpos.index))
                # Cada série do Banco Central possui sua própria escala e unidade.
                chaves = [unidades, limpos[sgs.COLUNA]] if sgs.COLUNA in limpos else unidades
                grupos = positivos.groupby(chaves)
                altas = positivos.ge(1e12) | (positivos.ge(1000) & grupos.transform("size").ge(5)
                                             & positivos.ge(100 * grupos.transform("median")))
                for i in positivos.index[altas]:
                    motivo = ("Valor absoluto de pelo menos um trilhão." if valores[i] >= 1e12
                              else "Magnitude de pelo menos 100 vezes a mediana nesta moeda.")
                    alertar(i,c,"Valor fora do padrão. " + motivo + " Confira a unidade e o separador decimal.")
        if nome in {"id","id pedido","id venda","id da venda","id do pedido","pedido","numero do pedido","gtin"}:
            repetidos = texto.duplicated(keep=False) & ~vazios
            fontes = {}
            if origens and nome not in {"id", "gtin"}:
                for i in original.index[repetidos]:
                    fonte = origens.get(i, {}).get("arquivo")
                    if fonte:
                        fontes.setdefault(texto[i],set()).add(fonte)
            for i in original.index[repetidos]:
                if len(fontes.get(texto[i], ())) > 1:
                    alertar(i,c,"Mesmo pedido em arquivos diferentes. Confira se o valor entrou duas vezes.")
                else:
                    alertar(i,c,"Identificador repetido. Confira se são itens do mesmo pedido.")
        if nome=="gtin":
            for i,v in original.items():
                s=str(v).strip()
                if (len(s) not in (8,12,13,14) or not s.isascii() or not s.isdigit() or
                    sum(int(x)*(3 if j%2 else 1) for j,x in enumerate(reversed(s)))%10):
                    alertar(i,c,"Confira o código de barras e seu dígito verificador.")
    # Só avalie contratos que tenham todos os cabeçalhos necessários.
    from scripts import financeiro, cenarios
    def campo(opcoes):
        return localizar(*(chave(x) for x in opcoes))
    capital, taxa, prazo, regime = map(campo, (cenarios.CAPITAL, cenarios.TAXA, cenarios.PRAZO, cenarios.REGIME))
    if all((capital, taxa, prazo, regime)):
        for i, principal, t, n, reg in limpos[[capital, taxa, prazo, regime]].itertuples(index=True, name=None):
            if financeiro.prazos_incompativeis(taxa, prazo):
                alertar(i, taxa, "Taxa e prazo estão em unidades diferentes. Confira meses e anos.")
            elif financeiro.juros_do_periodo(principal, t, n, reg, taxa) is None:
                alertar(i, taxa, "Confira capital, taxa em % ou decimal, prazo inteiro e regime de juros.")
    if {quantidade,preco,total} <= selecionados:
        for i,q,p,t in limpos[[quantidade,preco,total]].itertuples(index=True,name=None):
            if any(isinstance(v,str) or pd.isna(v) for v in (q,p,t)):
                continue
            if preco+"_moeda" in limpos and total+"_moeda" in limpos:
                if limpos.at[i,preco+"_moeda"] != limpos.at[i,total+"_moeda"]:
                    continue
            if abs(Decimal(str(q))*Decimal(str(p))-Decimal(str(t))) >= Decimal("0.01"):
                alertar(i,total,"Quantidade × preço difere do total. Confira desconto, frete ou imposto.")


def aplicar_estilo_excel(caminho, tipos, arquivos) -> None:
    """Compatibilidade com os exemplos que já escrevem o arquivo via pandas."""
    from openpyxl import load_workbook
    livro = load_workbook(caminho)
    try:
        _formatar_livro(livro, tipos, arquivos)
        livro.save(caminho)
    finally:
        livro.close()


def _formatar_livro(livro, tipos, arquivos):
    """Aplica o estilo direto no livro em memória, antes de gravar o Excel."""
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    verde = "008F5A"
    verde_escuro = "006B45"
    verde_claro = "E8F5ED"
    verde_alternado = "F5FAF7"
    amarelo_claro = "FFF2CC"
    vermelho_claro = "FCE4D6"
    import sys
    acessivel = getattr(sys.modules.get("scripts.visual"), "TEMA", "").startswith("Daltonismo")
    if acessivel:
        verde, verde_escuro, verde_claro, verde_alternado = "145486", "102B50", "DEEDFF", "EFF5FC"
        amarelo_claro, vermelho_claro = "FFEDB2", "FFD383"
    fonte_cabecalho = Font(name="Aptos", size=11, bold=True, color="FFFFFF")
    preenchimento_verde = PatternFill("solid", fgColor=verde_claro)
    preenchimento_alternado = PatternFill("solid", fgColor=verde_alternado)
    preenchimento_ruim = PatternFill("solid", fgColor=vermelho_claro)
    preenchimento_atencao = PatternFill("solid", fgColor=amarelo_claro)

    def formatar_cabecalho(aba: object, linha: int) -> None:
        """Formata uma linha de títulos com o verde do modelo enviado."""
        aba.row_dimensions[linha].height = 28
        for celula in aba[linha]:
            celula.fill = PatternFill("solid", fgColor=verde)
            celula.font = fonte_cabecalho
            celula.alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True
            )
            celula.border = Border(bottom=Side(style="medium", color=verde_escuro))

    def formatar_linhas(aba: object, primeira: int, ultima: int) -> None:
        """Cria faixas alternadas por regra do Excel, sem percorrer cada célula."""
        if ultima < primeira or aba.max_column == 0:
            return
        fim_coluna = get_column_letter(aba.max_column)
        intervalo = f"A{primeira}:{fim_coluna}{ultima}"
        aba.conditional_formatting.add(
            intervalo,
            FormulaRule(
                formula=["MOD(ROW(),2)=0"],
                fill=preenchimento_alternado,
            ),
        )
        aba.sheet_format.defaultRowHeight = 22

    def ajustar_larguras(aba: object, linha_cabecalho: int = 1) -> None:
        """Ajusta cada coluna ao conteúdo sem deixar campos enormes."""
        limite_linhas = min(aba.max_row, linha_cabecalho + 100)
        for indice_coluna in range(1, aba.max_column + 1):
            letra = get_column_letter(indice_coluna)
            maior = len(str(aba.cell(linha_cabecalho, indice_coluna).value or ""))
            for numero_linha in range(linha_cabecalho + 1, limite_linhas + 1):
                valor = aba.cell(numero_linha, indice_coluna).value
                maior = max(maior, len(str(valor)) if valor is not None else 0)
            aba.column_dimensions[letra].width = min(max(maior + 3, 12), 42)

    dados = livro["Dados limpos"]
    dados.sheet_view.showGridLines = False
    dados.sheet_properties.tabColor = verde
    dados.freeze_panes = "A2"
    if dados.max_column > 0:
        formatar_cabecalho(dados, 1)
        dados.auto_filter.ref = dados.dimensions
        ajustar_larguras(dados)

        indices = {c.value:c.column for c in dados[1]}
        for indice_coluna in range(1, dados.max_column + 1):
            celula_titulo = dados.cell(1, indice_coluna)
            titulo = str(celula_titulo.value or "")
            letra = get_column_letter(indice_coluna)
            tipo = tipos.get(titulo, "")
            if tipo in TIPOS_DATA:
                # O Excel pode ordenar datas reais. Valores inválidos permanecem visíveis como texto.
                for linha in range(2, dados.max_row + 1):
                    celula = dados.cell(linha, indice_coluna)
                    status = indices.get(titulo+"_valida")
                    if status and dados.cell(linha,status).value is False:
                        continue
                    if isinstance(celula.value, str) and re.fullmatch(r"\d\d/\d\d/\d{4}", celula.value):
                        try:
                            dia = datetime.strptime(celula.value, "%d/%m/%Y")
                        except ValueError:
                            continue
                        if dia.year >= 1900:
                            celula.value = dia
                            celula.number_format = "dd/mm/yyyy"
            if tipo in {"Valor", "Número", "CPF"}:
                if tipo=="Valor":
                    campo_moeda = next((i for n,i in indices.items() if significado(n)=="moeda"),None)
                    unidade = indices.get(titulo+"_moeda") or campo_moeda
                    sigla_titulo = moedas.cabecalho(titulo)[1]
                    monetario_rh = significado(titulo) in rh.VALORES
                    dados.column_dimensions[letra].width = max(22,dados.column_dimensions[letra].width)
                for numero_linha in range(2, dados.max_row + 1):
                    celula = dados.cell(numero_linha, indice_coluna)
                    if tipo == "Valor" and isinstance(celula.value, (int, float)):
                        # Um indicador do SGS pode ser uma taxa, um índice ou uma quantidade.
                        sigla = moedas.codigo(dados.cell(numero_linha,unidade).value) if unidade else sigla_titulo
                        if not unidade and not sigla and sgs.COLUNA not in tipos:
                            if monetario_rh or significado(titulo)==chave(titulo):
                                sigla = "BRL"
                        prefixo = "R$" if sigla=="BRL" else sigla if sigla in moedas.ACEITAS else ""
                        # O Excel traduz os separadores conforme a região. O valor continua numérico.
                        mascara = ('"'+prefixo+'" ' if prefixo else '') + "#,##0.00"
                        if round(celula.value,2)!=celula.value:
                            mascara += "########"
                        celula.number_format = mascara+";[Red]-"+mascara
                        celula.alignment = Alignment(horizontal="right", vertical="center")
                    elif tipo == "Número" and isinstance(celula.value, (int, float)):
                        celula.number_format = "#,##0.##;[Red]-#,##0.##"
                        celula.alignment = Alignment(horizontal="right", vertical="center")
                    elif tipo == "CPF":
                        celula.number_format = "@"

            intervalo = f"{letra}2:{letra}{max(dados.max_row, 2)}"
            if titulo.endswith("_valido") or titulo.endswith("_valida"):
                dados.conditional_formatting.add(
                    intervalo,
                    FormulaRule(
                        formula=[f"{letra}2=TRUE"],
                        fill=PatternFill("solid", fgColor="DEEDFF" if acessivel else "D9EAD3"),
                        font=Font(color="0C3B70" if acessivel else "276221", bold=True),
                    ),
                )
                dados.conditional_formatting.add(
                    intervalo,
                    FormulaRule(
                        formula=[f"AND(ISLOGICAL({letra}2),{letra}2=FALSE)"],
                        fill=preenchimento_ruim,
                        font=Font(color="542D00" if acessivel else "9C0006", bold=True),
                    ),
                )

    formatar_linhas(dados, 2, dados.max_row)
    resumo = livro["Resumo"]
    resumo.sheet_view.showGridLines = False
    resumo.sheet_properties.tabColor = "E4B63C"
    resumo.merge_cells("A1:B1")
    titulo_resumo = resumo["A1"]
    titulo_resumo.value = "RESUMO DA LIMPEZA"
    titulo_resumo.fill = PatternFill("solid", fgColor=verde_escuro)
    titulo_resumo.font = Font(name="Aptos Display", size=17, bold=True, color="FFFFFF")
    titulo_resumo.alignment = Alignment(vertical="center", indent=1)
    resumo.row_dimensions[1].height = 38
    resumo.merge_cells("A2:B2")
    resumo["A2"] = "Arquivos de origem: " + ", ".join(arquivos)
    resumo["A2"].fill = preenchimento_verde
    resumo["A2"].font = Font(name="Aptos", size=10, color=verde_escuro, bold=True)
    resumo["A2"].alignment = Alignment(vertical="center", wrap_text=True, indent=1)
    resumo.row_dimensions[2].height = 32
    resumo.merge_cells("A3:B3")
    resumo["A3"] = "Confira os indicadores abaixo e investigue as ocorrências na aba seguinte."
    resumo["A3"].font = Font(name="Aptos", size=10, italic=True, color="52645A")
    resumo["A3"].alignment = Alignment(vertical="center", wrap_text=True, indent=1)
    resumo.row_dimensions[3].height = 26
    formatar_cabecalho(resumo, 4)
    if resumo.max_row > 4:
        formatar_linhas(resumo, 5, resumo.max_row)
        for linha in range(5, resumo.max_row + 1):
            celula = resumo.cell(linha, 2)
            if isinstance(celula.value, str) and len(celula.value) > 48:
                celula.alignment = Alignment(vertical="center", wrap_text=True)
                resumo.row_dimensions[linha].height = min(150, 18 * (1 + len(celula.value) // 46))
    resumo.column_dimensions["A"].width = 38
    resumo.column_dimensions["B"].width = 56
    resumo.freeze_panes = "A5"
    if resumo.max_row >= 4:
        resumo.auto_filter.ref = f"A4:B{resumo.max_row}"

    problemas = livro["Linhas com problema"]
    problemas.sheet_view.showGridLines = False
    problemas.sheet_properties.tabColor = "D9822B"
    problemas.freeze_panes = "A2"
    if problemas.max_column > 0:
        formatar_cabecalho(problemas, 1)
        if problemas.max_row > 1:
            formatar_linhas(problemas, 2, problemas.max_row)
        problemas.auto_filter.ref = problemas.dimensions
        ajustar_larguras(problemas)
        for indice_coluna in range(1, problemas.max_column + 1):
            nome = str(problemas.cell(1, indice_coluna).value or "")
            if nome == "valor_original":
                letra = get_column_letter(indice_coluna)
                problemas.column_dimensions[letra].width = 42
                for numero_linha in range(2, problemas.max_row + 1):
                    problemas.cell(numero_linha, indice_coluna).alignment = Alignment(
                        vertical="center", wrap_text=True
                    )
            if nome == "problema":
                for numero_linha in range(2, problemas.max_row + 1):
                    celula = problemas.cell(numero_linha, indice_coluna)
                    texto = str(celula.value or "").casefold()
                    if "inválid" in texto or "impossível" in texto:
                        celula.fill = preenchimento_ruim
                        celula.font = Font(name="Aptos", size=10, color="542D00" if acessivel else "9C0006", bold=True)
                    elif "repetido" in texto:
                        celula.fill = preenchimento_atencao
                        celula.font = Font(name="Aptos", size=10, color="7F6000", bold=True)

    livro.active = 0
    livro.properties.creator = "Task automation project"

    # Uma célula vinda do CSV pode começar com "=". O Excel deve mostrar o
    # texto original, sem interpretá-lo como fórmula. Inclui cabeçalhos e erros.
    for aba in livro.worksheets:
        for linha in aba.iter_rows():
            for celula in linha:
                # Uma quebra do Windows (CRLF) deve ocupar só uma linha no Excel.
                if isinstance(celula.value, str) and "\r" in celula.value:
                    celula.value = celula.value.replace("\r\n", "\n").replace("\r", "\n")
                if celula.data_type in {"f", "e"} and isinstance(celula.value, str):
                    celula.data_type = "s"


_NOMES_RESUMO = {
    "linhas_vazias_removidas": "Linhas vazias removidas",
    "linhas_duplicadas_removidas": "Linhas duplicadas removidas",
    "cpfs_invalidos": "CPFs inválidos",
    "cpfs_zeros_restaurados": "CPFs com zeros iniciais recuperados",
    "cpfs_repetidos": "CPFs repetidos",
    "datas_invalidas": "Datas impossíveis ou não reconhecidas",
    "valores_invalidos": "Valores não reconhecidos",
    "problemas_registrados": "Ocorrências registradas",
    "colunas_tratadas": "Colunas selecionadas para tratamento",
}


def salvar_excel(destino, dados, resumo, problemas, tipos, arquivos,
                 ordenacao="sem ordenação", filtro="sem filtro", substituir=False, *, etapa=None) -> None:
    """Só publica o novo Excel depois de concluir as três abas e a formatação."""
    avisar = etapa or (lambda texto: None)
    avisar("Preparando as abas do Excel")
    destino = Path(destino)
    if destino.suffix.casefold() != ".xlsx":
        raise ValueError("Salve a planilha com a extensão .xlsx.")
    if destino.is_symlink() or (destino.exists() and not substituir):
        raise FileExistsError("O destino já existe. Escolha outro nome para a cópia.")

    arquivos = [Path(nome).name for nome in arquivos]
    itens = [
        ("Arquivos de origem", ", ".join(arquivos)),
        ("Linhas exportadas", len(dados)),
        ("Colunas exportadas", len(dados.columns)),
        ("Ordenação aplicada", ordenacao),
        ("Filtro aplicado", filtro),
    ]
    itens.extend(
        (_NOMES_RESUMO.get(chave, chave.replace("_", " ").title()), valor)
        for chave, valor in resumo.items()
    )
    if problemas:
        itens.append(("Conferência antes dos filtros", "Veja arquivo, linha e campo na aba Linhas com problema."))
        itens.extend(qualidade.orientacoes_excel(problemas))
    quadro_resumo = pd.DataFrame(itens, columns=["Indicador", "Resultado"])
    quadro_problemas = pd.DataFrame(
        problemas, columns=["arquivo", "linha", "coluna", "problema", "valor_original"]
    )

    # O Excel limita o tamanho das células. Interrompa antes de truncar dados.
    for quadro in (dados, quadro_resumo, quadro_problemas):
        if len(quadro) >= 1048576 or len(quadro.columns) > 16384:
            raise ValueError("Esta tabela excede o limite de linhas ou colunas de uma aba do Excel.")
        if any(len(str(nome)) > 32767 for nome in quadro.columns) or any(
                isinstance(v, str) and len(v) > 32767 for linha in quadro.itertuples(index=False, name=None)
                for v in linha):
            raise ValueError("Uma célula ultrapassa 32.767 caracteres. Divida o texto antes de exportar.")

    # O temporário fica na mesma unidade, permitindo uma única operação ao final.
    # Caso haja uma falha, a versão salva anteriormente permanece intacta.
    with TemporaryDirectory(dir=destino.parent) as pasta:
        novo = Path(pasta) / "novo.xlsx"
        avisar("Gravando os dados e as orientações")
        with pd.ExcelWriter(novo, engine="openpyxl") as escritor:
            dados.to_excel(escritor, index=False, sheet_name="Dados limpos")
            quadro_resumo.to_excel(escritor, index=False, sheet_name="Resumo", startrow=3)
            quadro_problemas.to_excel(escritor, index=False, sheet_name="Linhas com problema")
            _formatar_livro(escritor.book, tipos, arquivos)

        # Só a cópia conferida pode sair da pasta temporária.
        avisar("Reabrindo o Excel para conferir os dados")
        verificar_excel(novo, dados, quadro_resumo, quadro_problemas, tipos)
        if substituir:
            # Só a exportação individual já confirmada pode substituir uma cópia.
            novo.replace(destino)
        elif os.name == "nt":
            # No Windows, rename falha se alguém criou o destino durante a escrita.
            novo.rename(destino)
        else:
            os.link(novo, destino)


def processar(dados_renomeados, perfil, caminho_origem: Path, destino_xlsx_novo: Path) -> dict:
    """Gera uma planilha de trabalho para um item confirmado na prévia do lote."""
    origem = Path(caminho_origem)
    if origem.resolve() == Path(destino_xlsx_novo).resolve():
        raise ValueError("Escolha um destino diferente do arquivo original.")
    arquivos = [origem.name]
    selecionadas = perfil["selecionadas"]
    tipos = {nome: perfil["tipos"][nome] for nome in selecionadas}
    from scripts.leitura import origem_registro, ESTRUTURADOS
    origens = None
    linhas = dados_renomeados.attrs.get("linhas_fisicas", ())
    if origem.suffix.lower() in ESTRUTURADOS or linhas:
        tabela = dados_renomeados.attrs.get("tabela", "")
        origens = {i: origem_registro(origem, tabela, i, linhas) for i in dados_renomeados.index}
    resultado = limpar(dados_renomeados, tipos, selecionadas, perfil["regras"], origens, arquivos)
    resumo = {**resultado.resumo, "colunas_tratadas": ", ".join(selecionadas)}
    salvar_excel(destino_xlsx_novo, resultado.dados, resumo, resultado.problemas, tipos, arquivos)
    return {"linhas": len(resultado.dados), "ocorrencias": len(resultado.problemas)}
