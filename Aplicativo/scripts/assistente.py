"""Classificação local por vizinhos mais próximos e interpretação dos indicadores.

Não há rede ou treinamento com planilhas pessoais. O classificador usa exemplos
sintéticos e mede a semelhança do formato das células, sem guardar o conteúdo.
"""
from collections import Counter
from functools import lru_cache
from math import dist
import re
import pandas as pd

from scripts import motor, cenarios

# Amostras rotuladas de treinamento. Uma observação é uma coluna inteira.
TREINO = {
    "Data": (("25/03/2025", "15/03/2026"), ("2024-12-24", "2025-05-01"), ("03/02/24", "01-03-24", "inválida")),
    "Valor": (("R$ 2,75", "R$ 500,00"), ("R$ 8,50", "39,90", "22,00"), ("100", "R$ 14", "R$ 25")),
    "CPF": (("000.000.000-00", "111.111.111-11"), ("123.456.789-00", "000.000.001-00", "inválido"),
            ("000.000.000-00", "12345678901")),
    "Número": (("8,5", "2,4"), ("-5.2", "14", "8.6"), ("4,75", "12,60", "sem nota")),
    "Texto": (("Leste", "Norte"), ("P01", "P02"), ("sem dados", "pendente", "10"), ("2", "3", "5")),
}
REGRAS = {"Data": "padronizar_datas", "CPF": "tratar_cpf", "Valor": "converter_valores", "Número": "converter_valores"}


def _vetor(valores):
    """Proporção de células de cada formato em uma coluna."""
    expressoes = (r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-]\d{1,2}[./-]\d{1,2})(?:[ T].*)?",
                  r"R\$\s*[-+\d., ]+", r"\d{3}\.\d{3}\.\d{3}-\d{2}", r"\d{11}",
                  r"[+-]?\d+[.,]\d+", r"[+-]?\d+")
    return tuple(sum(bool(re.fullmatch(p, x)) for x in valores)/len(valores) for p in expressoes)


@lru_cache(maxsize=1)
def _treinar():
    return [(_vetor(dados), alvo) for alvo, colunas in TREINO.items() for dados in colunas]


def classificar(nome, valores):
    """Votação entre os três formatos vizinhos. Em caso de dúvida, preserve texto."""
    if len(valores) < 2 or re.search(r"\b(id|cod|codigo|sku|cep|fone|telefone|matricula|cnpj|conta|chave|documento)\b",
                                    cenarios.chave(nome)):
        return None
    vetor = _vetor(valores)
    vizinhos = sorted((dist(vetor, treino), alvo) for treino, alvo in _treinar())[:3]
    tipo, votos = Counter(t for _,t in vizinhos).most_common(1)[0]
    if votos < 2 or vizinhos[0][0] > .4 or tipo == "Texto":
        return None
    if tipo == "CPF" and vetor[2] < .5:
        return None
    if tipo == "Número" and (vetor[4] < .65 or any(re.match(r"^0\d", v) for v in valores)):
        return None
    if tipo == "Valor" and vetor[1] < .45:
        return None
    if tipo == "Data" and vetor[0] < .65:
        return None
    return tipo


