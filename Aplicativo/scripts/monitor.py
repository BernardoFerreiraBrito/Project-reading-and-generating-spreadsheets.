"""Observa apenas a pasta autorizada durante a sessão. Não cria serviço do Windows."""
from pathlib import Path
from threading import Event, Thread
from queue import SimpleQueue, Empty
from tkinter import filedialog, messagebox
from scripts import lotes, perfis, motor, diario as d, visual as ui
from scripts.leitura import EXTENSOES


def listar(pasta):
    # A pasta é observada sem entrar em subpastas ou seguir atalhos.
    itens = {}
    for p in pasta.iterdir():
        if p.name.startswith(("~", ".")) or p.suffix.lower() not in EXTENSOES:
            continue
        if p.is_symlink() or not p.is_file():
            continue
        try:
            st = p.stat()
            itens[p] = st.st_size, st.st_mtime_ns
        except FileNotFoundError:
            continue
    return itens


class Observador:
    """Arquivos antigos ficam fora. Duas observações estáveis evitam processar cópias em andamento."""
    def __init__(self, entrada, saida, perfil):
        self.entrada = Path(entrada).resolve()
        self.saida = Path(saida).resolve()
        if self.entrada == self.saida:
            raise ValueError("Escolha uma pasta de saída diferente da entrada.")
        self.perfil = perfil
        self.concluidos = listar(self.entrada)
        self.ultima = {}
        self.parar = Event()
        self.eventos = SimpleQueue()

    def verificar(self):
        atual = listar(self.entrada)
        self.concluidos = {p: v for p,v in self.concluidos.items() if p in atual}
        for p, marca in atual.items():
            if self.parar.is_set():
                return
            if self.concluidos.get(p) == marca or self.ultima.get(p) != marca:
                continue
            item = lotes._inspecionar_arquivo(p, self.perfil)
            if item["estado"] != "Pronto" or set(item["colunas"]) != set(self.perfil["tipos"]):
                motivo = item["motivo"] if item["estado"] != "Pronto" else "Cabeçalhos diferentes do perfil."
                aviso = f"Revisar   /   {p.name}   /   {motivo}"
            else:
                item["confirmado"] = True
                resultado = lotes.executar([item], self.perfil, self.saida, motor.processar,
                                            cancelar=self.parar.is_set)[0]
                aviso = f'{resultado["estado"]}   /   {p.name}   /   {resultado["motivo"]}'
                if resultado["saida"]:
                    aviso += f'   /   {resultado["saida"]}'
            self.concluidos[p] = marca
            self.eventos.put(aviso)
        self.ultima = atual

    def executar(self):
        try:
            while not self.parar.wait(4):
                self.verificar()
        except Exception:
            self.eventos.put("Monitor interrompido. Confira a conexão e as permissões das pastas.")
        finally:
            self.parar.set()


def abrir(app):
    j, area = d.janela(app, "Automação por pasta",
        "Selecione um perfil de F4. Só arquivos novos ou modificados após o início serão processados. "
        "Aguarde duas leituras estáveis, a cada 4 segundos. Cabeçalhos diferentes e campos autodeclarados exigem revisão. "
        "Use pastas locais privadas. As saídas em Excel são legíveis. O monitor para ao sair do aplicativo.")
    perf = {p["nome"]:p for p in perfis.listar_perfis()}
    if perf:
        menu = ui.menu(area, values=list(perf))
        menu.pack(fill="x", padx=14, pady=8)
    else:
        d.frase(area, "Crie um perfil em F4 antes de iniciar.", ui.ALERTA)
    botoes = d.linha(area)
    estado = d.frase(area, "Monitor parado", ui.CIANO, True)
    caminhos = d.frase(area, "")
    eventos = d.frase(area, "")
    if not hasattr(app, "log_monitor"):
        app.log_monitor = []

    def parar():
        monitor = getattr(app, "monitor", None)
        if monitor:
            monitor.parar.set()

    def iniciar():
        entrada = filedialog.askdirectory(title="Pasta de entrada", parent=j)
        if not entrada:
            return
        saida = filedialog.askdirectory(title="Pasta para as cópias limpas", parent=j)
        if not saida:
            return
        try:
            monitor = Observador(entrada, saida, perf[menu.get()])
        except (ValueError, OSError) as erro:
            return messagebox.showwarning("Confira as pastas", str(erro), parent=j)
        if not messagebox.askokcancel("Iniciar automação?", f"Perfil  /  {menu.get()}\nDe  /  {entrada}\n"
                f"Para  /  {saida}\n\nO Excel poderá conter todos os campos de origem, incluindo dados pessoais. "
                "Autorizar o processamento nesta sessão?", parent=j, default="cancel"):
            return
        app.log_monitor.clear()
        app.monitor = monitor
        app.worker_monitor = Thread(target=monitor.executar, daemon=True)
        app.worker_monitor.start()
        atualizar(agendar=False)

    iniciar_btn = d.botao(botoes, "Iniciar", iniciar, True)
    parar_btn = d.botao(botoes, "Parar", parar)
    d.botao(botoes, "Voltar ao aplicativo", j.destroy)

    def atualizar(agendar=True):
        monitor = getattr(app, "monitor", None)
        ativo = monitor and app.worker_monitor.is_alive()
        iniciar_btn.configure(state="disabled" if ativo or not perf else "normal")
        parar_btn.configure(state="normal" if ativo else "disabled")
        if monitor:
            nome = monitor.perfil["nome"]
            situacao = "Finalizando" if ativo and monitor.parar.is_set() else "Monitorando" if ativo else "Parado"
            estado.configure(text=f"{situacao}   /   {nome}")
            caminhos.configure(text=f"Entrada   /   {monitor.entrada}\nSaída   /   {monitor.saida}")
            while True:
                try:
                    app.log_monitor.insert(0, monitor.eventos.get_nowait())
                except Empty:
                    break
            del app.log_monitor[30:]
            eventos.configure(text="\n\n".join(app.log_monitor) or "Nenhum arquivo novo.")
        if agendar:
            j.after(700, atualizar)
    atualizar()
    return j
