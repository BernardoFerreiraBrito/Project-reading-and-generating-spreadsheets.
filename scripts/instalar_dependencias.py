"""Instala as bibliotecas do projeto usando o Python selecionado no VS Code."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys


def main() -> None:
    """Pede ao pip, pelo próprio interpretador, que instale requirements.txt."""
    arquivo_requisitos = Path(__file__).resolve().parents[1] / "requirements.txt"
    comando_python = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "-r",
        str(arquivo_requisitos),
    ]
    print("Instalando dependências no ambiente Python selecionado no VS Code...")
    resultado = subprocess.run(comando_python, check=False)
    if resultado.returncode == 0:
        print("Instalação concluída. Agora abra app.py e clique em Executar Arquivo do Python.")
    else:
        print(
            "A instalação não terminou. Confira a conexão com a internet e tente novamente. "
            "O pip baixa apenas as bibliotecas listadas no requirements.txt."
        )
        raise SystemExit(resultado.returncode)


if __name__ == "__main__":
    main()
