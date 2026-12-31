"""Gera os ícones da interface. Só execute se quiser redesenhá-los com Pillow."""
from pathlib import Path

from PIL import Image, ImageDraw

PASTA = Path(__file__).resolve().parents[1] / "recursos"
CIANO, LILAS, VERDE, LARANJA = "#28E3EB", "#B497FF", "#43E3B3", "#FFB260"
ESCALA = 4  # Desenhamos em tamanho maior para suavizar as curvas no tamanho final.


class Figura:
    def __init__(self, largura, altura):
        self.tamanho = largura, altura
        self.imagem = Image.new("RGBA", (largura * ESCALA, altura * ESCALA))
        self.desenho = ImageDraw.Draw(self.imagem)

    def coordenadas(self, valores):
        return tuple(round(x * ESCALA) for x in valores)

    def caixa(self, pontos, raio, fundo=None, borda=None, espessura=1):
        self.desenho.rounded_rectangle(
            self.coordenadas(pontos), raio * ESCALA, fundo, borda, round(espessura * ESCALA)
        )

    def linha(self, pontos, cor, espessura=2):
        self.desenho.line(self.coordenadas(pontos), cor, round(espessura * ESCALA), joint="curve")

    def salvar(self, nome):
        self.imagem.resize(self.tamanho, Image.Resampling.LANCZOS).save(PASTA / f"{nome}.png")


def principal():
    PASTA.mkdir(exist_ok=True)
    marca = Figura(44, 44)
    marca.caixa((1, 1, 43, 43), 12, "#112C40", "#258597", 1.4)
    for x, y, cor in [(10, 23, LILAS), (19, 15, CIANO), (28, 9, VERDE)]:
        marca.caixa((x, y, x + 6, 33), 2, cor)
    marca.salvar("marca")
    marca.imagem.save(PASTA / "aplicativo.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128)])

    arquivos = Figura(40, 40)
    arquivos.caixa((0, 0, 40, 40), 11, "#103342")
    arquivos.linha((10, 28, 10, 12, 17, 12, 20, 15, 30, 15, 30, 28, 10, 28), CIANO)
    arquivos.linha((10, 18, 30, 18), CIANO)
    arquivos.salvar("arquivos")
    for nome, fundo, cor in (("linhas", "#292446", LILAS), ("colunas", "#10373A", VERDE)):
        figura = Figura(40, 40)
        figura.caixa((0, 0, 40, 40), 11, fundo)
        figura.caixa((10, 11, 30, 29), 3, None, cor, 1.8)
        for pos in (17, 23):
            pontos = (pos, 12, pos, 28) if nome == "colunas" else (11, pos, 29, pos)
            figura.linha(pontos, cor, 1.6)
        figura.salvar(nome)
    alerta = Figura(40, 40)
    alerta.caixa((0, 0, 40, 40), 11, "#392B2C")
    alerta.caixa((10, 10, 30, 30), 10, None, LARANJA, 2)
    alerta.caixa((19, 14, 21, 21), 1, LARANJA)
    alerta.caixa((19, 23.5, 21, 25.5), 1, LARANJA)
    alerta.salvar("alertas")

    # Miniatura de uma planilha com os mesmos contrastes dos painéis.
    tela = Figura(276, 146)
    for x in range(18, 270, 15):
        for y in range(16, 136, 15):
            tela.caixa((x, y, x + 2, y + 2), 1, "#283C5B")
    for x, y, cor in [(47, 57, LILAS), (209, 14, VERDE), (231, 100, CIANO), (74, 116, LARANJA)]:
        tela.linha((x - 4, y, x + 4, y), cor, 1.6)
        tela.linha((x, y - 4, x, y + 4), cor, 1.6)
    tela.caixa((89, 19, 206, 106), 11, "#252143", "#7861B2", 1.6)
    tela.caixa((70, 32, 192, 119), 11, "#111E34", "#318DA3", 1.6)
    tela.caixa((80, 42, 182, 56), 4, "#1D4560")
    for x in (86, 92, 98):
        tela.caixa((x, 48, x + 2.5, 50.5), 1, CIANO)
    for x, cor in ((80, CIANO), (115, LILAS), (150, VERDE)):
        tela.caixa((x, 63, x + 30, 72), 2, cor)
        for y in (77, 89, 101):
            tela.caixa((x, y, x + 30, y + 7), 2, "#273D58")
    tela.caixa((162, 85, 208, 131), 23, "#0F1629")
    tela.caixa((166, 89, 204, 127), 19, CIANO)
    tela.linha((185, 118, 185, 99), "#073145", 3)
    tela.linha((177, 107, 185, 99, 193, 107), "#073145", 3)
    tela.salvar("importar")


if __name__ == "__main__":
    principal()
