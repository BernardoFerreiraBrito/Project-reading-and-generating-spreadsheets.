"""Confere os exemplos e os três projetos em uma pasta temporária, sem abrir o Power BI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import sys
from unittest import TestCase
from unittest.mock import patch

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from app import AplicativoPlanilhas, BASES_RELATORIO, verificar_destino
from scripts import gerar_exemplos_paineis as exemplos
from scripts import montar_paineis as projetos


def verificar_relatorios_individuais(estudo: Path) -> None:
    """Simula o botão Relatório quando a exportação usa outra pasta e outro nome."""
    destino = estudo / "Minhas exportações"
    destino.mkdir()
    versoes = estudo / "local"
    for tipo, nome in (("Vendas", "Vendas"), ("Pessoas", "Pessoas"), ("Genérico", "Generico")):
        # O trecho #( precisa ser escrito de uma forma especial no Power Query.
        planilha = destino / f"{tipo} #(teste).xlsx"
        shutil.copyfile(estudo / "dados" / "saida" / BASES_RELATORIO[tipo], planilha)
        original = planilha.read_bytes()
        projeto = projetos.gerar_relatorio(tipo, planilha)
        versao = projeto.parent.parent
        assert versao.parent == versoes
        assert projeto == versao / nome.lower() / f"{nome}.pbip"
        assert list(versao.rglob("*.pbip")) == [projeto]
        definicao = projeto.parent / f"{nome}.SemanticModel" / "definition"
        consulta = (definicao / "expressions.tmdl").read_text(encoding="utf-8-sig")
        caminho = destino.resolve() / f"{tipo} #(#)(teste).xlsx"
        assert f'File.Contents("{caminho}")' in consulta and "__PLANILHA__" not in consulta

        if tipo == "Pessoas":
            tabela = definicao / "tables" / "Pessoas.tmdl"
            antes = tabela.read_bytes()
            assert b"OcultarCPF = false" in antes
            # A segunda opção deve ocultar também os dígitos centrais sem mudar a primeira.
            oculto = projetos.gerar_relatorio(tipo, planilha, ocultar_cpf=True)
            assert oculto.is_file() and oculto.parent.parent != versao
            outra_tabela = oculto.parent / tabela.relative_to(projeto.parent)
            assert b"OcultarCPF = true" in outra_tabela.read_bytes()
            assert tabela.read_bytes() == antes
            modelo = estudo / "modelos" / "pessoas" / tabela.relative_to(projeto.parent)
            assert b"OcultarCPF = false" in modelo.read_bytes()
        assert planilha.read_bytes() == original

    # Uma origem inválida precisa gerar um aviso antes de criar qualquer versão.
    anteriores = set(versoes.iterdir())
    (destino / "incompleto.xlsx").write_bytes(b"arquivo sem dados do Excel")
    pd.DataFrame({"Teste": [1]}).to_excel(destino / "outra_aba.xlsx", sheet_name="Resumo")
    for arquivo, mensagem in (
        ("ausente.xlsx", "não foi encontrada"),
        ("entrada.csv", "xlsx"),
        ("incompleto.xlsx", "Excel legível"),
        ("outra_aba.xlsx", "Dados limpos"),
    ):
        with TestCase().assertRaisesRegex(ValueError, mensagem):
            projetos.gerar_relatorio("Vendas", destino / arquivo)
        assert set(versoes.iterdir()) == anteriores


def verificar() -> None:
    """O teste cria bases descartáveis. As planilhas do usuário ficam intactas."""
    with TemporaryDirectory(dir=RAIZ) as pasta:
        estudo = Path(pasta)
        with patch.object(exemplos, "RAIZ", estudo):
            exemplos.main()
            arquivos = list((estudo / "dados").rglob("*.*"))
            originais = {p: p.read_bytes() for p in arquivos}
            exemplos.main()
            assert all(p.read_bytes() == dados for p, dados in originais.items())

        bases = {}
        for tipo, nome in BASES_RELATORIO.items():
            arquivo = estudo / "dados" / "saida" / nome
            tabela = pd.read_excel(arquivo, sheet_name="Dados limpos", dtype={"CPF": str})
            assert AplicativoPlanilhas._sugerir_tipo_relatorio(list(tabela.columns)) == tipo
            assert verificar_destino(arquivo, tipo, [str(arquivo)])
            bases[tipo] = tabela

        vendas = bases["Vendas"]
        assert len(vendas) == vendas["ID venda"].nunique() == 7
        assert round(vendas["Total"].sum(), 2) == 6058.60
        assert round(vendas["Total"].sum() / 7, 2) == 865.51

        pessoas = bases["Pessoas"]
        assert len(pessoas) == 6 and pessoas["CPF_valido"].sum() == 4
        assert pessoas["CPF_repetido"].sum() == 2
        assert pessoas.loc[pessoas["ID pessoa"] == "P-002", "Data de cadastro"].item() == "12/01/2025"
        assert pessoas[["Nome", "CPF", "Cidade", "Estado", "Email"]].isna().sum().sum() == 3

        dados = bases["Genérico"]
        datas = pd.to_datetime(dados["Data"], format="%d/%m/%Y", errors="coerce")
        completas = datas.notna() & dados["Categoria"].notna() & dados["Valor"].notna()
        assert len(dados) == 30 and completas.sum() == 25
        assert round(dados["Valor"].sum(), 2) == 15848.40
        assert round(dados.loc[datas.isna(), "Valor"].sum(), 2) == 600.10

        # O gerador usa uma pasta local nova em cada execução.
        with patch.object(projetos, "RAIZ", estudo):
            (estudo / "modelos").mkdir()
            # Usa exclusivamente os modelos sem dados distribuídos no repositório.
            for nome in projetos.PAINEIS:
                shutil.copytree(RAIZ / "modelos" / nome.lower(), estudo / "modelos" / nome.lower(),
                                ignore=shutil.ignore_patterns(".pbi", "*.abf"))
            primeira = projetos.montar()
            with patch.object(projetos, "OCULTAR_CPF", True):
                segunda = projetos.montar()
            assert primeira != segunda
            verificar_relatorios_individuais(estudo)

        for nome, base in projetos.PAINEIS.items():
            pasta = primeira / nome.lower()
            assert (pasta / f"{nome}.pbip").is_file()
            expressao = pasta / f"{nome}.SemanticModel/definition/expressions.tmdl"
            texto = expressao.read_text(encoding="utf-8-sig")
            assert "__PLANILHA__" not in texto and base in texto
            assert not list(pasta.rglob("*.abf"))
            assert len(list(pasta.rglob("page.json"))) == 2
            for arquivo in pasta.rglob("*.json"):
                json.loads(arquivo.read_text(encoding="utf-8-sig"))
            for arquivo in pasta.rglob("visual.json"):
                visual = json.loads(arquivo.read_text(encoding="utf-8-sig"))
                assert visual["name"] == arquivo.parent.name
        caminho = "pessoas/Pessoas.SemanticModel/definition/tables/Pessoas.tmdl"
        assert "OcultarCPF = false" in (primeira / caminho).read_text(encoding="utf-8-sig")
        assert "OcultarCPF = true" in (segunda / caminho).read_text(encoding="utf-8-sig")
        print("Conferência concluída. Exemplos, totais, modelos e geração individual validados.")
        print("A conferência visual e a atualização das consultas são feitas no Power BI Desktop.")


if __name__ == "__main__":
    verificar()