def examinar(dados, tipos, regras):
    """Analise até 200 linhas distribuídas do início ao fim da seleção."""
    if len(dados) > 200:
        dados = dados.iloc[[i*(len(dados)-1)//199 for i in range(200)]]
    observacoes, sugestoes = [], {}
    def recomendar(chave, explicacao):
        if not regras.get(chave, False):
            sugestoes[("regra", chave)] = (explicacao, True)

    if not len(dados.columns):
        return ["Marque ao menos uma coluna para analisar."], sugestoes
    if dados.duplicated().any():
        observacoes.append("Há linhas iguais nas colunas selecionadas. A limpeza compara a linha inteira antes de excluir duplicatas.")
        recomendar("remover_duplicadas", "Remover apenas duplicatas completas")
    if dados.fillna("").astype(str).apply(lambda c: c.str.strip().eq("")).all(axis=1).any():
        recomendar("remover_vazias", "Remover linhas totalmente vazias")
    for nome in dados:
        serie = dados[nome].astype("string").fillna("")
        texto = serie.str.strip()
        if (texto.ne(serie) | texto.str.contains(r"\s{2,}", regex=True)).any():
            recomendar("tirar_espacos", "Remover espaços extras")
        faltam = int(texto.eq("").sum())
        if faltam:
            observacoes.append(f"{nome} tem {faltam} campo(s) em branco. Não serão preenchidos por estimativa.")
        valores = texto[texto.ne("")]
        if valores.empty:
            continue
        tipo = tipos.get(nome,"Texto")
        if tipo == "Texto":
            previsto = classificar(nome, valores.tolist())
            if previsto:
                tipo = previsto
                sugestoes[("tipo",nome)] = (f"{nome}  →  {tipo}  ·  formato parecido com os exemplos locais",tipo)
        if tipo in REGRAS:
            recomendar(REGRAS[tipo], {"Data":"Padronizar as datas", "CPF":"Validar e formatar CPF",
                "Valor":"Converter os valores numéricos", "Número":"Converter os valores numéricos"}[tipo])
        invalidos = 0
        if tipo == "Data":
            invalidos = int(motor.converter_datas(valores).isna().sum())
        elif tipo == "CPF":
            invalidos = int((~valores.map(motor.validar_cpf)).sum())
        elif tipo in ("Valor","Número"):
            nums = pd.to_numeric(valores.map(motor.converter_valor), errors="coerce")
            invalidos = int(nums.isna().sum())
            if nums.notna().sum() >= 8:
                q1, q3 = nums.quantile([.25,.75])
                margem = (q3-q1)*1.5
                qtd = int(((nums < q1-margem) | (nums > q3+margem)).sum())
                if margem and qtd:
                    observacoes.append(f"{nome} tem {qtd} valor(es) fora da faixa habitual da amostra. Podem ser legítimos. Confira a origem.")
        if invalidos:
            observacoes.append(f"{nome} tem {invalidos} ocorrência(s) incompatíveis com o tipo {tipo}. Confira em Antes e depois após limpar.")
    return observacoes, sugestoes


def interpretar(app):
    """Usa a base do relatório. Nenhum dado identificável de uma linha vai para o texto."""
    from scripts.indicadores import analisar
    from scripts.revisao import base_painel
    if app.dados_limpos is None:
        return "Limpe a tabela e abra o assistente novamente para ler os indicadores."
    p = analisar(base_painel(app), app.rotulo_tipo_relatorio.get(), tipos=app.tipos_colunas)
    indicadores = "   •   ".join(f"{rotulo}  {valor}" for rotulo,valor in p["cartoes"])
    explicacao = {
        "Estoque": "Confira os itens abaixo do mínimo para priorizar reposições.",
        "Recursos Humanos": "Ativos são vínculos com situação reconhecida. A média salarial abrange todos os vínculos da seleção.",
        "Comercial": "O valor em aberto depende das negociações. A conversão considera apenas as encerradas.",
        "Logística": "A pontualidade exclui entregas sem as duas datas válidas.",
        "Educação": "A nota média inclui notas válidas. A aprovação depende do resultado informado.",
        "Vendas": "O ticket divide o faturamento pela quantidade de vendas, inclusive as sem valor.",
        "Pessoas": "Documentos repetidos também podem ter dígitos verificadores válidos.",
    }.get(p["tipo"], p["avisos"][0] if p["avisos"] else "Abra o painel para comparar os grupos.")
    return f"{p['tipo']} · {p['linhas']} linhas antes dos filtros do painel\n{indicadores}\n{explicacao}"


def aplicar(app, mudancas):
    """Ajusta apenas as opções confirmadas. Limpar continua sendo uma ação separada."""
    selecao = {c:v.get() for c,v in app.colunas_escolhidas.items()}
    for (classe, campo), valor in mudancas.items():
        if classe == "tipo":
            app.tipos_colunas[campo] = valor
        else:
            app.opcoes_limpeza[campo].set(True)
    app._invalidar_limpeza()
    app._mostrar_selecao_de_colunas(list(app.dados))
    for c,v in selecao.items():
        app.colunas_escolhidas[c].set(v)
    app.conferir()
    app.mensagem.set("Ajustes aplicados à prévia. Confira e clique em Limpar para calcular novamente.")


def responder(dados, tipos, pergunta, modelo="Genérico"):
    """Interpreta perguntas limitadas em português e calcula sobre a seleção inteira."""
    from scripts.motor import chave, valor_vazio, converter_valor
    from scripts.inclusao import identificar
    from scripts.indicadores import analisar, formatar
    from decimal import Decimal
    import re
    dados = dados.loc[:, [c for c in dados if not identificar(c)]]
    if not len(dados.columns):
        return "Marque pelo menos uma coluna de análise."
    q = chave(pergunta[:300]).rstrip("?.! ")
    if not q:
        return "Digite uma pergunta."
    painel = analisar(dados, modelo, tipos=tipos)
    for nome, valor in painel["cartoes"]:
        if q in (chave(nome), "qual o " + chave(nome), "qual a " + chave(nome)):
            return f"{nome}   {valor}"
    if q in ("quantas linhas", "quantas linhas existem", "quantos registros", "total de linhas", "linhas"):
        return f"{len(dados)} linhas na seleção."
    if q in ("quantas vendas", "quantidade de vendas") and modelo == "Vendas":
        return "Vendas   " + str(dict(painel["cartoes"]).get("Vendas", "Indisponível"))
    if q in ("quantos vazios", "quantos campos vazios", "campos vazios"):
        n = sum(int(dados[c].map(valor_vazio).sum()) for c in dados)
        return (f"1 célula vazia nas {len(dados.columns)} colunas da seleção." if n == 1 else
                f"{n} células vazias nas {len(dados.columns)} colunas da seleção.")
    if q in ("quantas duplicadas", "linhas duplicadas", "quantas linhas duplicadas"):
        return f"{dados.duplicated().sum()} repetições além da primeira linha idêntica."
    operacao = re.fullmatch(r"(?:(?:qual|quanto) (?:e )?(?:a |o )?)?(soma|media|menor|maior|minimo|maximo|vazios|distintos|total) (?:de |da |do |em |na |no )?(.+)", q)
    if not operacao:
        return "Posso contar linhas, vazios e duplicadas, ler um indicador ou calcular soma, média, maior e menor de uma coluna."
    op, nome = operacao.groups()
    campos = [c for c in dados if chave(c) == nome]
    if len(campos) != 1:
        return "Indique o nome exato de uma única coluna marcada, por exemplo, soma de Total."
    c = campos[0]
    preenchidos = dados[c][~dados[c].map(valor_vazio).astype(bool)]
    if op == "vazios":
        n = len(dados)-len(preenchidos)
        return f"{c}   /   1 campo vazio." if n == 1 else f"{c}   /   {n} campos vazios."
    if op == "distintos":
        return f"{c}   /   {preenchidos.nunique()} valores diferentes, sem vazios."
    if tipos.get(c) not in {"Valor", "Número"} or set(chave(c).split()) & {"cpf","cnpj","matricula","id","telefone","cep"}:
        return "Para esse cálculo, selecione uma medida do tipo Valor ou Número."
    unidade = False
    if tipos.get(c) == "Valor":
        from scripts.motor import unidades, significado
        _, moedas = unidades(preenchidos)
        for nome in dados:
            if nome == c+"_moeda" or significado(nome)=="moeda":
                for item in dados[nome].dropna().unique():
                    t = str(item).strip().upper()
                    if t:
                        moedas.add({"R$":"BRL","£":"GBP","€":"EUR","US$":"USD"}.get(t,t))
        if len(moedas)>1 or moedas-{"GBP","BRL","USD","EUR","$","CAD","AUD","CHF","JPY","MXN"}:
            return "Separe as moedas desta coluna antes de calcular."
        unidade = next(iter(moedas), "u.m." if significado(c)!=chave(c) else True)
        if unidade=="BRL":
            unidade=True
    numeros = [Decimal(str(n)) for v in preenchidos if (n := converter_valor(v)) is not None]
    if not numeros:
        return "Não encontrei números válidos nesse campo."
    valor = (min(numeros) if op in ("minimo", "menor") else max(numeros) if op in ("maior", "maximo")
             else sum(numeros)/len(numeros) if op == "media" else sum(numeros))
    return f"{c}   /   {formatar(valor, unidade)}   /   {len(numeros)} números válidos de {len(dados)} linhas."


def abrir(app):
    import tkinter as tk
    from tkinter import messagebox
    import customtkinter as ctk
    from scripts import visual as ui

    selecionadas = [c for c,v in app.colunas_escolhidas.items() if v.get()]
    from scripts.inclusao import identificar
    selecionadas = [c for c in selecionadas if not identificar(c)]
    dados = app.dados.loc[:, selecionadas]
    obs, sugestoes = examinar(dados, app.tipos_colunas, {k:v.get() for k,v in app.opcoes_limpeza.items()})
    janela = ui.nova_janela(app, "IA local", 720, 630)
    ui.texto(janela,"Assistente local",21,ui.CIANO,True).pack(anchor="w",padx=22,pady=(16,5))
    ui.texto(janela, f"Formatos de {len(selecionadas)} colunas marcadas · amostra de {min(200,len(dados))} de {len(dados)} linhas originais",
             13,ui.SUAVE,wraplength=600).pack(anchor="w",padx=22)
    caixa = ctk.CTkScrollableFrame(janela,fg_color=ui.FUNDO,scrollbar_button_color=ui.BORDA)
    caixa.pack(fill="both",expand=True,padx=14,pady=7)
    def item(texto, titulo=False):
        ui.texto(caixa,texto,15 if titulo else 13,ui.CIANO if titulo else ui.TEXTO,titulo,
                 wraplength=ui.tamanho_px(590),justify="left",anchor="w").pack(fill="x",padx=8,pady=(9,4))
    from scripts.revisao import base_painel
    base = base_painel(app) if app.dados_limpos is not None else dados
    from scripts.consultas import Conversa
    from queue import SimpleQueue, Empty
    from threading import Thread
    conversa = Conversa(base, app.tipos_colunas, app.rotulo_tipo_relatorio.get())
    item("Converse com a planilha", True)
    origem = "exportadas" if app.dados_exportar is not None else "limpas" if app.dados_limpos is not None else "antes da limpeza"
    item(f"{len(base)} linhas {origem}. Sem filtros temporários do painel. A conversa fica somente nesta janela. "
         "Depois de uma pergunta, tente “E por mês?” ou “Como calculou?”.")
    pergunta = ui.entrada(caixa, placeholder_text="Pergunte sobre um indicador ou digite Ajuda")
    pergunta.nome_acessivel = "Pergunta sobre a planilha"
    pergunta.pack(fill="x", padx=8, pady=6)
    resposta = ui.texto(caixa, "", 14, ui.CIANO, True, anchor="w", justify="left", wraplength=ui.tamanho_px(570))
    contexto = ui.texto(caixa, "", 12, ui.SUAVE, anchor="w", justify="left", wraplength=ui.tamanho_px(565))
    botoes = ctk.CTkFrame(caixa,fg_color="transparent")
    botoes.pack(fill="x", padx=8, pady=4)
    historico = []
    consultas = []
    ocupado = False

    def responder_agora(*_, frase=None):
        nonlocal ocupado
        if ocupado:
            return
        q = frase or pergunta.get().strip()
        if not q:
            resposta.configure(text="Digite uma pergunta ou escolha uma sugestão.")
            return
        ocupado=True
        for btn in consultas:
            btn.configure(state="disabled")
        pergunta.delete(0, "end")
        fila = SimpleQueue()
        resposta.configure(text="Conferindo os dados da seleção…")

        def calcular():
            try:
                fila.put(conversa.responder(q))
            except Exception:
                fila.put("Não consegui calcular. Confira os tipos marcados e o modelo do painel.")

        def exibir():
            nonlocal ocupado
            try:
                texto = fila.get_nowait()
            except Empty:
                janela.after(90, exibir)
                return
            historico.insert(0, q[:300]+"\n"+texto)
            del historico[4:]
            resposta.configure(text=historico[0])
            contexto.configure(text="\n\n".join(historico[1:]))
            ocupado=False
            for btn in consultas:
                btn.configure(state="normal")
        Thread(target=calcular, daemon=True).start()
        janela.after(90, exibir)

    def apagar():
        historico.clear()
        conversa.limpar()
        resposta.configure(text="")
        contexto.configure(text="")
        pergunta.delete(0,"end")

    for titulo,comando in (("Perguntar",responder_agora),("Limpar conversa",apagar)):
        botao = ui.botao(botoes,text=titulo,command=comando,principal=not consultas)
        botao.pack(side="left",padx=(0,8))
        consultas.append(botao)
    pergunta.bind("<Return>", responder_agora)
    resposta.pack(fill="x", padx=8, pady=6)
    sugestao = ctk.CTkFrame(caixa, fg_color="transparent")
    sugestao.pack(fill="x", padx=5)
    for i, exemplo in enumerate(conversa.sugestoes()):
        sugestao.grid_columnconfigure(i%2,weight=1,uniform="sugestoes")
        botao = ui.botao(sugestao, text=exemplo, command=lambda f=exemplo: responder_agora(frase=f),
                         width=60, height=ui.tamanho_px(34))
        botao.grid(row=i//2,column=i%2,padx=4,pady=3,sticky="ew")
        consultas.append(botao)
    contexto.pack(fill="x", padx=8, pady=(5,0))
    item("Leitura dos indicadores", True)
    item(interpretar(app))
    item("Sugestões para revisar",True)
    item("Um classificador compara os formatos com exemplos fictícios. Pode errar. Marque só os ajustes que deseja usar.")
    escolhas = {}
    for chave, (descricao, _) in sugestoes.items():
        opcao = tk.BooleanVar(janela,False)
        escolhas[chave] = opcao
        ui.caixa(caixa, text=descricao, variable=opcao).pack(anchor="w",padx=9,pady=6)
    if not escolhas:
        item("Nenhuma mudança sugerida para as opções atuais.")
    item("Pontos de atenção",True)
    for linha in obs or ["A amostra não apontou outras pendências. Confira também o restante da tabela."]:
        item(linha)
    def confirmar():
        marcadas = [k for k,v in escolhas.items() if v.get()]
        if not marcadas:
            messagebox.showinfo("IA local", "Marque uma sugestão ou feche a janela.",parent=janela)
            return
        if app.dados_limpos is not None and not messagebox.askyesno("Revisar opções?",
                "A prévia voltará aos dados originais. Será preciso limpar novamente. Continuar?",
                parent=janela,default="no"):
            return
        mudancas = {k: sugestoes[k][1] for k in marcadas}
        aplicar(app, mudancas)
        janela.destroy()
    barra=ctk.CTkFrame(janela,fg_color="transparent")
    barra.pack(fill="x",padx=20,pady=(4,14))
    ui.botao(barra,text="Fechar",command=janela.destroy).pack(side="right")
    ui.botao(barra,text="Aplicar opções marcadas",principal=True,command=confirmar,
             state="normal" if escolhas else "disabled").pack(side="left")
    return janela
