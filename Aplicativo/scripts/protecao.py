"""Proteção local DPAPI do Windows. Chaves gerenciadas pelo perfil do usuário."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import tempfile

MARCA = b"TAP-DB-DPAPI\x01"
DOCUMENTO = b"TAP-FILE-DPAPI\x01"
SQLITE = b"SQLite format 3\x00"
# O histórico é aberto em memória. Recuse arquivos grandes em vez de truncar dados.
LIMITE = 128 * 1024 * 1024


class ErroProtecao(ValueError):
    """Permite mostrar a causa da falha sem revelar células ou credenciais."""


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.c_void_p)]


def _dpapi(dados, proteger):
    if os.name != "nt":
        raise ErroProtecao("A proteção local requer uma conta do Windows. O histórico permanece fechado.")
    if len(dados) > LIMITE + 65536:
        raise ErroProtecao("A edição atual aceita até 128 MB por arquivo protegido.")
    # Sem CRYPTPROTECT_LOCAL_MACHINE. Não há senha fixa no código ou no ZIP.
    entrada = _Blob(len(dados), ctypes.cast(ctypes.c_char_p(dados), ctypes.c_void_p))
    saida = _Blob()
    biblioteca = ctypes.WinDLL("crypt32.dll", use_last_error=True)
    funcao = biblioteca.CryptProtectData if proteger else biblioteca.CryptUnprotectData
    funcao.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.POINTER(_Blob), ctypes.c_void_p,
                       ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
    funcao.restype = wintypes.BOOL
    liberar = ctypes.WinDLL("kernel32.dll").LocalFree
    liberar.argtypes = [ctypes.c_void_p]
    liberar.restype = ctypes.c_void_p
    # CRYPTPROTECT_UI_FORBIDDEN impede solicitações interativas inesperadas.
    if not funcao(ctypes.byref(entrada), None, None, None, None, 1, ctypes.byref(saida)):
        if proteger:
            raise ErroProtecao("O Windows não conseguiu proteger os dados. Nada foi gravado sem criptografia.")
        raise ErroProtecao("O Windows não conseguiu abrir a cópia. Confira a conta, o computador e a integridade do arquivo.")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        if saida.pbData:
            ctypes.memset(saida.pbData, 0, saida.cbData)
            liberar(saida.pbData)


def selar(dados, marca=MARCA):
    if len(dados) > LIMITE:
        raise ErroProtecao("Esta versão trabalha com até 128 MB por arquivo. Reduza a seleção.")
    # A finalidade do arquivo também vai dentro da parte protegida.
    return marca + _dpapi(marca + dados, True)


def abrir(pacote, marca=MARCA):
    if not pacote.startswith(marca):
        raise ErroProtecao("Formato de proteção incompatível. Confira o tipo de arquivo escolhido.")
    dados = _dpapi(pacote[len(marca):], False)
    if not dados.startswith(marca) or len(dados) - len(marca) > LIMITE:
        raise ErroProtecao("O conteúdo protegido não corresponde ao tipo de arquivo.")
    return dados[len(marca):]


def ler(arquivo):
    with Path(arquivo).open("rb") as entrada:
        if os.fstat(entrada.fileno()).st_size > LIMITE + 65536:
            raise ErroProtecao("O arquivo excede o limite local de 128 MB.")
        return entrada.read(LIMITE + 65537)


@contextmanager
def exclusivo(caminho):
    """Uma janela por vez escreve no histórico. O Windows libera a trava ao fechar."""
    if os.name != "nt":
        raise ErroProtecao("A proteção do histórico requer o Windows.")
    import msvcrt
    trava = caminho.with_name(caminho.name + ".lock")
    if trava.is_symlink():
        raise ErroProtecao("Confira a pasta do histórico. Não use atalhos para a trava.")
    with trava.open("a+b") as arquivo:
        arquivo.seek(0)
        try:
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as erro:
            raise ErroProtecao("O histórico está em uso em outra janela. Tente de novo em instantes.") from erro
        try:
            yield
        finally:
            arquivo.seek(0)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)


def gravar(caminho, pacote, *, substituir=False):
    """Apenas bytes protegidos no arquivo temporário. Renomeie na mesma pasta."""
    caminho = Path(caminho)
    if not pacote.startswith((MARCA, DOCUMENTO)) or caminho.is_symlink():
        raise ErroProtecao("Não foi possível validar o destino da cópia protegida.")
    if not substituir and caminho.exists():
        raise ErroProtecao("Esse arquivo já existe. Escolha um nome novo.")
    with tempfile.TemporaryDirectory(dir=caminho.parent, prefix="tap_") as pasta:
        temporario = Path(pasta) / "dados.tmp"
        with temporario.open("xb") as saida:
            saida.write(pacote)
            saida.flush()
            os.fsync(saida.fileno())
        if ler(temporario) != pacote:
            raise ErroProtecao("Não foi possível verificar a gravação. O arquivo anterior foi preservado.")
        if substituir:
            os.replace(temporario, caminho)
        else:
            # No Windows, rename falha se outra janela tiver criado o destino.
            os.rename(temporario, caminho)


# Cópias opcionais para arquivos de uso diário. Não aceitamos executáveis nem caminhos embutidos.
EXTENSOES = (".xlsx", ".csv", ".tsv", ".txt", ".json", ".html", ".htm")


def proteger_documento(origem, destino):
    """Preserva o arquivo de entrada. Apenas o formato vai junto com o conteúdo."""
    origem, destino = Path(origem), Path(destino)
    tipo = origem.suffix.lower()
    if tipo not in EXTENSOES or destino.suffix.lower() != ".tap":
        raise ErroProtecao("Escolha uma planilha, texto, JSON ou relatório e salve com extensão .tap.")
    original = tipo.encode("ascii") + b"\x00" + ler(origem)
    pacote = selar(original, DOCUMENTO)
    if abrir(pacote, DOCUMENTO) != original:
        raise ErroProtecao("A conferência da cópia falhou. O arquivo original foi preservado.")
    gravar(destino, pacote)


def ler_documento(origem):
    conteudo = abrir(ler(origem), DOCUMENTO)
    tipo, separador, dados = conteudo.partition(b"\x00")
    if not separador or tipo not in (t.encode("ascii") for t in EXTENSOES):
        raise ErroProtecao("O formato do documento protegido é incompatível.")
    return tipo.decode("ascii"), dados


def salvar_documento(destino, tipo, dados):
    """Criação explícita de nova cópia legível. Não abre nem executa o documento."""
    destino = Path(destino)
    if tipo not in EXTENSOES or destino.suffix.lower() != tipo:
        raise ErroProtecao("Mantenha a extensão original do documento.")
    with destino.open("xb") as saida:
        saida.write(dados)
