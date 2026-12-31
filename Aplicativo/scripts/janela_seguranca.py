"""Controles de proteção do histórico e de cópias de arquivos no Windows."""
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk

from scripts import protecao as seg, visual as ui
from scripts.banco_local import ErroBanco


def abrir(app, historico, recarregar):
    banco = app.historico.banco
    janela = ui.nova_janela(app, "Segurança e cópias", 680, 645)
    janela.transient(historico)
    try:
        estado = banco.situacao()
    except ErroBanco:
        estado = "Verificar arquivo"
    def fechar(*_):
        janela.destroy()
        if historico.winfo_exists():
            historico.grab_set()
    janela.bind("<Escape>", fechar)
    ui.botao(janela, text="Voltar ao histórico", command=fechar).pack(side="bottom",pady=12)
    painel = ctk.CTkScrollableFrame(janela,fg_color=ui.FUNDO,scrollbar_button_color=ui.BORDA)
    painel.pack(fill="both",expand=True,padx=15,pady=(8,0))

    def linha(texto, titulo=False):
        ui.texto(painel,texto,17 if titulo else 13,ui.CIANO if titulo else ui.TEXTO,titulo,
                 wraplength=ui.tamanho_px(565),justify="left",anchor="w").pack(fill="x",padx=12,pady=(12,4))

    def executar(acao):
        try:
            acao()
        except (ErroBanco, seg.ErroProtecao) as erro:
            messagebox.showerror("Proteção local",str(erro),parent=janela)
        except FileExistsError:
            messagebox.showwarning("Escolha outro nome","Esse arquivo já existe. A cópia anterior foi preservada.",parent=janela)
        except (OSError, MemoryError):
            messagebox.showerror("Não consegui concluir","Confira as permissões da pasta, o tamanho do arquivo e o espaço disponível.",parent=janela)

    def botao(nome, funcao, ativo=True):
        ui.botao(painel,text=nome,height=35,command=lambda:executar(funcao),
                 state="normal" if ativo else "disabled").pack(fill="x",padx=12,pady=4)

    def escolher(ext):
        return filedialog.askopenfilename(parent=janela,title="Selecione uma cópia",
                                          filetypes=[("Arquivo protegido","*"+ext)])

    def salvar(ext, nome):
        return filedialog.asksaveasfilename(parent=janela,title="Salvar com um nome novo",
                    defaultextension=ext,initialfile=nome+ext,filetypes=[("Cópia","*"+ext)])

    def informar(texto):
        messagebox.showinfo("Proteção local",texto,parent=janela)

    def backup():
        destino = salvar(".tapbak","Historico_"+datetime.now().strftime("%Y%m%d_%H%M%S"))
        if destino:
            banco.backup(destino)
            n = banco.conferir_backup(destino)
            informar(f"Cópia protegida e conferida. Trabalhos incluídos — {n}.")

    def conferir():
        origem = escolher(".tapbak")
        if origem:
            n = banco.conferir_backup(origem)
            informar(f"O Windows abriu a cópia e o banco passou na verificação. Trabalhos — {n}.\nO histórico atual foi mantido.")

    def restaurar():
        origem = escolher(".tapbak")
        if not origem:
            return
        n = banco.conferir_backup(origem)
        if not messagebox.askyesno("Restaurar o histórico?",
                f"A cópia contém {n} trabalho(s). Ela substituirá o histórico e o modo de salvamento. "
                "Se houver um histórico protegido, uma cópia dele será guardada na pasta do banco. "
                "A tabela aberta na tela continua como está. Deseja prosseguir?",
                parent=janela,default="no"):
            return
        anterior = banco.restaurar(origem)
        recarregar()
        informar("Histórico restaurado." + (f"\nCópia da versão anterior em\n{anterior}" if anterior else ""))
        fechar()

    def proteger_arquivo():
        origem = filedialog.askopenfilename(parent=janela,title="Escolha um documento",
                          filetypes=[("Documentos"," ".join("*"+t for t in seg.EXTENSOES))])
        if not origem:
            return
        destino = salvar(".tap","Documento_protegido")
        if destino:
            seg.proteger_documento(origem,destino)
            informar("Cópia protegida criada. O documento original continua legível e foi mantido.")

    def recuperar_arquivo():
        arquivo = escolher(".tap")
        if not arquivo:
            return
        tipo, conteudo = seg.ler_documento(arquivo)
        if messagebox.askyesno("Gerar uma cópia legível?",
                f"Será criado um novo arquivo {tipo} sem criptografia. Só abra documentos de origem confiável. Continuar?",
                parent=janela,default="no"):
            destino = salvar(tipo,"Documento_recuperado")
            if destino:
                seg.salvar_documento(destino,tipo,conteudo)
                informar("Novo documento legível criado. A cópia protegida foi preservada.")

    linha("Proteção do histórico",True)
    linha({"Antigo":"O banco anterior está sem criptografia. Volte e clique em Proteger histórico.",
           "Novo":"O novo histórico será criptografado quando você ativar o salvamento.",
           "Protegido":"O arquivo do histórico está em formato protegido pelo Windows."}.get(estado,estado))
    linha("Use a mesma conta do Windows neste computador para recuperar as cópias. "
          "Quem usar sua sessão aberta pode acessar os dados. Backups continuam incluindo registros excluídos depois da cópia.")
    botao("Criar backup protegido (.tapbak)",backup,estado=="Protegido")
    botao("Verificar backup sem restaurar",conferir)
    botao("Restaurar histórico",restaurar,estado in ("Novo","Protegido"))
    linha("Documentos e relatórios",True)
    linha("O Excel e o HTML comuns continuam legíveis. Você pode gerar uma cópia protegida de até 128 MB "
          "sem alterar a origem. Para usar no Excel ou no navegador, recupere uma cópia legível.")
    botao("Proteger cópia de arquivo (.tap)",proteger_arquivo)
    botao("Recuperar documento protegido",recuperar_arquivo)
    return janela
