"""Reconhecimento por cabeçalhos. A pessoa pode trocar o modelo na prévia."""
import re
import unicodedata

from scripts.moedas import cabecalho

LUCRO = ("lucro líquido", "lucro", "lucro bruto", "resultado líquido", "ganho líquido")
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


# Os nomes originais continuam na planilha. Estes equivalentes só guiam a análise.
EQUIVALENTES = {
    "transaction id": "id venda", "order id": "id pedido", "sale id": "id venda",
    "id pedido": "id pedido", "data pedido": "data do pedido", "data venda": "data da venda",
    "transaction date": "data da venda", "order date": "data do pedido", "sale date": "data da venda",
    "signup date": "data de cadastro", "opened": "data de abertura",
    "customer id": "id cliente", "customer name": "nome do cliente", "product id": "codigo do produto",
    "unit price": "preco unitario", "price per unit": "preco unitario", "price": "preco",
    "amount": "valor", "order amount": "total", "total amount": "total", "total spent": "total",
    "total price": "total", "sales amount": "total", "quantity": "quantidade", "qty": "quantidade",
    "units sold": "quantidade", "product": "produto", "product name": "produto",
    "seller": "vendedor", "salesperson": "vendedor", "category": "categoria", "city": "cidade",
    "region": "regiao", "payment method": "pagamento", "forma pagamento": "pagamento",
    "supplier": "fornecedor", "supplier name": "fornecedor", "purchase date": "data da compra",
    "cash price": "preco a vista", "installments": "parcelas", "installment amount": "valor da parcela",
    "previous price": "preco anterior", "current price": "preco atual", "unit cost": "custo unitario",
    "principal amount": "capital", "interest rate": "taxa de juros", "interest rate (%)": "taxa de juros (%)",
    "periods": "periodos", "interest type": "regime", "interest": "juros", "balance": "saldo",
    "credit": "credito", "debit": "debito", "income": "entradas", "expenses": "despesas",
    "stock": "estoque", "stock level": "estoque atual", "minimum stock": "estoque minimo",
    "warehouse": "deposito", "hire date": "data de admissao", "employee id": "matricula",
    "department": "departamento", "salary": "salario", "job title": "cargo",
    "monthly salary": "salario mensal", "base salary": "salario base", "gross salary": "salario bruto",
    "net salary": "salario liquido", "net pay": "salario liquido", "gross pay": "salario bruto",
    "annual salary": "salario anual", "monthly income": "renda mensal", "bonus amount": "bonus",
    "salary amount": "salario", "salary currency": "moeda", "moeda do salario": "moeda",
    "student id": "id aluno", "class": "turma", "final grade": "nota final", "course": "curso",
    "opportunity id": "id oportunidade", "stage": "etapa", "opportunity value": "valor da proposta",
    "expected delivery": "entrega prevista", "actual delivery": "entrega realizada",
    "shipping date": "data de envio", "carrier": "transportadora", "freight": "frete",
    "profit": "lucro", "net profit": "lucro liquido", "gross profit": "lucro bruto",
    "net income": "lucro liquido", "revenue": "faturamento", "sales": "faturamento",
    "profit date": "data", "datum": "data", "fecha": "data", "date de vente": "data da venda",
    "currency": "moeda", "currency code": "moeda", "country": "pais", "date": "data",
}


def significado(nome):
    # Reconhece OrderAmount, order_amount e order_amount_raw sem usar trechos de qualquer texto.
    nome = cabecalho(nome)[0]
    token = chave(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(nome))).removesuffix(" raw")
    return EQUIVALENTES.get(token, token)


def detectar(colunas):
    """Prioriza a operação sobre dados auxiliares, como o CPF do cliente de uma venda."""
    nomes = {chave(c) for c in colunas} | {significado(c) for c in colunas}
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
    if (tem(*ENTRADAS) and tem(*SAIDAS)) or (tem(*NATUREZA) and tem("valor", "total")):
        return "Financeiro"
    if tem("order amount", "transaction id") or (tem("id cliente") and tem("total")) or tem(*PEDIDO, "data da venda", "data do pedido", "faturamento", "valor da venda") or (
            tem("produto", "item", "vendedor", "canal de vendas") and
            tem(*TOTAL, *QUANTIDADE, "valor unitário", "preço unitário", "preço")):
        return "Vendas"
    if tem(*LUCRO) or tem(*ENTRADAS, *SAIDAS, "saldo") or (tem(*TAXA) and tem(*PRAZO, *REGIME, "valor")):
        return "Financeiro"
    if (tem("CPF", "documento", "CPF cliente", "CPF do cliente", "matrícula", *SETOR, *ADMISSAO, "cargo")
            and tem("nome", "nome completo", "id pessoa", "data de cadastro", "cliente", "colaborador",
                    "funcionário", "matrícula", "cargo", "status", "situação", "cidade", "email")
            and len(nomes) > 1):
        return "Pessoas"
    return "Genérico"
