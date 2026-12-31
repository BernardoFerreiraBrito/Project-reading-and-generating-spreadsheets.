"""Teste a interface da Fase 2 com Play no VS Code. Usa apenas dados fictícios."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import traceback

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import app
from scripts import teclado
from scripts.gerar_dados_teste import criar_dados_pessoas
from scripts.gerar_exemplos_paineis import criar_lancamentos
from scripts.revisao import comparar


def conferir_indicadores(p):
    # Ao abrir e ao mudar um filtro, a aba Indicadores deve omitir o resumo.
    def textos(pai):
        for filho in pai.winfo_children():
            if isinstance(filho, app.tk.Label):
                yield str(filho.cget("text"))
            yield from textos(filho)
    assert not any("Limpeza completa" in texto for texto in textos(p.resultado))


def verificar():
    erros = []
    janela = app.AplicativoPlanilhas()
    janela.report_callback_exception = lambda *info: erros.append("".join(traceback.format_exception(*info)))
    janela.attributes("-alpha", 0.0)
    janela.update()
    try:
        with TemporaryDirectory() as pasta, patch("tkinter.messagebox.showinfo"), \
                patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("tkinter.messagebox.askyesno", return_value=True), \
                patch("tkinter.messagebox.askokcancel", return_value=True):
            janela.experimentar()
            for tipo, tema, tamanho, qtd in (
                ("Vendas", "Escuro", 100, 7), ("Pessoas", "Alto contraste", 130, 6),
                ("Genérico", "Claro", 115, 30),
            ):
                if tipo != "Vendas":
                    dados = criar_dados_pessoas() if tipo == "Pessoas" else criar_lancamentos()
                    arq = Path(pasta) / f"{tipo}.xlsx"
                    dados.to_excel(arq, index=False)
                    janela._receber_arquivos([str(arq)])
                assert janela.rotulo_tipo_relatorio.get() == tipo
                janela.aplicar_preferencias(tema, tamanho, False)
                janela.limpar_dados()
                assert janela.botao_relatorio.cget("state") == "normal"
                inicial = janela.dados.copy()
                p = janela.abrir_painel()
                p.janela.attributes("-alpha", 0.0)
                janela.update()
                assert not erros, erros
                assert p.painel["linhas"] == qtd
                assert p.janela.bind("<F2>") and p.janela.bind("<Tab>")
                assert "Indicadores" in [b.cget("text") for b in teclado._ordem(p.janela)
                                        if isinstance(b, app.ctk.CTkButton)]
                assert p.area.winfo_reqwidth() <= p.janela.winfo_width(), (
                    "Largura", p.area.winfo_reqwidth(), p.janela.winfo_width())
                conferir_indicadores(p)
                p.ler()
                if tipo == "Vendas":
                    assert ("Ticket médio", "R$ 865,51") in p.painel["cartoes"]
                    teclado._escolher(p.menus["periodo"], "Sem data")
                    assert ("Faturamento", "R$ 150,00") in p.painel["cartoes"]
                    p.atualizar()
                    assert any("impossível" in l[-1] for l in comparar(janela))
                    assert "314.159" not in str(list(comparar(janela)))
                teclado._escolher(p.menus["categoria"], p.painel["categorias"][0])
                assert 0 < p.painel["linhas"] < qtd
                p.graficos.set(False)
                p.desenhar()
                janela.update()
                destino = Path(pasta) / f"{tipo}.html"
                with patch("tkinter.filedialog.asksaveasfilename", return_value=str(destino)):
                    p.html.invoke()
                conferir_indicadores(p)
                html = destino.read_text(encoding="utf8")
                assert "<html" in html and "Resumo da limpeza" not in html
                assert "Linhas removidas" not in html and "Linhas selecionadas" in html
                p.atalhos["Cópia sem CPF"].invoke()
                janela.update()
                gravar = next(b for b in teclado._ordem(p.janela)
                              if isinstance(b, app.ctk.CTkButton) and b.cget("text") == "Revisar e salvar cópia")
                destino = Path(pasta) / f"copia_{tipo}.xlsx"
                with patch("tkinter.filedialog.asksaveasfilename", return_value=str(destino)):
                    gravar.invoke()
                copia = app.pd.read_excel(destino)
                assert len(copia) == qtd and not any("cpf" in c.lower() for c in copia.columns)
                p.atalhos["Antes e depois"].invoke()
                janela.update()
                if tipo == "Vendas":
                    p.regra.set(janela.rotulos_regras["remover_duplicadas"])
                    p.desfazer()
                    assert not janela.opcoes_limpeza["remover_duplicadas"].get() and len(janela.dados_limpos) == 8
                    janela.opcoes_limpeza["remover_duplicadas"].set(True)
                else:
                    if tipo == "Genérico":
                        p.mover(1)
                        janela.update()
                    p.janela.destroy()
                assert inicial.equals(janela.dados)
                assert not erros, erros
                print(f"{tipo} em {tema} a {tamanho}% passou nos testes da interface.")
            for nome in ("Compra a prazo", "Histórico de preços", "Juros"):
                janela.experimentar("Financeiro · " + nome)
                assert janela.rotulo_tipo_relatorio.get() == "Financeiro"
                janela.aplicar_preferencias("Escuro", 100, False)
                janela.limpar_dados()
                p = janela.abrir_painel()
                p.janela.attributes("-alpha", 0.0)
                janela.update()
                conferir_indicadores(p)
                assert p.painel["linhas"] in (4, 5, 9)
                assert p.painel["series"]
                if nome == "Compra a prazo":
                    assert p.painel["detalhe"]["linhas"][0][4] == "20%"
                if nome == "Histórico de preços":
                    teclado._escolher(p.menus["periodo"], "2025-01")
                    teclado._escolher(p.menus["ate"], "2025-02")
                    assert p.painel["cartoes"][-1][1] == "5%"
                if nome == "Juros":
                    assert p.painel["cartoes"][1][1] == "R$ 285,49"
                p.janela.destroy()
                assert not erros, erros
                print(f"Financeiro com {nome} passou nos testes da interface.")
    finally:
        janela.destroy()
        if janela.pasta_exemplo:
            janela.pasta_exemplo.cleanup()


if __name__ == "__main__":
    verificar()
