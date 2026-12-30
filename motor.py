"""Mesma limpeza e mesmo Excel para a janela e para os perfis de pasta.

Este módulo não abre janelas. Recebe escolhas simples do usuário, em vez de
depender de botões, caixas de seleção ou arquivos específicos da interface.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from scripts import series_sgs as sgs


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
    nome = nome_coluna.casefold().replace("_", " ")
    if "cpf" in nome or "documento" in nome:
        return "CPF"
    if any(palavra in nome for palavra in ("data", "date", "nascimento")):
        return "Data"
    if any(palavra in nome for palavra in ("valor", "total", "preço", "preco", "faturamento", "receita")):
        return "Valor"
    if "produto" in nome or "item" in nome:
        return "Produto"
    if "vendedor" in nome or "seller" in nome:
        return "Vendedor"
    if "cidade" in nome or "município" in nome or "municipio" in nome:
        return "Cidade"
    if "estado" in nome or nome.strip() in {"uf", "sigla uf"}:
        return "Estado"
    if "nome" in nome or "name" in nome:
        return "Nome"
    if "quantidade" in nome or nome.strip() in {"qtd", "quant"}:
        return "Número"
    return "Texto"


def validar_cpf(valor: object) -> bool:
    """Confere os dígitos verificadores sem transformar CPF em número."""
    digitos = "".join(caractere for caractere in str(valor) if caractere.isdigit())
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
    digitos = "".join(caractere for caractere in str(valor) if caractere.isdigit())
    if len(digitos) == 11:
        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"
    return digitos


def converter_datas(coluna: pd.Series) -> pd.Series:
    """Lê datas brasileiras e datas ISO sem trocar o dia pelo mês."""
    texto = coluna.astype("string").str.strip()
    # Exemplo: em 2025-01-12 o mês é janeiro, mesmo no Windows em português.
    iso = texto.str.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", na=False)
    locais = pd.to_datetime(
        texto.mask(iso | texto.eq("")), errors="coerce", dayfirst=True, format="mixed"
    )
    if iso.any():
        locais.loc[iso] = pd.to_datetime(texto.loc[iso], errors="coerce", format="ISO8601")
    return locais


def converter_valor(valor: object) -> float | None:
    """Converte valores brasileiros como 'R$ 1.234,56' em número decimal."""
    texto = str(valor).strip().replace("R$", "").replace(" ", "")
    if not texto:
        return None
    negativo_parenteses = texto.startswith("(") and texto.endswith(")")
    texto = texto.strip("()")
    # Se houver vírgula, ela representa os centavos no formato brasileiro.
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        numero = float(texto)
    except ValueError:
        return None
    return -numero if negativo_parenteses else numero


def valor_vazio(valor: object) -> bool:
    """Considera em branco tanto célula vazia quanto texto só com espaços."""
    return pd.isna(valor) or not str(valor).strip()


def limpar(dados, tipos, selecionadas, regras, origens=None, arquivos=None) -> Resultado:
    """Modifica apenas a cópia. As linhas são comparadas com todas as colunas."""
    selecionadas = list(dict.fromkeys(selecionadas))
    if not selecionadas:
        raise ValueError("Marque pelo menos uma coluna antes de limpar.")
    if not dados.columns.is_unique:
        raise ValueError("Há colunas com nomes repetidos. Confira os cabeçalhos.")
    if any(nome not in dados.columns for nome in selecionadas):
        raise ValueError("Faltam colunas selecionadas. Confira a correspondência dos nomes.")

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

    linhas_vazias_removidas = 0
    duplicadas_removidas = 0

    if regras.get("tirar_espacos", False):
        for coluna in selecionadas:
            limpos[coluna] = limpos[coluna].map(
                lambda valor: valor.strip() if isinstance(valor, str) else valor
            )

    if regras.get("remover_vazias", False) and not limpos.empty:
        mascara_com_dados = limpos.apply(
            lambda linha: any(not valor_vazio(valor) for valor in linha), axis=1
        )
        linhas_vazias_removidas = int((~mascara_com_dados).sum())
        excluidas.update(dict.fromkeys(limpos.index[~mascara_com_dados], "Linha vazia"))
        limpos = limpos.loc[mascara_com_dados].copy()

    if regras.get("remover_duplicadas", False):
        total_antes = len(limpos)
        repetidas = limpos.duplicated()
        excluidas.update(dict.fromkeys(limpos.index[repetidas], "Linha duplicada"))
        limpos = limpos.loc[~repetidas].copy()
        duplicadas_removidas = total_antes - len(limpos)

    tipos_para_padronizar = {"Nome", "Produto", "Vendedor", "Cidade"}
    if regras.get("padronizar_nomes", False):
        for coluna in selecionadas:
            if tipos.get(coluna) in tipos_para_padronizar:
                limpos[coluna] = limpos[coluna].map(
                    lambda valor: valor.strip().title() if isinstance(valor, str) else valor
                )
            elif tipos.get(coluna) == "Estado":
                limpos[coluna] = limpos[coluna].map(
                    lambda valor: valor.strip().upper() if isinstance(valor, str) else valor
                )

    invalidos_cpf = 0
    repetidos_cpf = 0
    if regras.get("tratar_cpf", False):
        for coluna in selecionadas:
            if tipos.get(coluna) != "CPF":
                continue
            original = limpos[coluna].copy()
            digitos = original.map(
                lambda valor: ""
                if valor_vazio(valor)
                else "".join(caractere for caractere in str(valor) if caractere.isdigit())
            )
            preenchidos = digitos.ne("")
            validos = digitos.map(lambda cpf: validar_cpf(cpf) if cpf else pd.NA)
            contagens = digitos[preenchidos].value_counts()
            repetidos = digitos.map(
                lambda cpf: bool(contagens.get(cpf, 0) > 1) if cpf else pd.NA
            )
            limpos[coluna] = original.map(
                lambda valor: pd.NA if valor_vazio(valor) else formatar_cpf(valor)
            )
            adicionar_status(f"{coluna}_valido", validos)
            adicionar_status(f"{coluna}_repetido", repetidos)
            invalidos = validos.eq(False).fillna(False).astype(bool)
            duplicados = repetidos.eq(True).fillna(False).astype(bool)
            for indice in limpos.index[invalidos]:
                registrar(
                    indice, coluna, "CPF inválido", original.loc[indice]
                )
            for indice in limpos.index[duplicados]:
                registrar(
                    indice, coluna, "CPF repetido", original.loc[indice]
                )
            invalidos_cpf += int(invalidos.sum())
            repetidos_cpf += int(duplicados.sum())

    datas_invalidas = 0
    if regras.get("padronizar_datas", False):
        for coluna in selecionadas:
            if tipos.get(coluna) != "Data":
                continue
            original = limpos[coluna].copy()
            texto = original.astype("string").str.strip()
            preenchidos = texto.notna() & texto.ne("")
            datas = converter_datas(texto)
            resultado = texto.astype(object)
            validas = datas.notna()
            resultado.loc[validas] = datas.loc[validas].dt.strftime("%d/%m/%Y")
            limpos[coluna] = resultado
            status_data = pd.Series(pd.NA, index=limpos.index, dtype="object")
            status_data.loc[preenchidos] = validas.loc[preenchidos]
            adicionar_status(f"{coluna}_valida", status_data)
            invalidas = preenchidos & ~validas
            for indice in limpos.index[invalidas]:
                registrar(
                    indice, coluna, "Data impossível ou não reconhecida", original.loc[indice]
                )
            datas_invalidas += int(invalidas.sum())

    valores_invalidos = 0
    if regras.get("converter_valores", False):
        for coluna in selecionadas:
            if tipos.get(coluna) != "Valor":
                continue
            original = limpos[coluna].copy()
            convertidos = original.map(
                lambda valor: None if valor_vazio(valor) else converter_valor(valor)
            )
            status_valor = pd.Series(pd.NA, index=limpos.index, dtype="object")
            # Uma coluna vazia pode continuar com o tipo texto após map().
            preenchidos = original.map(lambda valor: not valor_vazio(valor)).astype(bool)
            # O pandas pode converter None em NaN quando há números na coluna.
            status_valor.loc[preenchidos] = convertidos.loc[preenchidos].notna()
            limpos[coluna] = pd.to_numeric(convertidos, errors="coerce")
            adicionar_status(f"{coluna}_valido", status_valor)
            invalidas = preenchidos & convertidos.isna()
            for indice in limpos.index[invalidas]:
                registrar(
                    indice, coluna, "Valor não reconhecido", original.loc[indice]
                )
            valores_invalidos += int(invalidas.sum())

    resumo = {
        "linhas_vazias_removidas": linhas_vazias_removidas,
        "linhas_duplicadas_removidas": duplicadas_removidas,
        "cpfs_invalidos": invalidos_cpf,
        "cpfs_repetidos": repetidos_cpf,
        "datas_invalidas": datas_invalidas,
        "valores_invalidos": valores_invalidos,
        "problemas_registrados": len(problemas),
    }
    return Resultado(limpos, resumo, problemas, motivos, excluidas)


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
        if dados.max_row > 1:
            formatar_linhas(dados, 2, dados.max_row)
        dados.auto_filter.ref = dados.dimensions
        ajustar_larguras(dados)

        for indice_coluna in range(1, dados.max_column + 1):
            celula_titulo = dados.cell(1, indice_coluna)
            titulo = str(celula_titulo.value or "")
            letra = get_column_letter(indice_coluna)
            tipo = tipos.get(titulo, "")
            if tipo in {"Valor", "Número", "CPF"}:
                for numero_linha in range(2, dados.max_row + 1):
                    celula = dados.cell(numero_linha, indice_coluna)
                    if tipo == "Valor" and isinstance(celula.value, (int, float)):
                        # Um indicador do SGS pode ser uma taxa, um índice ou uma quantidade.
                        if sgs.COLUNA in tipos:
                            celula.number_format = "#,##0.00########"
                        else:
                            celula.number_format = '"R$" #,##0.00;[Red]-"R$" #,##0.00'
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
                        fill=PatternFill("solid", fgColor="D9EAD3"),
                        font=Font(color="276221", bold=True),
                    ),
                )
                dados.conditional_formatting.add(
                    intervalo,
                    FormulaRule(
                        formula=[f"{letra}2=FALSE"],
                        fill=preenchimento_ruim,
                        font=Font(color="9C0006", bold=True),
                    ),
                )
            elif titulo.endswith("_repetido"):
                dados.conditional_formatting.add(
                    intervalo,
                    FormulaRule(
                        formula=[f"{letra}2=TRUE"],
                        fill=preenchimento_atencao,
                        font=Font(color="7F6000", bold=True),
                    ),
                )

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
                        celula.font = Font(name="Aptos", size=10, color="9C0006", bold=True)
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
                if celula.data_type in {"f", "e"} and isinstance(celula.value, str):
                    celula.data_type = "s"


_NOMES_RESUMO = {
    "linhas_vazias_removidas": "Linhas vazias removidas",
    "linhas_duplicadas_removidas": "Linhas duplicadas removidas",
    "cpfs_invalidos": "CPFs inválidos",
    "cpfs_repetidos": "CPFs repetidos",
    "datas_invalidas": "Datas impossíveis ou não reconhecidas",
    "valores_invalidos": "Valores não reconhecidos",
    "problemas_registrados": "Ocorrências registradas",
    "colunas_tratadas": "Colunas selecionadas para tratamento",
}


def salvar_excel(destino, dados, resumo, problemas, tipos, arquivos,
                 ordenacao="sem ordenação", filtro="sem filtro", substituir=False) -> None:
    """Só publica o novo Excel depois de concluir as três abas e a formatação."""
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
    quadro_resumo = pd.DataFrame(itens, columns=["Indicador", "Resultado"])
    quadro_problemas = pd.DataFrame(
        problemas, columns=["arquivo", "linha", "coluna", "problema", "valor_original"]
    )

    # O temporário fica na mesma unidade, permitindo uma única operação ao final.
    # Caso haja uma falha, a versão salva anteriormente permanece intacta.
    with TemporaryDirectory(dir=destino.parent) as pasta:
        novo = Path(pasta) / "novo.xlsx"
        with pd.ExcelWriter(novo, engine="openpyxl") as escritor:
            dados.to_excel(escritor, index=False, sheet_name="Dados limpos")
            quadro_resumo.to_excel(escritor, index=False, sheet_name="Resumo", startrow=3)
            quadro_problemas.to_excel(escritor, index=False, sheet_name="Linhas com problema")
            _formatar_livro(escritor.book, tipos, arquivos)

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
    resultado = limpar(dados_renomeados, tipos, selecionadas, perfil["regras"], arquivos=arquivos)
    resumo = {**resultado.resumo, "colunas_tratadas": ", ".join(selecionadas)}
    salvar_excel(destino_xlsx_novo, resultado.dados, resumo, resultado.problemas, tipos, arquivos)
    return {"linhas": len(resultado.dados), "ocorrencias": len(resultado.problemas)}
