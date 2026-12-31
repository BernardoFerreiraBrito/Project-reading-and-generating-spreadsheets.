"""Campos independentes informados pela própria pessoa. Nenhuma classificação automática."""
from scripts.motor import chave

MODELOS = ("Pessoas", "Recursos Humanos")
CAMPOS = {
    "Nome social": {"nome social", "nome de uso", "nome preferido"},
    "Pronomes": {"pronome", "pronomes", "pronomes de tratamento", "pronome de tratamento", "pronomes preferidos"},
    "Cor ou raça": {"cor ou raca", "raca", "cor raca", "raca cor", "etnia", "cor ou raca autodeclarada", "raca ou cor"},
}
CATEGORIAS = ("Branca", "Preta", "Amarela", "Parda", "Indígena")


def identificar(nome):
    return next((k for k, opcoes in CAMPOS.items() if chave(str(nome).replace("/", " ").replace("_", " ").replace("-", " ")) in opcoes), None)


def existentes(df):
    return [c for c in df.columns if identificar(c)]


def preparar(df, escolhas):
    """Só adiciona colunas vazias. Respeita os nomes e as declarações já existentes."""
    copia = df.copy(deep=True)
    mapa = {}
    for nome in escolhas:
        nomes = [c for c in df.columns if identificar(c) == nome]
        if len(nomes) > 1:
            raise ValueError(f"Há mais de uma coluna para {nome}. Confira os cabeçalhos antes de editar.")
        if nome not in CAMPOS:
            raise ValueError("Campo desconhecido.")
        if not nomes:
            copia[nome] = ""
        mapa[nome] = nomes[0] if nomes else nome
    return copia, mapa


def abrir(app):
    import tkinter as tk
    from tkinter import messagebox
    from scripts import diario as d, visual as ui
    if app.dados is None or app.rotulo_tipo_relatorio.get() not in MODELOS:
        return messagebox.showinfo("Inclusão", "Escolha Pessoas ou Recursos Humanos com uma base aberta.", parent=app)
    j, area = d.janela(app, "Dados autodeclarados",
        "Deseja incluir estes campos na cópia de RH? Escolha apenas os necessários. "
        "Use a resposta da própria pessoa, sem deduzir pelo nome ou pelo gênero. "
        "Mantenha em branco o que não foi informado. O histórico automático, se ativo, guarda a cópia após a limpeza.")
    d.frase(area, "Cor ou raça é um dado pessoal sensível. Confira a finalidade e quem pode acessar a planilha. "
            "Categorias do IBGE para referência  /  " + " · ".join(CATEGORIAS) +
            ". O texto informado é preservado, sem converter outras declarações.", ui.ALERTA)
    escolhas = {}
    for nome in CAMPOS:
        var = escolhas[nome] = tk.BooleanVar(j, False)
        existe = any(identificar(c) == nome for c in app.dados)
        ui.caixa(area, text=nome + ("   ·   usar coluna existente" if existe else "   ·   criar coluna vazia"),
                 variable=var).pack(anchor="w", padx=15, pady=5)

    def iniciar():
        ativos = [c for c, var in escolhas.items() if var.get()]
        if not ativos:
            return messagebox.showinfo("Escolha os campos", "Selecione ao menos um campo ou feche a janela.", parent=j)
        try:
            copia, mapa = preparar(app.dados, ativos)
        except ValueError as erro:
            return messagebox.showwarning("Confira a planilha", str(erro), parent=j)
        for filho in area.winfo_children():
            filho.destroy()
        d.frase(area, "Revise cada registro pela linha de origem. Avançar mantém a edição na memória. "
                "Concluir atualiza a cópia de trabalho e exige uma nova limpeza. Esc descarta esta edição.", ui.SUAVE)
        indices = list(copia.index)
        atual = [None]
        pos = d.frase(area, "", ui.CIANO, True)
        linha = d.linha(area)
        destino = ui.entrada(linha, width=95)
        destino.nome_acessivel = "Número do registro"
        destino.pack(side="left", padx=8)
        entradas = {}
        for nome, coluna in mapa.items():
            d.frase(area, coluna)
            entrada = entradas[coluna] = ui.entrada(area, placeholder_text="Sem declaração")
            entrada.nome_acessivel = nome
            entrada.pack(fill="x", padx=14, pady=(0, 5))
            copia[coluna] = copia[coluna].astype(object)

        def guardar():
            if not indices or atual[0] is None:
                return
            for coluna, entrada in entradas.items():
                i = indices[atual[0]]
                if entrada.get() != d.texto(copia.at[i, coluna]):
                    copia.at[i, coluna] = entrada.get()

        def navegar(n=None):
            if not indices:
                pos.configure(text="Tabela vazia. Você pode incluir apenas os cabeçalhos.")
                return
            if n is None:
                try:
                    n = int(destino.get()) - 1
                except ValueError:
                    n = -1
            if not 0 <= n < len(indices):
                return messagebox.showinfo("Registro", f"Digite um número entre 1 e {len(indices)}.", parent=j)
            guardar()
            atual[0] = n
            i = indices[n]
            origem = app.origens_linha.get(i, {})
            ids = [c for c in copia if chave(c) in ("matricula", "id", "codigo", "nome", "nome completo")]
            social = next((c for c in copia if identificar(c) == "Nome social" and d.texto(copia.at[i,c])), None)
            rotulo = social or (ids[0] if ids else None)
            pessoa = f"   /   {rotulo}   {d.texto(copia.at[i,rotulo])}" if rotulo else ""
            pos.configure(text=f"Registro {n+1} de {len(indices)}   /   {origem.get('arquivo', '')}   "
                               f"linha {origem.get('linha', n+2)}{pessoa}")
            destino.delete(0, "end")
            destino.insert(0, str(n+1))
            for c, entrada in entradas.items():
                entrada.delete(0, "end")
                entrada.insert(0, d.texto(copia.at[i, c]))

        def concluir():
            guardar()
            anteriores = {c: v.get() for c, v in app.colunas_escolhidas.items()}
            app._invalidar_limpeza()
            app.dados = copia
            app.tipos_colunas.update({c: "Texto" for c in mapa.values()})
            app._mostrar_selecao_de_colunas(list(copia.columns))
            for c, variavel in app.colunas_escolhidas.items():
                variavel.set(anteriores.get(c, True))
            app.conferir()
            app.mensagem.set("Campos de RH atualizados na cópia. Confira e clique em Limpar.")
            j.destroy()

        d.botao(linha, "Ir ao registro", navegar)
        d.botao(linha, "Anterior", lambda: navegar(atual[0]-1))
        d.botao(linha, "Próximo", lambda: navegar(atual[0]+1))
        d.botao(d.linha(area), "Concluir na cópia", concluir, True)
        navegar(0)
        if not indices:
            for controle in (destino, *entradas.values(), *linha.winfo_children()):
                controle.configure(state="disabled")
    rodape = d.linha(area)
    d.botao(rodape, "Revisar registros", iniciar, True)
    d.botao(rodape, "Agora não", j.destroy)
    return j
