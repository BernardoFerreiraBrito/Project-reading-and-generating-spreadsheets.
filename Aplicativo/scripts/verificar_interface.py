"""Testa a interface em memória, sem alterar as bases do usuário."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import app
from scripts import gerar_dados_teste
from scripts.gerar_exemplos_paineis import criar_lancamentos


def verificar():
    """Simula as respostas dos diálogos e usa apenas arquivos temporários."""
    janela = app.AplicativoPlanilhas()
    janela.withdraw()
    erros = []
    janela.report_callback_exception = lambda tipo, valor, tb: erros.append(str(valor))
    comandos = {}
    menus, campos = {}, {}
    criar_janela, criar_botao = app.ui.nova_janela, app.ui.botao
    criar_menu, criar_campo = app.ui.menu, app.ui.entrada

    def dialogo(*args, **kwargs):
        janela_auxiliar = criar_janela(*args, **kwargs)
        janela_auxiliar.withdraw()
        return janela_auxiliar

    def botao(pai, **kwargs):
        comandos[kwargs["text"]] = kwargs["command"]
        return criar_botao(pai, **kwargs)

    def menu(pai, **kwargs):
        componente = criar_menu(pai, **kwargs)
        menus[kwargs["values"][0]] = componente
        return componente

    def campo(pai, **kwargs):
        componente = criar_campo(pai, **kwargs)
        campos[kwargs.get("placeholder_text", "Entrada")] = componente
        return componente

    def sem_erro(titulo, mensagem, **kwargs):
        raise AssertionError(f"{titulo} — {mensagem}")

    try:
        with (
            TemporaryDirectory(dir=RAIZ) as pasta,
            patch.object(app.ui, "nova_janela", dialogo),
            patch.object(app.ui, "botao", botao),
            patch.object(app.ui, "menu", menu),
            patch.object(app.ui, "entrada", campo),
            patch.object(app.messagebox, "showinfo"),
            patch.object(app.messagebox, "showerror", sem_erro),
            patch.object(app.os, "startfile", create=True) as abrir,
            patch.object(app, "PASTA_SAIDA", Path(pasta) / "saida"),
        ):
            raiz = Path(pasta)
            assert janela.title() == "Task automation project"
            # O clique e a entrada por arrastar ficam bloqueados até a entrega do resultado.
            import threading
            observadas = []
            sinal = threading.Event()
            def conferir_espera():
                observadas.append(janela.ocupado and all(b.cget("state")=="disabled" for b in janela.passos))
                janela._receber_arquivos(["ignorado.csv"])
                janela.selecionar_arquivos()
                sinal.set()
            with patch.object(app.filedialog, "askopenfilenames") as seletor:
                janela.after(60, conferir_espera)
                assert app.ui.processar(janela,"Conferindo",lambda: sinal.wait(4))
                assert observadas==[True] and not seletor.called and not janela.arquivos
            try:
                app.ui.processar(janela,"Validando a recuperação",lambda: int("erro proposital"))
            except ValueError:
                pass
            else:
                raise AssertionError("A falha deveria ter sido comunicada.")
            assert not janela.ocupado and janela.botao_selecionar.cget("state")=="normal"
            assert janela.botao_exportar.cget("state")=="disabled"
            exemplos = [
                ("Vendas", gerar_dados_teste.criar_dados_vendas(), 7),
                ("Pessoas", gerar_dados_teste.criar_dados_pessoas(), 6),
                ("Financeiro", gerar_dados_teste.criar_propostas(), 5),
                ("Genérico", criar_lancamentos(), 30),
            ]
            for tipo, dados, esperado in exemplos:
                arquivo = raiz / f"{tipo}.xlsx"
                if tipo == "Genérico":
                    arquivo = arquivo.with_suffix(".csv")
                    dados.to_csv(arquivo, index=False, sep=";", encoding="latin-1")
                else:
                    dados.to_excel(arquivo, index=False, sheet_name=tipo)
                original = arquivo.read_bytes()
                with patch.object(app.filedialog, "askopenfilenames", return_value=[str(arquivo)]):
                    janela.selecionar_arquivos()
                assert janela.rotulo_tipo_relatorio.get() == tipo
                janela.conferir()
                assert len(janela.tabela.get_children()) == len(dados)
                janela.limpar_dados()
                assert len(janela.dados_limpos) == esperado
                assert janela.contadores[1].cget("text") == str(esperado)
                if tipo == "Vendas":
                    assert janela.resumo_limpeza["valores_invalidos"] == 1
                janela.abrir_organizacao_exportacao()
                destino = raiz / f"limpa {tipo}.xlsx"
                with patch.object(app.filedialog, "asksaveasfilename", return_value=str(destino)):
                    comandos["Salvar arquivo novo"]()
                assert janela.caminho_exportado == destino
                assert len(pd.read_excel(destino, sheet_name="Dados limpos")) == esperado
                painel = janela.abrir_painel()
                assert painel.painel["tipo"] == tipo and painel.painel["linhas"] == esperado
                painel.janela.destroy()
                assert arquivo.read_bytes() == original
                if tipo == "Genérico":
                    # Filtrar um único grupo deve atualizar a tabela e os cartões.
                    janela.abrir_organizacao_exportacao()
                    menus["(sem coluna)"].set("Categoria")
                    campos["Texto para procurar"].insert(0, "Cursos")
                    filtrado = raiz / "apenas cursos.xlsx"
                    with patch.object(app.filedialog, "asksaveasfilename", return_value=str(filtrado)):
                        comandos["Salvar arquivo novo"]()
                    assert len(janela.tabela.get_children()) == 6
                    assert janela.contadores[1].cget("text") == "6"
                    assert len(pd.read_excel(filtrado)) == 6
                janela._alterar_regras()
                assert janela.caminho_exportado is None
                assert janela.botao_relatorio.cget("state") == "disabled"
                assert not erros, erros
                print(f"{tipo} — {esperado} linhas, prévia, exportação e painel validados.")
            # Exercita a ação do botão de verdade, antes de solicitar qualquer prévia.
            tabela = pd.DataFrame({"ID venda":[str(i) for i in range(215)],
                                   "Total":["25, 00"]*212+["erro","erro","outro"]})
            janela._assumir_tabela(tabela,["teste.csv"],{},"Teste local")
            assert janela.limpar_dados(silencioso=True)
            central = app.diario.pendencias(janela)
            def localizar(widget, tipo, nome=None):
                for filho in widget.winfo_children():
                    if isinstance(filho,tipo) and (nome is None or filho.cget("text")==nome):
                        return filho
                    achado = localizar(filho,tipo,nome)
                    if achado is not None:
                        return achado
            abas = localizar(central,app.ctk.CTkSegmentedButton)
            abas.set("Corrigir em lote")
            abas.cget("command")("Corrigir em lote")
            aplicar = localizar(central,app.ctk.CTkButton,"Aplicar tudo")
            assert aplicar.cget("state")=="normal"
            with patch.object(app.messagebox,"askokcancel",return_value=False) as confirmar:
                aplicar.invoke()
                assert confirmar.called and janela.dados is tabela
                confirmar.return_value = True
                aplicar.invoke()
            assert len(janela.motivos)==3 and janela.dados_limpos["Total"].sum()==5300
            comandos["Desfazer"]()
            assert janela.dados is tabela and len(janela.motivos)==215
            central.destroy()
            assert not erros,erros
            print("Aplicar tudo sem prévia manual, cancelar, confirmar e desfazer passaram.")
            assert abrir.call_count == 0
    finally:
        janela.destroy()


if __name__ == "__main__":
    verificar()
