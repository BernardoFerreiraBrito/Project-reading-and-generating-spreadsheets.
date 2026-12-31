"""Importação em modo de leitura. A pessoa escolhe tabela e filtro, sem digitar SQL."""
from contextlib import closing
from pathlib import Path

import pandas as pd
from scripts import leitor_sqlite as sqlite, leitura
from scripts.postgres_local import Postgres


class Fonte:
    def __init__(self, arquivo=None):
        self.arquivo = Path(arquivo) if arquivo else None
        self._config = None

    @classmethod
    def postgres(cls, banco, usuario, senha, porta):
        fonte = cls()
        fonte._config = (banco, usuario, senha, porta)
        return fonte

    def tabelas(self):
        if self.arquivo:
            return sqlite.listar_tabelas(self.arquivo)
        with closing(Postgres(*self._config)) as pg:
            return pg.tabelas()

    def ler(self, tabela, coluna="", valor="", limite=None):
        """Prévia e importação usam exatamente o mesmo filtro. A importação não tem LIMIT."""
        if limite is not None and (type(limite) is not int or limite < 0):
            raise ValueError("Limite de linhas inválido.")
        if self.arquivo:
            dados = self._sqlite(tabela, coluna, valor, limite)
        else:
            with closing(Postgres(*self._config)) as pg:
                dados = pg.ler(tabela, coluna, valor, limite)
        leitura._conferir_colunas(dados.columns)
        dados.attrs["tabela"] = titulo(tabela)
        return dados

    def _sqlite(self, tabela, coluna, valor, limite):
        if not coluna:
            return sqlite.ler(self.arquivo, tabela, limite)
        with sqlite._abrir(self.arquivo) as con:
            if tabela not in sqlite._tabelas(con):
                raise ValueError("A tabela não existe. Atualize a lista.")
            def ident(nome):
                return '"' + nome.replace('"', '""') + '"'
            sql = f"SELECT * FROM main.{ident(tabela)}"
            nomes = [c[0] for c in con.execute(sql + " LIMIT 0").description]
            if coluna not in nomes:
                raise ValueError("Confira a coluna do filtro.")
            sql += f" WHERE CAST({ident(coluna)} AS TEXT) = ? LIMIT ?"
            cursor = con.execute(sql, (valor, -1 if limite is None else limite))
            return pd.DataFrame(([sqlite._texto(v) for v in linha] for linha in cursor), columns=nomes, dtype=str)


def titulo(tabela):
    return ".".join(tabela) if isinstance(tabela, tuple) else tabela


def carregar(app, dados, origem):
    """Passa a seleção ao fluxo normal sem criar Excel ou CSV intermediário."""
    if dados.empty:
        raise ValueError("Nenhuma linha encontrada. Confira o filtro antes de importar.")
    app._invalidar_limpeza()
    app.arquivos = []
    app.arquivos_ativos = [origem]
    app.intervalos.clear()
    app.separadores.clear()
    app.tabelas_escolhidas.clear()
    app.escolhendo_separador = False
    app._mostrar_intervalo()
    app.botao_juntar.grid_remove()
    app.menu_arquivos.configure(values=[origem], state="disabled")
    app.rotulo_arquivo.set(origem)
    app.legenda_abas.configure(text="Tabela SQL")
    app.menu_abas.configure(values=[dados.attrs["tabela"]], state="disabled")
    app.rotulo_aba.set(dados.attrs["tabela"])
    origens = {i: dict(arquivo=origem, linha=i+1) for i in dados.index}
    app._assumir_tabela(dados, [origem], origens, f"{origem} · {len(dados)} linhas importadas")


