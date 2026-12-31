"""Verifica a Fase 1 sem abrir programas externos ou usar dados particulares."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import app
from scripts import acessibilidade, teclado, visual as ui


def verificar():
    # Nunca leia nem modifique as configurações reais de quem executa os testes.
    with TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "configuracao" / "acessibilidade.json"
        with patch.object(acessibilidade, "AJUSTES", arquivo):
            assert acessibilidade.carregar_ajustes() is None and not arquivo.exists()
            acessibilidade.guardar_ajustes("Alto contraste", 130, False, True)
            assert acessibilidade.carregar_ajustes() == {
                "tema": "Alto contraste", "tamanho": 130, "iniciante": False}
            verificar_janela()
            acessibilidade.guardar_ajustes("Claro", 115, True, False)
            assert acessibilidade.carregar_ajustes() is None
            for conteudo in ("{", '{"tamanho": 115}', '{"tema": [], "tamanho": 130, "iniciante": true}',
                             '{"tema":"Claro","tamanho":115,"iniciante":true}' + " " * 1050):
                arquivo.write_text(conteudo, encoding="utf-8")
                assert acessibilidade.carregar_ajustes() is None
            print("Preferências opcionais testadas em pasta temporária.")


def verificar_janela():
    erros = []
    janela = app.AplicativoPlanilhas()
    janela.report_callback_exception = lambda t, valor, tb: erros.append(str(valor))
    janela.withdraw()
    try:
        janela.update_idletasks()
        if sys.platform == "win32":
            assert janela.aceita_arrastar, "Falha ao registrar a janela de destino."
        assert janela.lembrar_acesso and not janela.modo_iniciante
        assert (ui.TEMA, ui.TAMANHO) == ("Alto contraste", 130)
        for atalho in ("<Tab>", "<F1>", "<F2>", "<F3>", "<F6>", "<F7>", "<F10>", "<Control-Key-5>"):
            assert janela.bind(atalho), atalho
        janela.alterar_tamanho(-1)
        assert acessibilidade.carregar_ajustes()["tamanho"] == 115
        with patch("tkinter.messagebox.showinfo") as informar, patch("tkinter.messagebox.showerror") as aviso:
            janela.experimentar()
            assert janela.rotulo_tipo_relatorio.get() == "Vendas"
            base = janela.dados.copy()
            janela._receber_arquivos(["nao_existe.pdf"])
            assert aviso.call_count == 1 and base.equals(janela.dados)
            janela.opcoes_limpeza["padronizar_nomes"].set(False)
            janela.colunas_escolhidas["Cidade"].set(False)
            janela.conferir()
            janela.limpar_dados()
            assert len(janela.dados_limpos) == 7
            janela.tabela.focus(janela.tabela.get_children()[2])
            with patch.object(janela.tabela, "xview_scroll") as rolar:
                evento = SimpleNamespace(widget=janela.tabela, keysym="Right")
                assert teclado._seta(evento, 1) == "break"
                rolar.assert_called_once_with(8, "units")
            for tema, tamanho in (("Claro", 115), ("Alto contraste", 130), ("Escuro", 100)):
                janela.aplicar_preferencias(tema, tamanho, False)
                janela.update_idletasks()
                assert (ui.TEMA, ui.TAMANHO) == (tema, tamanho)
                assert janela.passo_atual == 4 and not janela.modo_iniciante
                assert not janela.colunas_escolhidas["Cidade"].get()
                assert not janela.opcoes_limpeza["padronizar_nomes"].get()
                assert "Cidade" not in janela.colunas_visiveis
                assert janela.dados.equals(base) and len(janela.tabela.get_children()) == 7
                assert janela.tabela.index(janela.tabela.focus()) == 2
                janela.ler_estado(janela)
                assert "Linhas na base atual 7" in informar.call_args.args[1]
                with patch("tkinter.messagebox.askokcancel", return_value=True) as paginas:
                    janela.ler_linha()
                textos = [c.args[1] for c in paginas.call_args_list] + [informar.call_args.args[1]]
                assert "CPF cliente" in " ".join(textos)
                assert "141.421" not in " ".join(textos)
                assert "Linha 3 de 7" in informar.call_args.args[0]
                assert not erros, erros
                print(f"{tema} a {tamanho}% — dados, escolhas e leitura preservados.")
            assert aviso.call_count == 1
        assert not erros, erros
    finally:
        janela.destroy()
        if janela.pasta_exemplo is not None:
            janela.pasta_exemplo.cleanup()
    print("Acessibilidade funcional verificada. Valide também com o leitor de tela de sua preferência.")


if __name__ == "__main__":
    verificar()
