"""Reconhecimento por cabeçalhos. A pessoa pode trocar o modelo na prévia."""
import re
import unicodedata

CAPITAL = ("capital", "principal", "valor inicial", "capital inicial", "valor aplicado", "valor principal")
TAXA = ("taxa", "taxa de juros", "taxa mensal", "taxa anual", "taxa por período",
        "taxa decimal", "taxa (%)", "taxa %", "taxa de juros (%)", "taxa mensal (%)", "taxa anual (%)")
PRAZO = ("períodos", "prazo", "meses", "prazo em meses", "anos", "prazo em anos", "número de períodos")
REGIME = ("regime", "tipo de juros", "regime de juros", "capitalização", "modalidade de juros")
ENTRADAS = ("entrada", "entradas", "receita", "receitas", "crédito", "créditos")
SAIDAS = ("saída", "saídas", "despesa", "despesas", "débito", "débitos")
NATUREZA = ("natureza", "movimento", "tipo de movimento", "tipo de lançamento", "tipo de transação")
TOTAL = ("total", "valor total", "total da venda", "faturamento", "valor da venda", "receita líquida", "valor")
QUANTIDADE = ("Quantidade", "Qtd", "Qtde", "Quant", "Total de itens", "Total de unidades")
PEDIDO = ("ID venda", "ID da venda", "ID pedido", "ID do pedido", "pedido", "número do pedido", "código da venda")
SETOR = ("departamento", "setor", "área", "equipe", "unidade")
ADMISSAO = ("data de admissão", "admissão", "data admissão", "data de contratação")


def chave(texto):
    texto = unicodedata.normalize("NFKD", str(texto).casefold())
    return re.sub(r"[\s_-]+", " ", "".join(c for c in texto if not unicodedata.combining(c))).strip()


def detectar(colunas):
    """Prioriza a operação sobre dados auxiliares, como o CPF do cliente de uma venda."""
    nomes = {chave(c) for c in colunas}
    def tem(*opcoes):
        return any(chave(c) in nomes for c in opcoes)

    if tem("série SGS"):
        return "Genérico"
    if __package__:
        from . import compras
    else:
        import compras
    if __package__:
        from .setores import reconhecer
    else:
        from setores import reconhecer
    especifico = reconhecer(tem)
    if especifico:
        return especifico
    if compras.identificar(tem):
        return "Financeiro"
    if (tem(*CAPITAL, "montante", "juros", "juros pagos", "juros recebidos")
            and tem(*TAXA, *PRAZO, *REGIME, "juros", "montante", "juros pagos", "juros recebidos")):
        return "Financeiro"
    if tem(*PEDIDO, "data da venda", "data do pedido", "faturamento", "valor da venda") or (
            tem("produto", "item", "vendedor", "canal de vendas") and
            tem(*TOTAL, *QUANTIDADE, "valor unitário", "preço unitário", "preço")):
        return "Vendas"
    if tem(*ENTRADAS, *SAIDAS, "saldo") or (tem(*NATUREZA) and tem("valor", "total")) or (
            tem(*TAXA) and tem(*PRAZO, *REGIME, "valor")):
        return "Financeiro"
    if (tem("CPF", "documento", "CPF cliente", "CPF do cliente", "matrícula", *SETOR, *ADMISSAO, "cargo")
            and tem("nome", "nome completo", "id pessoa", "data de cadastro", "cliente", "colaborador",
                    "funcionário", "matrícula", "cargo", "status", "situação", "cidade", "email")
            and len(nomes) > 1):
        return "Pessoas"
    return "Genérico"
