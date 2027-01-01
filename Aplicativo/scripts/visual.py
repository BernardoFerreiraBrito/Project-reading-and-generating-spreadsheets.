"""Cores, tipos de letra e componentes comuns do Task automation project."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

NOME = "Task automation project"
RECURSOS = Path(__file__).resolve().parents[1] / "recursos"
# Cada linha segue a mesma ordem de uso, do fundo ao texto dos avisos.
# Os tons de destaque são mais escuros sobre o fundo claro para manter a leitura.
PALETAS = {
    "Escuro": (
        "#090D1B", "#11182C", "#1B2540", "#334565", "#F5F8FF", "#B9C7DE",
        "#28E3EB", "#43E3B3", "#C3A9FF", "#FFB260", "#042331", "#153743",
        "#103332", "#292446", "#463872", "#151F38", "#FFCD97", "#28445D",
    ),
    "Claro": (
        "#EFF4FA", "#FFFFFF", "#E5ECF6", "#B7C7DC", "#102240", "#405472",
        "#006974", "#00674D", "#5A399D", "#97400B", "#FFFFFF", "#D8F4F6",
        "#D7F5EA", "#EEE7FF", "#E2D8FC", "#F1F5FC", "#8C3100", "#C6DBEE",
    ),
    # A distinção entre acerto e alerta combina texto, azul e âmbar.
    "Daltonismo escuro": (
        "#081526", "#10243B", "#1A304D", "#728BA8", "#FFFFFF", "#D3DEEF",
        "#91CEFF", "#ADDFFF", "#E6D8FF", "#FFCD64", "#07172B", "#183859",
        "#163755", "#332B53", "#464271", "#172F48", "#FFE18A", "#344A65",
    ),
    "Daltonismo claro": (
        "#F3F6FC", "#FFFFFF", "#E9EFF9", "#718098", "#111D33", "#344763",
        "#124C86", "#103968", "#4D368B", "#743D00", "#FFFFFF", "#D8ECFF",
        "#DBEDFF", "#EEE8FF", "#D9CDF9", "#EEF4FA", "#653100", "#C7DBF0",
    ),
    "Alto contraste": (
        "#000000", "#000000", "#101010", "#A5A5A5", "#FFFFFF", "#FFFFFF",
        "#00FFFF", "#6BFF9C", "#F1C9FF", "#FFD956", "#000000", "#003444",
        "#052C20", "#240D37", "#47255B", "#191919", "#FFF273", "#383838",
    ),
}
TAMANHOS = (100, 115, 130)


def escolher(tema="Escuro", tamanho=100):
    """A janela inteira usa as mesmas cores, inclusive a tabela e os diálogos."""
    global TEMA, TAMANHO, FUNDO, PAINEL, CAMPO, BORDA, TEXTO, SUAVE, CIANO, VERDE
    global LILAS, LARANJA, TINTA, ATIVO, SUCESSO, NOTA, ABA, PAR, ALERTA, HOVER
    TEMA, TAMANHO = tema, tamanho
    (FUNDO, PAINEL, CAMPO, BORDA, TEXTO, SUAVE, CIANO, VERDE, LILAS, LARANJA,
     TINTA, ATIVO, SUCESSO, NOTA, ABA, PAR, ALERTA, HOVER) = PALETAS[tema]
    ctk.set_appearance_mode("light" if tema in ("Claro", "Daltonismo claro") else "dark")


escolher()


def tamanho_px(base):
    return round(base * TAMANHO / 100)


def fonte(tamanho=13, negrito=False):
    return ctk.CTkFont(family="Segoe UI", size=tamanho_px(tamanho), weight="bold" if negrito else "normal")


def icone(pai, nome, fundo=None):
    """Os desenhos já vêm no pacote e o Tk lê PNG sem precisar de Pillow."""
    imagem = tk.PhotoImage(master=pai, file=str(RECURSOS / f"{nome}.png"))
    escala = pai._get_widget_scaling()
    if escala >= 1.75:
        imagem = imagem.zoom(2)
    rotulo = tk.Label(pai, image=imagem, background=fundo or PAINEL, bd=0, padx=0, pady=0)
    rotulo.imagem = imagem  # Mantém a imagem em memória enquanto o rótulo existir.
    return rotulo


def painel(pai, **opcoes):
    return ctk.CTkFrame(pai, fg_color=PAINEL, border_width=1, border_color=BORDA,
                        corner_radius=14, **opcoes)


def texto(pai, titulo="", tamanho=13, cor=None, negrito=False, **opcoes):
    return ctk.CTkLabel(pai, text=titulo, font=fonte(tamanho, negrito),
                        text_color=cor or TEXTO, height=tamanho_px(tamanho) + 5, **opcoes)


def menu(pai, width=120, height=33, **opcoes):
    """Largura fixa para um nome de arquivo comprido não empurrar a prévia."""
    return ctk.CTkOptionMenu(
        pai, width=width, height=max(height, tamanho_px(22)), dynamic_resizing=False, corner_radius=8,
        font=fonte(), dropdown_font=fonte(), fg_color=CAMPO, button_color=BORDA,
        text_color=TEXTO, text_color_disabled=SUAVE, button_hover_color=HOVER,
        dropdown_fg_color=CAMPO, dropdown_hover_color=HOVER, dropdown_text_color=TEXTO,
        **opcoes,
    )


def entrada(pai, **opcoes):
    return ctk.CTkEntry(pai, height=33, fg_color=CAMPO, border_width=1, border_color=BORDA,
                        text_color=TEXTO, placeholder_text_color=SUAVE, font=fonte(), **opcoes)


def caixa(pai, **opcoes):
    return ctk.CTkCheckBox(
        pai, width=20, height=23, checkbox_width=18, checkbox_height=18, corner_radius=5,
        font=fonte(), border_width=2, fg_color=VERDE, hover_color=CIANO,
        checkmark_color=TINTA, border_color=SUAVE, text_color=opcoes.pop("text_color", TEXTO), **opcoes,
    )


def botao(pai, principal=False, **opcoes):
    return ctk.CTkButton(
        pai, fg_color=CIANO if principal else CAMPO,
        text_color=TINTA if principal else TEXTO, text_color_disabled=SUAVE,
        hover_color=VERDE if principal else HOVER, font=fonte(13, True),
        corner_radius=9, **opcoes,
    )


def configurar_tabela(janela):
    """O tema clam permite colorir também o cabeçalho da tabela no Windows."""
    estilo = ttk.Style(janela)
    estilo.theme_use("clam")
    escala = janela._get_window_scaling()
    tamanho = -round(tamanho_px(13) * escala)
    estilo.configure(
        "Dados.Treeview", background=PAINEL, fieldbackground=PAINEL, foreground=TEXTO,
        font=("Segoe UI", tamanho), rowheight=round(tamanho_px(33) * escala),
        borderwidth=0, lightcolor=PAINEL, darkcolor=PAINEL, bordercolor=PAINEL,
    )
    estilo.layout("Dados.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    estilo.map("Dados.Treeview", background=[("selected", CIANO)],
               foreground=[("selected", TINTA)])
    estilo.configure(
        "Dados.Treeview.Heading", foreground=TEXTO, background=CAMPO,
        font=("Segoe UI", tamanho, "bold"), padding=(6, 9),
        relief="flat", bordercolor=BORDA, darkcolor=CAMPO, lightcolor=CAMPO,
    )
    estilo.map("Dados.Treeview.Heading", background=[("active", HOVER)])


def nova_janela(pai, titulo, largura, altura):
    """Mantém as ações de exportação e dos relatórios perto da janela principal."""
    janela = ctk.CTkToplevel(pai, fg_color=FUNDO)
    janela.title(f"{titulo}  •  {NOME}")
    janela.transient(pai)
    escala = pai._get_window_scaling()
    largura = min(tamanho_px(largura), int((pai.winfo_screenwidth() - 30) / escala))
    altura = min(tamanho_px(altura), int((pai.winfo_screenheight() - 90) / escala))
    x = max(0, pai.winfo_rootx() + int((pai.winfo_width() - largura * escala) / 2))
    y = max(0, pai.winfo_rooty() + int((pai.winfo_height() - altura * escala) / 2))
    janela.geometry(f"{largura}x{altura}+{x}+{y}")
    janela.minsize(largura, min(altura, 380))
    def aplicar_icone():
        if janela.winfo_exists():
            janela.iconbitmap(str(RECURSOS / "aplicativo.ico"))
    # A janela pode ser fechada antes do temporizador. O agendamento pertence à raiz.
    pai.after(300, aplicar_icone)
    janela.bind("<Escape>", lambda evento: janela.destroy())
    janela.grab_set()
    from scripts import teclado
    janela.after_idle(lambda: teclado.preparar(janela))
    janela.bind("<F2>", lambda e: pai.ler_estado(janela))
    return janela


# Processamento local. Nenhuma thread de trabalho deve ler ou escrever widgets Tk.
def _cor_entre(inicio, fim, peso):
    valores = (round(int(inicio[i:i+2], 16) * (1-peso) + int(fim[i:i+2], 16) * peso)
               for i in (1, 3, 5))
    return "#" + "".join(f"{v:02x}" for v in valores)


def destacar(app, passo):
    """Dois ciclos lentos. A dica de texto permanece após o brilho."""
    from math import sin, pi
    if getattr(app, "_timer_passo", None):
        app.after_cancel(app._timer_passo)
        app._timer_passo = None
    if not app.modo_iniciante or TEMA == "Alto contraste":
        return
    botao = app.passos[passo-1]

    def pulsar(i):
        app._timer_passo = None
        if not botao.winfo_exists() or app.passo_atual != passo:
            return
        if getattr(app, "ocupado", False) or i >= 56:
            botao.configure(fg_color=CIANO, border_color=CIANO)
            return
        intensidade = sin(pi*i/28) ** 2
        clara = "claro" in TEMA.lower()
        destino = "#000000" if clara else "#FFFFFF"
        cor = _cor_entre(CIANO, destino, .38*intensidade)
        botao.configure(fg_color=cor, border_color=cor)
        app._timer_passo = app.after(80, pulsar, i+1)
    app._timer_passo = app.after(100, pulsar, 0)


def bloquear(app, ativo):
    """Preserva os bloqueios anteriores, inclusive os passos ainda não disponíveis."""
    if ativo:
        app.ocupado = True
        app._estados_antes = [(b, b.cget("state")) for b in app.passos]
        for b,_ in app._estados_antes:
            b.configure(state="disabled")
    else:
        for b,estado in app._estados_antes:
            if b.winfo_exists():
                b.configure(state=estado)
        app.ocupado = False


def processar(app, titulo, tarefa, *, detalhe="Aguarde a conferência dos dados.", com_progresso=False):
    """Devolve o resultado ou propaga o erro depois de liberar a tela.

    wait_variable mantém os eventos da interface rodando enquanto o Python
    calcula. A fila só transporta dados. A janela não permite uma segunda ação.
    """
    from queue import SimpleQueue, Empty
    from threading import Thread
    from time import monotonic
    if not isinstance(app, tk.Misc):
        # Os geradores de amostras também usam o mesmo motor, sem criar tela.
        return tarefa(lambda *args: None) if com_progresso else tarefa()
    if getattr(app,"ocupado",False):
        raise ValueError("Já há uma operação em andamento. Aguarde a conclusão.")
    anterior = app.grab_current()
    pai = anterior.winfo_toplevel() if anterior else app
    area = app.area_trabalho if pai == app else pai
    foco = app.focus_get()
    fila = SimpleQueue()
    termino = tk.BooleanVar(app, False)
    iniciado = monotonic()
    saida = []
    lembrete = app.mensagem.get()
    animar = app.modo_iniciante and TEMA != "Alto contraste"
    # O cartão só é mostrado em operações perceptíveis para evitar flashes em arquivos leves.
    tela = tk.Frame(area, bg=FUNDO, cursor="watch", takefocus=True)
    tela.bindtags((str(tela),))
    def ignorar_tecla(evento):
        return "break"
    tela.bind("<Key>", ignorar_tecla)
    painel = tk.Frame(tela, bg=PAINEL, padx=24, pady=18, highlightbackground=BORDA, highlightthickness=1)
    painel.place(relx=.5, rely=.5, anchor="center", relwidth=.82)
    def etiqueta(msg,cor,tam,negrito=False):
        w=tk.Label(painel,text=msg,fg=cor,bg=PAINEL,anchor="w",justify="left",
                   font=("Segoe UI",-tamanho_px(tam),"bold" if negrito else "normal"))
        w.pack(fill="x",pady=3)
        return w
    estado = etiqueta("EM ANDAMENTO",CIANO,12,True)
    etapa = etiqueta(titulo,TEXTO,21,True)
    descricao = etiqueta(detalhe,SUAVE,14)
    desenho = tk.Canvas(painel,height=118,bg=PAINEL,bd=0,highlightthickness=0)
    desenho.pack(fill="x",pady=12)
    aviso=etiqueta("A seleção será liberada ao terminar.",SUAVE,13)
    def ajustar_textos(evento):
        # Uma única atualização por mudança de largura evita ciclos de redimensionamento.
        limite = max(145, evento.width - 8)
        if int(etapa.cget("wraplength")) != limite:
            for campo in (etapa, descricao, aviso):
                campo.configure(wraplength=limite)
    etapa.bind("<Configure>", ajustar_textos)
    atual = [0,0]
    def notificar(i, n=None):
        # Texto para uma etapa real ou dois números para o lote de arquivos.
        if n is None:
            fila.put(("etapa", str(i)))
        else:
            fila.put(("progresso",(i,n)))
    def executar():
        try:
            resultado = tarefa(notificar) if com_progresso else tarefa()
        except BaseException as erro:
            fila.put(("falha",erro))
        else:
            fila.put(("fim",resultado))
    def mostrar():
        tempo = monotonic()-iniciado
        i,n = atual
        info = f"ARQUIVO {i} DE {n}" if n else "EM ANDAMENTO"
        estado.configure(text=f"{info}     ·     {int(tempo)} s")
        largura = max(50,desenho.winfo_width()-2)
        desenho.delete("all")
        # Uma miniatura de tabela dá retorno visual mesmo sem saber a quantidade total de linhas.
        for linha in range(5):
            for col,(x,w) in enumerate(((.01,.20),(.26,.34),(.65,.15),(.85,.14))):
                fim = w * (1 if linha==0 else .62 + ((linha*5+col*7)%4)*.1)
                luz = max(0,1-abs((tempo*.8)%1.8-.35-x)*2.8) if animar else 0
                cor = _cor_entre(BORDA if linha==0 else CAMPO, CIANO, .32*luz)
                y=8+linha*20
                desenho.create_line(x*largura,y,(x+fim)*largura,y,width=9,fill=cor,capstyle="round")
        desenho.create_line(0,111,largura,111,width=4,fill=BORDA)
        if n:
            desenho.create_line(0,111,largura*i/n,111,width=4,fill=CIANO)
        elif animar:
            x=(tempo*.55)%1.32-.32
            desenho.create_line(largura*x,111,largura*(x+.32),111,width=4,fill=CIANO)
    def acompanhar():
        try:
            while True:
                acao, valor = fila.get_nowait()
                if acao == "etapa":
                    etapa.configure(text=valor)
                    app.mensagem.set(valor+"… Aguarde a conclusão.")
                    continue
                if acao == "progresso":
                    atual[:] = valor
                    continue
                saida.extend((acao,valor))
                termino.set(True)
                return
        except Empty:
            pass
        if monotonic()-iniciado >= .15:
            if tela.winfo_width()<=1:
                tela.place(x=0,y=0,width=0,height=0,relwidth=1,relheight=1)
                tela.tkraise()
                tela.focus_set()
            mostrar()
        app.after(65, acompanhar)

    # Objetos Tk de uma janela já fechada precisam ser liberados na thread da janela.
    # Evita que a criação de muitas células Excel acione esses finalizadores no trabalho.
    import gc
    gc.collect()
    bloquear(app,True)
    protocolo = pai.protocol("WM_DELETE_WINDOW")
    try:
        ao_fechar = pai.register(app.bell)
        pai.tk.call("wm","protocol",pai._w,"WM_DELETE_WINDOW",ao_fechar)
        app.mensagem.set(titulo+"… Aguarde antes de iniciar outra ação.")
        # A captura também protege o intervalo antes de aparecer o cartão.
        tela.place(x=0,y=0,width=1,height=1)
        tela.grab_set()
        tela.focus_set()
        Thread(target=executar,name="Planilhas",daemon=True).start()
        app.after(25, acompanhar)
        app.wait_variable(termino)
    finally:
        pai.tk.call("wm","protocol",pai._w,"WM_DELETE_WINDOW",protocolo)
        pai.deletecommand(ao_fechar)
        tela.grab_release()
        tela.destroy()
        if anterior and anterior.winfo_exists():
            anterior.grab_set()
        if foco and foco.winfo_exists():
            foco.focus_set()
        app.mensagem.set(lembrete)
        bloquear(app,False)
    if saida[0]=="falha":
        raise saida[1]
    return saida[1]
