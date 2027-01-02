"""Monta o ZIP de código por uma lista explícita. Não coleta pastas pessoais."""
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

RAIZ = Path(__file__).resolve().parents[1]
MODULOS = """
modelo_geral treinar_modelo avaliar_formatos verificar_treino verificar_hibrido aprendizado diagnostico verificar_aprendizado correcoes qualidade periodos moedas integracao consultas verificar_fase5 atualizar monitor personalizar relatorio_pdf inclusao diario preparar_entrega protecao janela_seguranca verificar_seguranca sql_local postgres_local assistente verificar_fase3 setores exemplos_setores banco_local trabalhos janela_historico verificar_historico area_excel blocos_excel verificar_blocos versao verificar_distribuicao acessibilidade delimitados verificar_delimitados verificar_conferencia conferencia cadastros_rh cenarios compartilhar compras desenhar_icones financeiro gerar_dados_teste
gerar_exemplos_paineis gerar_portatil grafico_sgs idioma_pt indicadores instalar_dependencias
leitura leitor_json leitor_sqlite gerar_exemplos_importacao lotes modelos motor painel_local perfis preparar_publicacao relatorio_html revisao rotinas
series_sgs soltar_arquivos teclado visual verificar_acessibilidade verificar_cenarios
verificar_dados_teste verificar_exportacao_formatada verificar_indicadores verificar_interface
verificar_json verificar_sqlite verificar_fidelidade verificar_importacao verificar_lotes verificar_painel_local verificar_perfis verificar_rotinas verificar_series
""".split()


def arquivos_publicos():
    itens = ["README.md", "app.py", "requirements.txt", "docs/EVOLUCAO.md", "docs/visao.svg", "LEIA_PRIMEIRO.txt"]
    itens += [f"scripts/{modulo}.py" for modulo in MODULOS]
    itens += [f"recursos/{icone}.png" for icone in "alertas arquivos colunas importar linhas marca".split()]
    itens += ["recursos/aplicativo.ico", "recursos/modelo-geral.json"]
    caminhos = [RAIZ / item for item in itens]
    if any(not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(RAIZ) for p in caminhos):
        raise ValueError("Confira a lista de arquivos e recursos do aplicativo.")
    return caminhos


def gerar():
    destino = RAIZ / "local" / f"Codigo_{datetime.now():%Y%m%d_%H%M%S_%f}.zip"
    destino.parent.mkdir(exist_ok=True)
    with ZipFile(destino, "x", compression=ZIP_DEFLATED) as arquivo:
        # O repositório tem uma capa curta e uma única pasta de aplicação.
        pasta = RAIZ if (RAIZ / "README_GITHUB.md").exists() else RAIZ.parent
        for nome in ["LICENSE", ".gitignore", "PUBLICACAO.md", "SECURITY.md", "CHANGELOG.md", "CONTRIBUTING.md", ".github/ISSUE_TEMPLATE/bug_report.yml",
                     ".github/PULL_REQUEST_TEMPLATE.md", "README.md"]:
            fonte = pasta / ("README_GITHUB.md" if nome == "README.md" and pasta == RAIZ else nome)
            if fonte.is_symlink() or not fonte.is_file() or not fonte.resolve().is_relative_to(pasta):
                raise ValueError(f"Confira o arquivo da publicação {nome}.")
            arquivo.write(fonte, nome)
        fluxo = pasta/".github/workflows/windows.yml"
        if fluxo.is_file() and not fluxo.is_symlink() and fluxo.resolve().is_relative_to(pasta):
            arquivo.write(fluxo, ".github/workflows/windows.yml")
        for caminho in arquivos_publicos():
            arquivo.write(caminho, "Aplicativo/" + caminho.relative_to(RAIZ).as_posix())
    return destino


if __name__ == "__main__":
    print(gerar())
