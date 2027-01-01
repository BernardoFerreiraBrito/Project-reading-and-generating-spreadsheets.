"""Explica alertas reais da seleção. Nenhum valor original entra nas mensagens."""
from collections import Counter, defaultdict
from dataclasses import dataclass


# O mesmo texto orienta a janela e o Excel. O segundo campo é a ação sugerida.
# Não se calcula uma "nota de confiança" sem conhecer os valores verdadeiros.
ORIENTACOES = {
    "cruzado": ("Pedido em mais de um arquivo", "Confira se são itens diferentes ou se o total do mesmo pedido entrou duas vezes."),
    "magnitude": ("Valor fora do padrão", "Confira a moeda, os separadores e o documento de origem. O valor foi mantido."),
    "valor": ("Valor não reconhecido", "O valor ficou em branco e pode faltar na soma. Confira o separador decimal e a moeda."),
    "data": ("Data para revisar", "O registro pode ficar fora do mês escolhido. Confira dia e mês ou selecione Data BR, Data Europa ou Data EUA."),
    "moeda": ("Moedas diferentes", "Separe as moedas antes de comparar valores. Não há conversão de câmbio."),
    "taxa": ("Juros para revisar", "Confira a taxa, o prazo e o regime. Meses e anos diferentes podem impedir o cálculo."),
    "total": ("Total divergente", "O total informado foi mantido. Compare quantidade e preço e verifique descontos, frete ou impostos."),
    "subtotal": ("Possível subtotal", "Essa linha foi mantida. Somá-la com os itens pode duplicar valores. Confira o intervalo da tabela."),
    "formato": ("Formato diferente", "O conteúdo foi mantido. Confira se há uma coluna deslocada ou um valor digitado em outro formato."),
    "ausente": ("Informação ausente", "Confira a origem. Um campo sem informação pode deixar o cálculo incompleto. Não presuma que vale zero."),
    "cpf": ("CPF inválido", "Confira o documento na origem. Só recuperamos zeros iniciais quando os dois verificadores conferem."),
    "repetido": ("Identificação repetida", "Pode haver mais de um item ou vínculo para o mesmo código. Confira antes de excluir."),
    "sinal": ("Zero ou negativo", "O valor foi mantido. Confira se é uma devolução, desconto ou cortesia."),
    "outro": ("Outros avisos", "Compare o campo com a origem. Corrija somente se conhecer o valor certo."),
}


def grupo(motivo):
    m = motivo.casefold()
    if "arquivos diferentes" in m:
        return "cruzado"
    if "fora do padrão" in m:
        return "magnitude"
    if "moeda" in m:
        return "moeda"
    if "repetid" in m:
        return "repetido"
    if m.startswith(("valor não reconhecido", "salário inválido")):
        return "valor"
    if "subtotal" in m:
        return "subtotal"
    if "difere do total" in m:
        return "total"
    if "taxa" in m or "juros" in m:
        return "taxa"
    if m.startswith("data "):
        return "data"
    if "cpf" in m:
        return "cpf"
    if m.startswith("zero ou negativo"):
        return "sinal"
    if m.startswith(("campo sem informação", "marcador de erro")):
        return "ausente"
    if m.startswith("formato diferente"):
        return "formato"
    return "outro"


def numero(n):
    return f"{n:,}".replace(",", ".")


@dataclass
class Revisao:
    total: int
    linhas: set
    contagem: Counter
    exemplos: dict
    indice: object = None

    @property
    def titulo(self):
        n = len(self.linhas)
        if not n:
            return "Nenhum alerta nas regras aplicadas."
        return f"Confira {numero(n)} de {numero(self.total)} " + ("linha" if self.total == 1 else "linhas")

    @property
    def resumo(self):
        return "  ·  ".join(f"{ORIENTACOES[g][0]} ({numero(n)})"
                            for g, n in self.contagem.most_common(3))

    def explicar(self, origens):
        if not self.linhas:
            return self.titulo
        partes = [self.titulo + ". Os resultados podem divergir dos registros originais."]
        for g, n in self.contagem.most_common(3):
            indice, campo = self.exemplos[g]
            linha = origens.get(indice, {}).get("linha", indice + 2)
            nome, dica = ORIENTACOES[g]
            partes.append(f"{nome} ({numero(n)})  ·  {campo}  ·  linha {linha}\n{dica}")
        return "\n\n".join(partes)


class IndiceAvisos:
    """Uma única passagem. A central consulta páginas por fatias das listas."""
    def __init__(self):
        self.todos = []
        self.grupos = defaultdict(list)
        self.linhas = {None: 0}
        self._vistos = defaultdict(set)

    def incluir(self, i, coluna, motivo, g):
        registro = (i, coluna, motivo, g)
        self.todos.append(registro)
        self.grupos[g].append(registro)
        self._vistos[g].add(i)

    def concluir(self, total):
        self.linhas = {g: len(linhas) for g, linhas in self._vistos.items()}
        self.linhas[None] = total
        self._vistos.clear()


def avaliar(motivos, indices, colunas=None, *, indexar=False):
    """Conta cada linha uma vez, mesmo com vários problemas e depois de filtrar."""
    resultado = Revisao(len(indices), set(), Counter(), {})
    if indexar:
        resultado.indice = IndiceAvisos()
    if not motivos or not len(indices):
        return resultado
    campos = None if colunas is None else set(colunas)
    for (i, coluna), mensagens in motivos.items():
        if i not in indices or (campos is not None and coluna not in campos):
            continue
        for motivo in mensagens:
            if motivo == "CPF repetido":
                continue  # Trabalhos salvos em edições anteriores.
            g = grupo(motivo)
            resultado.linhas.add(i)
            resultado.contagem[g] += 1
            resultado.exemplos.setdefault(g, (i, coluna))
            if indexar:
                resultado.indice.incluir(i, coluna, motivo, g)
    if indexar:
        resultado.indice.concluir(len(resultado.linhas))
    return resultado


def orientacoes_excel(problemas):
    """Só inclui instruções que se aplicam a esta limpeza, sem copiar dados pessoais."""
    contagem = Counter(grupo(str(p["problema"])) for p in problemas)
    for g, n in contagem.most_common():
        titulo, dica = ORIENTACOES[g]
        yield (f"{titulo} ({numero(n)})", dica)
