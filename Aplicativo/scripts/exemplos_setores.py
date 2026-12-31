"""Cada exemplo é criado localmente com dados fictícios."""
import pandas as pd

def estoque():
    return pd.DataFrame({
        "Data do inventário": ["01/03/2025"]*6,
        "Produto": ["Cabo USB", "Base", "Teclado", "Mouse", "Fone", "Monitor"],
        "Categoria": ["Acessórios", "Acessórios", "Periféricos", "Periféricos", "Áudio", "Vídeo"],
        "Depósito": ["Norte", "Sul", "Norte", "Centro", "Sul", "Centro"],
        "Estoque atual": [20, 0, 4, 18, 8, 5], "Estoque mínimo": [8, 3, 5, 10, 8, 2],
        "Custo unitário": [10, 50, 80, 40, 60, 700],
    })

def rh():
    return pd.DataFrame({
        "Matrícula": ["A01", "A02", "A03", "A04", "A05", "A06"],
        "Departamento": ["Vendas", "Operações", "Operações", "Vendas", "Suporte", "Suporte"],
        "Cargo": ["Consultor", "Analista", "Assistente", "Gerente", "Analista", "Assistente"],
        "Situação": ["Ativo", "Ativa", "Desligado", "Ativo", "Ativa", "Afastada"],
        "Admissão": ["10/01/2024", "18/02/2024", "05/02/2024", "13/03/2024", "10/04/2024", "03/05/2024"],
        "Salário": [4000, 5000, 3000, 9000, 5000, 4000],
    })

def comercial():
    return pd.DataFrame({
        "ID oportunidade": ["OP01", "OP02", "OP03", "OP04", "OP05", "OP06"],
        "Data de abertura": ["10/01/2025", "15/01/2025", "10/02/2025", "13/03/2025", "08/03/2025", "10/04/2025"],
        "Etapa": ["Ganha", "Em negociação", "Perdida", "Ganha", "Proposta", "Prospecção"],
        "Vendedor": ["Clara", "Lia", "Caio", "Caio", "Clara", "Lia"],
        "Canal": ["Loja", "Indicação", "Site", "Site", "Loja", "Indicação"],
        "Valor da proposta": [2500, 1200, 3000, 4500, 1800, 900],
    })

def educacao():
    return pd.DataFrame({
        "ID aluno": ["E01", "E02", "E03", "E04", "E05", "E06"],
        "Turma": ["A", "A", "A", "B", "B", "C"],
        "Disciplina": ["História", "História", "Química", "Química", "Matemática", "Matemática"],
        "Nota final": [9, 8, 4, 10, 7, 7],
        "Resultado": ["Aprovada", "Aprovado", "Reprovado", "Aprovado", "Aprovada", "Em análise"],
        "Data da avaliação": ["02/04/2025", "02/04/2025", "15/05/2025", "16/05/2025", "01/06/2025", "04/06/2025"],
    })

def logistica():
    return pd.DataFrame({
        "ID remessa": ["L01", "L02", "L03", "L04", "L05", "L06"],
        "Transportadora": ["Via Sul", "Via Sul", "Rota", "Rota", "Oeste", "Oeste"],
        "Destino": ["Recife", "São Paulo", "Recife", "Campinas", "Curitiba", "Campinas"],
        "Data de envio": ["01/03/2025", "03/03/2025", "02/04/2025", "05/04/2025", "05/04/2025", "01/05/2025"],
        "Entrega prevista": ["05/03/2025", "08/03/2025", "06/04/2025", "09/04/2025", "11/04/2025", "06/05/2025"],
        "Entrega realizada": ["05/03/2025", "06/03/2025", "08/04/2025", "07/04/2025", "12/04/2025", ""],
        "Frete": [45, 60, 80, 55, 100, 60],
    })

EXEMPLOS = {"Estoque": estoque, "Recursos Humanos": rh, "Comercial": comercial,
            "Educação": educacao, "Logística": logistica}
