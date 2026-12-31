"""Teste da Fase 3. Trabalha apenas com pastas temporárias e planilhas fictícias."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import traceback
from unittest.mock import patch

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import app
from scripts import perfis


def verificar():
    erros = []
    raiz = app.AplicativoPlanilhas()
    raiz.attributes("-alpha", 0.0)
    raiz.report_callback_exception = lambda *exc: erros.append("".join(traceback.format_exception(*exc)))

    def esperar(r):
        limite = monotonic() + 90
        while r.ocupado and monotonic() < limite and not erros:
            raiz.update()
            sleep(.025)
        raiz.update()
        assert not erros and not r.ocupado, erros

    def falhar(titulo, mensagem, **kw):
        raise AssertionError((titulo, mensagem))

    try:
        with TemporaryDirectory() as temporaria, patch("tkinter.messagebox.showinfo"), \
                patch("tkinter.messagebox.showwarning", falhar), patch("tkinter.messagebox.showerror", falhar), \
                patch.object(perfis, "PASTA_PERFIS", Path(temporaria)/"perfis"):
            saida = Path(temporaria)/"resultados"
            saida.mkdir()
            raiz.update()
            assert raiz.bind("<F4>")
            r = raiz.abrir_rotinas()
            r.janela.attributes("-alpha", 0.0)
            r.demonstrar()
            esperar(r)
            assert len(r.grupos) == 2 and len(r.itens) == 3
            assert not any(i["confirmado"] for i in r.itens)
            assert r.menus["Total"].get() == "Total"
            r.confirmar.invoke()
            raiz.update()
            assert r.menus["Total"].get() == "Preço final"
            r.menus["Total"].set("Produto")
            r.atualizar_amostra()
            assert r.confirmar.cget("state") == "disabled"
            r.menus["Total"].set("Preço final")
            r.atualizar_amostra()
            r.confirmar.invoke()
            raiz.update()
            assert sum(x["confirmado"] for x in r.itens) == 2
            r.grade.selection_set("1")
            r.alternar()
            assert sum(x["confirmado"] for x in r.itens) == 1
            r.alternar()
            assert not list(saida.iterdir())
            with patch("tkinter.filedialog.askdirectory",return_value=str(saida)):
                r.iniciar.invoke()
                esperar(r)
            assert [x["estado"] for x in r.resultados] == ["Concluído", "Concluído", "Ignorado"]
            assert all(x["linhas"] == 7 for x in r.resultados[:2])
            for x in r.resultados[:2]:
                assert "Total" in pd.read_excel(x["saida"], sheet_name="Dados limpos")
                assert x["resumo"].is_file()
            r.fechar()
            print("Lote confirmado. Duas planilhas com sete linhas e um arquivo ignorado.")
            raiz.experimentar()
            raiz.opcoes_limpeza["padronizar_nomes"].set(False)
            raiz.colunas_escolhidas["Cidade"].set(False)
            r = raiz.abrir_rotinas()
            r.janela.attributes("-alpha", 0.0)
            r.nome.insert(0,"Loja de teste")
            r.salvar()
            assert len(perfis.listar_perfis())==1
            r.fechar()
            outro = Path(temporaria)/"outro.csv"
            raiz.dados.rename(columns={"Total":"Preço final"}).to_csv(outro,sep=";",index=False)
            antes = outro.read_bytes()
            raiz._receber_arquivos([str(outro)])
            raiz.opcoes_limpeza["padronizar_nomes"].set(True)
            raiz.aplicar_preferencias("Alto contraste",130,True)
            r = raiz.abrir_rotinas()
            r.janela.attributes("-alpha", 0.0)
            raiz.update()
            assert r.corpo.winfo_reqwidth() <= r.janela.winfo_width(), (r.corpo.winfo_reqwidth(),r.janela.winfo_width())
            r.individual()
            raiz.update()
            assert "Preço final" in raiz.dados and "Total" not in raiz.dados
            assert r.menus["Total"].get()=="Preço final"
            assert r.corpo.winfo_reqwidth() <= r.janela.winfo_width(), (r.corpo.winfo_reqwidth(),r.janela.winfo_width())
            r.confirmar.invoke()
            raiz.update()
            assert not erros,erros
            assert "Total" in raiz.dados and "Preço final" not in raiz.dados
            assert not raiz.opcoes_limpeza["padronizar_nomes"].get()
            assert not raiz.colunas_escolhidas["Cidade"].get()
            assert raiz.dados_limpos is None
            raiz.limpar_dados()
            assert len(raiz.dados_limpos)==7 and outro.read_bytes()==antes
            print("Perfil recuperado em outro arquivo, regras restauradas e nome confirmado antes da limpeza.")
    finally:
        raiz.destroy()
        if raiz.pasta_exemplo:
            raiz.pasta_exemplo.cleanup()


if __name__ == "__main__":
    verificar()