def abrir(app):
    from tkinter import messagebox, filedialog
    import customtkinter as ctk
    from scripts import visual as ui
    from scripts.painel_local import tabela as grade

    janela = ui.nova_janela(app, "Importar SQL", 750, 675)
    corpo = ctk.CTkScrollableFrame(janela, fg_color="transparent")
    corpo.pack(fill="both", expand=True, padx=15, pady=10)
    ui.texto(corpo, "Banco de dados local", 20, ui.TEXTO, True).pack(anchor="w", padx=9)
    ui.texto(corpo, "Somente leitura. O PostgreSQL usa este computador (127.0.0.1). A senha não é salva.",
             13, ui.SUAVE, wraplength=620, justify="left").pack(anchor="w", padx=9, pady=5)
    tipo = ui.menu(corpo, values=["SQLite", "PostgreSQL"], command=lambda _: trocar())
    tipo.nome_acessivel = "Banco de dados"
    tipo.pack(fill="x", padx=9, pady=4)
    acesso = ui.painel(corpo)
    acesso.pack(fill="x", padx=9, pady=4)
    campos, opcoes, filtros = {}, {}, {}
    sem = "Todas as linhas"
    arquivo = None
    def entrada(nome, linha, col, valor="", segredo=False):
        ui.texto(acesso, nome, 12, ui.SUAVE).grid(row=linha, column=col, sticky="w", padx=10)
        item = ui.entrada(acesso, show="*" if segredo else "")
        item.nome_acessivel = nome
        item.insert(0, valor)
        item.grid(row=linha+1, column=col, sticky="ew", padx=10, pady=(3,7))
        campos[nome] = item
        item.bind("<KeyRelease>", lambda _: limpar(), add="+")

    def fonte():
        if tipo.get() == "PostgreSQL":
            return Fonte.postgres(*(campos[k].get() for k in ("Banco", "Usuário", "Senha", "Porta")))
        if not arquivo:
            raise ValueError("Escolha um arquivo SQLite.")
        return Fonte(arquivo)

    def zerar():
        for filho in amostra.winfo_children():
            filho.destroy()
        importar.configure(state="disabled")

    def limpar():
        zerar()
        opcoes.clear()
        tabelas.configure(values=["Atualize as tabelas"], state="disabled")
        tabelas.set("Atualize as tabelas")
        filtro.configure(values=[sem], state="disabled")
        filtro.set(sem)
        termo.delete(0, "end")
        termo.configure(state="disabled")
        previa.configure(state="disabled")

    def trocar():
        nonlocal arquivo
        limpar()
        arquivo = None
        for item in acesso.winfo_children():
            item.destroy()
        campos.clear()
        if tipo.get() == "SQLite":
            ui.botao(acesso, text="Escolher arquivo SQLite", command=escolher).pack(padx=10, pady=9)
            atualizar.configure(state="disabled")
        else:
            acesso.grid_columnconfigure((0,1), weight=1)
            entrada("Banco", 0, 0)
            entrada("Porta", 0, 1, "5432")
            entrada("Usuário", 2, 0)
            entrada("Senha", 2, 1, segredo=True)
            atualizar.configure(state="normal")

    def escolher():
        nonlocal arquivo
        nome = filedialog.askopenfilename(parent=janela, title="Escolha o SQLite",
                                           filetypes=[("SQLite", "*.db *.sqlite *.sqlite3")])
        if nome:
            if Path(nome).resolve() == app.historico.banco.caminho.resolve():
                messagebox.showinfo("Histórico", "Use F8 para consultar o histórico do aplicativo.", parent=janela)
                return
            arquivo = Path(nome)
            atualizar.configure(state="normal")
            listar()

    def tentar(acao):
        try:
            acao()
        except (ValueError, OSError, KeyError, OverflowError) as erro:
            zerar()
            texto = str(erro) if isinstance(erro, ValueError) and not isinstance(erro, UnicodeError) else "Confira a tabela e atualize a lista."
            messagebox.showerror("Confira a importação SQL", texto, parent=janela)

    def listar():
        limpar()
        def obter():
            nomes = fonte().tabelas()
            if not nomes:
                raise ValueError("Nenhuma tabela disponível para leitura.")
            for i,n in enumerate(nomes, 1):
                opcoes[f"{i}. {titulo(n)}"] = n
            tabelas.configure(values=list(opcoes), state="normal")
            tabelas.set(next(iter(opcoes)))
            colunas()
        tentar(obter)

    def colunas(*_):
        zerar()
        previa.configure(state="disabled")
        def obter():
            nomes = fonte().ler(opcoes[tabelas.get()], limite=0).columns
            filtros.clear()
            filtros.update({f"{i}. {c}":c for i,c in enumerate(nomes, 1)})
            filtro.configure(values=[sem, *filtros], state="normal")
            filtro.set(sem)
            mudar_filtro()
            previa.configure(state="normal")
        tentar(obter)

    def mudar_filtro(*_):
        zerar()
        termo.configure(state="normal")
        termo.delete(0, "end")
        if filtro.get() == sem:
            termo.configure(state="disabled")

    def consultar(tudo):
        def obter():
            zerar()
            nome = opcoes[tabelas.get()]
            dados = fonte().ler(nome, filtros.get(filtro.get(), ""), termo.get(), None if tudo else 20)
            if dados.empty:
                raise ValueError("A seleção não retornou registros. Confira o filtro.")
            if tudo:
                if app.dados is not None and not messagebox.askyesno("Importar seleção?",
                        "A seleção vai substituir a prévia aberta. Continuar?", parent=janela, default="no"):
                    importar.configure(state="normal")
                    return
                carregar(app, dados, arquivo.name if arquivo else "PostgreSQL local")
                janela.destroy()
            else:
                grade(amostra, [(n, 164) for n in dados.columns], dados.itertuples(index=False, name=None),
                      min(5,len(dados)))
                importar.configure(state="normal")
        tentar(obter)

    atualizar = ui.botao(corpo, text="Listar tabelas", command=listar)
    atualizar.pack(padx=9,pady=3,fill="x")
    tabelas = ui.menu(corpo, values=["Tabela"], command=colunas)
    tabelas.nome_acessivel = "Tabela para importar"
    tabelas.pack(fill="x", padx=9, pady=5)
    ui.texto(corpo, "Filtro opcional por igualdade exata de texto", 13, ui.SUAVE).pack(anchor="w",padx=9)
    linha = ctk.CTkFrame(corpo, fg_color="transparent")
    linha.pack(fill="x", padx=9,pady=4)
    filtro = ui.menu(linha, values=[sem], command=mudar_filtro)
    filtro.nome_acessivel = "Coluna do filtro"
    filtro.pack(side="left", expand=True, fill="x", padx=(0,6))
    termo = ui.entrada(linha)
    termo.nome_acessivel = "Valor exato"
    termo.pack(side="right", expand=True, fill="x")
    termo.bind("<KeyRelease>", lambda _: zerar(), add="+")
    previa = ui.botao(corpo,text="Conferir até 20 linhas", command=lambda: consultar(False))
    previa.pack(fill="x",padx=9,pady=6)
    amostra = ui.painel(corpo)
    amostra.pack(fill="x",padx=9)
    importar = ui.botao(janela, text="Importar todas as linhas da seleção", principal=True,
                        command=lambda: consultar(True),height=38)
    importar.pack(side="bottom", padx=24, pady=(4,14), fill="x")
    trocar()
    return janela
