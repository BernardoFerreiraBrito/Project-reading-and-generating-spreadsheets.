"""Permite arrastar arquivos do Explorador para a própria janela do aplicativo."""

from __future__ import annotations

import ctypes as ct
from ctypes import wintypes as win
import sys
from tkinter import TclError
from typing import Callable


def _ler_caminhos(pacote, consultar) -> list[str]:
    """Lê todos os caminhos Unicode antes de o Windows liberar o pacote."""
    quantidade = consultar(pacote, 0xFFFFFFFF, None, 0)
    caminhos = []
    for indice in range(quantidade):
        # Primeiro medimos o nome para não truncar caminhos compridos.
        tamanho = consultar(pacote, indice, None, 0)
        if not tamanho:
            return []
        texto = ct.create_unicode_buffer(tamanho + 1)
        if consultar(pacote, indice, texto, tamanho + 1) != tamanho:
            return []
        caminhos.append(texto.value)
    return caminhos


def ativar(janela, ao_receber: Callable[[list[str]], None]) -> bool:
    """Ative uma vez na thread do Tk, depois de montar a janela principal.

    A seleção pelo botão continua disponível se o Windows recusar o recurso.
    A validação dos arquivos fica na mesma função usada pelo seletor do app.
    """
    if sys.platform != "win32":
        return False
    if getattr(janela, "_recepcao_arquivos", None) is not None:
        return True

    # Somente a janela deste programa recebe a mensagem WM_DROPFILES.
    GA_ROOT, WM_DROPFILES, WM_NCDESTROY = 2, 0x0233, 0x0082
    tipo_evento = ct.WINFUNCTYPE(
        ct.c_ssize_t, win.HWND, win.UINT, win.WPARAM, win.LPARAM, ct.c_size_t, ct.c_size_t
    )
    try:
        user = ct.WinDLL("user32")
        shell = ct.WinDLL("shell32")
        controles = ct.WinDLL("comctl32")
        user.GetAncestor.argtypes = [win.HWND, win.UINT]
        user.GetAncestor.restype = win.HWND
        shell.DragAcceptFiles.argtypes = [win.HWND, win.BOOL]
        shell.DragAcceptFiles.restype = None
        shell.DragQueryFileW.argtypes = [win.HANDLE, win.UINT, win.LPWSTR, win.UINT]
        shell.DragQueryFileW.restype = win.UINT
        shell.DragFinish.argtypes = [win.HANDLE]
        shell.DragFinish.restype = None
        controles.SetWindowSubclass.argtypes = [win.HWND, tipo_evento, ct.c_size_t, ct.c_size_t]
        controles.SetWindowSubclass.restype = win.BOOL
        controles.RemoveWindowSubclass.argtypes = [win.HWND, tipo_evento, ct.c_size_t]
        controles.RemoveWindowSubclass.restype = win.BOOL
        controles.DefSubclassProc.argtypes = [win.HWND, win.UINT, win.WPARAM, win.LPARAM]
        controles.DefSubclassProc.restype = ct.c_ssize_t

        # O Tk fornece o identificador da área interna. O Explorador usa a janela externa.
        destino = user.GetAncestor(janela.winfo_id(), GA_ROOT)
        if not destino:
            return False

        def entregar(caminhos):
            # Não troque os dados durante um diálogo de exportação ou de relatório.
            if janela.grab_current() in (None, janela):
                ao_receber(caminhos)

        @tipo_evento
        def evento(hwnd, mensagem, wparam, lparam, identificador, dados):
            if mensagem == WM_DROPFILES:
                try:
                    arquivos = _ler_caminhos(wparam, shell.DragQueryFileW)
                    if arquivos:
                        # O pandas só abre os arquivos depois de o evento nativo terminar.
                        janela.after_idle(entregar, arquivos)
                except (OSError, ValueError, RuntimeError, TclError):
                    # O Explorador pode cancelar a entrega ou o Tk já estar fechando.
                    pass
                finally:
                    shell.DragFinish(wparam)
                return 0
            if mensagem == WM_NCDESTROY:
                controles.RemoveWindowSubclass(hwnd, evento, identificador)
                janela._recepcao_arquivos = None
            return controles.DefSubclassProc(hwnd, mensagem, wparam, lparam)

        if not controles.SetWindowSubclass(destino, evento, 1, 0):
            return False
        # Guarde a referência Python enquanto o Windows puder chamar a função.
        janela._recepcao_arquivos = evento
        shell.DragAcceptFiles(destino, True)
        return True
    except (AttributeError, OSError, RuntimeError, TclError):
        return False
