"""Escolhas de apresentação. Os filtros e os números continuam vindo do motor."""
from tkinter import BooleanVar, messagebox
from scripts import visual as ui, modelos


def aplicar(base, estilo):
    painel = dict(base)
    painel["paleta"] = estilo.get("paleta", "Original")
    painel["cartoes"] = [item for item in base["cartoes"] if item[0] not in estilo.get("ocultos", ())]
    painel["series"] = []
    painel["abreviar"] = estilo.get("abreviar", True)
    manual = estilo.get("graficos", "Manual" if estilo.get("formas") else "Automático") == "Manual"
    for serie in base["series"]:
        serie = dict(serie, abreviar=painel["abreviar"])
        forma = estilo.get("formas", {}).get(serie["titulo"], "Original") if manual else "Original"
        if forma == "Ocultar":
            continue
        if forma != "Original" and not base.get("sgs") and serie.get("grafico") != "pares":
            if forma == "Rosca" and (any(v < 0 for _, v in serie["itens"]) or not sum(v for _,v in serie["itens"])):
                forma = "Barras"
            if forma == "Linha" and not serie.get("temporal"):
                forma = "Barras"
            serie = dict(serie, grafico=forma.lower())
        painel["series"].append(serie)
    if base.get("detalhe") and not estilo.get("detalhes", True):
        painel.pop("detalhe")
    if not painel["series"] and not painel["cartoes"] and not painel.get("detalhe"):
        painel["avisos"] = [*base["avisos"], "Sem indicadores visíveis. Confira Personalizar ou mude os filtros."]
    return painel


def editar(p):
    from scripts.diario import janela, botao, linha, frase
    if not p.painel:
        return
    j, area = janela(p.app, "Personalizar painel",
        "Ajuste este relatório e suas cópias HTML e PDF. As escolhas ficam na sessão por modelo. "
        "A rosca usa barras quando existem valores negativos ou o total é zero.")
    j.transient(p.janela)
    j.bind("<Destroy>", lambda e: p.janela.grab_set() if e.widget == j and p.janela.winfo_exists() else None, add="+")
    estilo = p.estilo
    frase(area, "Paleta do relatório", ui.CIANO, True)
    paleta = ui.menu(area, values=["Original", *modelos.PALETAS])
    paleta.set(estilo["paleta"])
    paleta.pack(fill="x", padx=14, pady=5)
    abreviar = BooleanVar(j, estilo.get("abreviar", True))
    ui.caixa(area, text="Abreviar valores grandes em mil, mi, bi e tri", variable=abreviar).pack(
        anchor="w", padx=14, pady=(7, 4))
    frase(area, "Os cálculos e o Excel mantêm o valor completo. Pressione F2 no painel para ler os números completos.")
    frase(area, "Indicadores", ui.CIANO, True)
    marcados, formas = {}, {}
    for nome, _ in p.completo["cartoes"]:
        var = marcados[nome] = BooleanVar(j, nome not in estilo.get("ocultos", ()))
        ui.caixa(area, text=nome, variable=var).pack(anchor="w", padx=14, pady=5)
    frase(area, "Gráficos e respectivas tabelas", ui.CIANO, True)
    modo = ui.menu(area, values=["Automático", "Manual"])
    modo.nome_acessivel = "Escolha dos gráficos"
    modo.set(estilo.get("graficos", "Automático"))
    modo.pack(fill="x", padx=14, pady=5)
    frase(area, "Escolha o tipo de cada gráfico para ativar o modo manual. O modo automático recupera os gráficos sugeridos. "
          "Séries do Banco Central e pares de preços têm formatos próprios.")
    for s in p.completo["series"]:
        nome = s["titulo"]
        opcoes = ["Original", "Ocultar"]
        if not p.completo.get("sgs") and s.get("grafico") != "pares":
            opcoes[1:1] = ["Barras", "Colunas", "Linha"] if s.get("temporal") else ["Barras", "Colunas", "Rosca"]
        faixa = linha(area)
        m = formas[nome] = ui.menu(faixa, values=opcoes, width=180, command=lambda _: modo.set("Manual"))
        m.nome_acessivel = nome
        m.set(estilo.get("formas", {}).get(nome, "Original"))
        m.pack(side="right")
        ui.texto(faixa, nome, wraplength=ui.tamanho_px(470), justify="left").pack(side="left")
    detalhe = BooleanVar(j, estilo.get("detalhes", True))
    if p.completo.get("detalhe"):
        ui.caixa(area, text="Tabela de preços", variable=detalhe).pack(anchor="w", padx=14, pady=4)

    def salvar(reset=False):
        op = {"paleta": p.padrao}
        if not reset:
            atuais = {n: c.get() for n, c in formas.items()}
            op.update(paleta=paleta.get(), graficos=modo.get(), abreviar=abreviar.get(), ocultos=(set(estilo.get("ocultos", ())) - set(marcados)) |
                      {n for n, v in marcados.items() if not v.get()},
                      formas={**estilo.get("formas", {}), **atuais}, detalhes=detalhe.get())
            if not (any(v.get() for v in marcados.values()) or (modo.get()=="Automático" and atuais)
                    or any(v != "Ocultar" for v in atuais.values())
                    or p.completo.get("detalhe") and detalhe.get()):
                return messagebox.showinfo("Personalizar", "Escolha ao menos um indicador ou um gráfico.", parent=j)
        estilo.clear()
        estilo.update(op)
        p.painel = aplicar(p.completo, estilo)
        p.tema = modelos.pintar(modelos.tema(p.tipo, p.alto), estilo["paleta"])
        j.destroy()
        p.desenhar()
    rodape = linha(area)
    botao(rodape, "Aplicar ao painel", salvar, True)
    botao(rodape, "Restaurar padrão", lambda: salvar(True))
    return j
