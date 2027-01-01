"""Integração local v1. Nenhuma janela, rede ou gravação no histórico pela API."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import os
import re
import sys
import tempfile

import pandas as pd
from scripts import motor, leitura

VERSAO = 1
FORMATOS = {"texto", "centavos", "aaaammdd", "ddmmaaaa"}
EXEMPLO = {
    "versao": 1, "codificacao": "cp1252",
    "campos": [
        {"nome": "Agência", "largura": 4},
        {"nome": "Conta", "largura": 8},
        {"nome": "Data", "largura": 8, "formato": "aaaammdd"},
        {"nome": "Valor", "largura": 12, "formato": "centavos"},
        {"nome": "Categoria", "largura": 10},
    ],
    "chave": ["Agência", "Conta", "Data"],
    "linhas_esperadas": 2,
    "totais_centavos": {"Valor": 123455}
}


class ErroIntegracao(ValueError):
    """Mensagem controlada. Nunca inclui os registros do usuário."""


def _exigir(teste, mensagem):
    if not teste:
        raise ErroIntegracao(mensagem)


def _unico(pares):
    objeto = {}
    for k, v in pares:
        _exigir(k not in objeto, "O arquivo de configuração tem chaves repetidas.")
        objeto[k] = v
    return objeto


def ler_layout(arquivo):
    if arquivo is None:
        return {"versao": VERSAO}
    try:
        with Path(arquivo).open("rb") as f:
            dados = f.read(262145)
        _exigir(len(dados) <= 262144, "O layout ultrapassou 256 KB.")
        return json.loads(dados.decode("utf-8-sig"), object_pairs_hook=_unico)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        raise ErroIntegracao("Use um layout JSON válido em UTF-8.") from None


def _nome(s):
    return isinstance(s, str) and 0 < len(s) <= 255 and s.isprintable() and s == s.strip()


def _validar(config):
    opcoes = {"versao", "campos", "codificacao", "aba", "separador", "renomear", "obrigatorias",
              "chave", "linhas_esperadas", "totais_centavos", "tipos", "regras"}
    _exigir(isinstance(config, dict) and type(config.get("versao")) is int and
            config["versao"] == VERSAO, "Use a versão 1 do layout.")
    _exigir(not set(config) - opcoes, "Existe uma opção desconhecida no layout.")
    for k in ("renomear", "totais_centavos", "tipos", "regras"):
        _exigir(isinstance(config.get(k, {}), dict), f"Confira o objeto {k}.")
    for k in ("obrigatorias", "chave"):
        lista = config.get(k, [])
        _exigir(isinstance(lista, list) and all(_nome(n) for n in lista) and
                len(lista) == len(set(lista)), f"Confira a lista {k}.")
    if "linhas_esperadas" in config:
        _exigir(type(config["linhas_esperadas"]) is int and config["linhas_esperadas"] >= 0,
                "A quantidade esperada precisa ser um inteiro não negativo.")
    _exigir(all(_nome(k) and _nome(v) for k,v in config.get("renomear",{}).items()),
            "Confira os nomes de origem e destino.")
    if "campos" not in config:
        _exigir("codificacao" not in config and "totais_centavos" not in config,
                "Codificação e totais de controle exigem um layout de largura fixa.")
        _exigir("aba" not in config or _nome(config["aba"]), "Informe o nome da aba ou tabela.")
        _exigir(config.get("separador") in (None, ";", ",", "\t", "|"), "Separador inválido.")
        return
    _exigir(not {"aba", "separador"} & set(config), "Largura fixa não usa aba ou separador.")
    _exigir(config.get("codificacao","cp1252") in ("cp1252", "latin-1", "ascii", "utf-8"),
            "Escolha cp1252, latin-1, ascii ou utf-8.")
    campos = config["campos"]
    _exigir(isinstance(campos, list) and 1 <= len(campos) <= 1024, "Defina entre 1 e 1.024 campos.")
    nomes = set()
    for i, campo in enumerate(campos, 1):
        _exigir(isinstance(campo, dict) and not set(campo) - {"nome", "largura", "formato"} and
                _nome(campo.get("nome")) and campo["nome"] not in nomes and
                type(campo.get("largura")) is int and 1 <= campo["largura"] <= 32767 and
                campo.get("formato", "texto") in tuple(FORMATOS), f"Confira o campo {i} do layout.")
        nomes.add(campo["nome"])
        if campo.get("formato") in ("aaaammdd","ddmmaaaa"):
            _exigir(campo["largura"] == 8, f"A data do campo {i} deve ocupar 8 bytes.")
        if campo.get("formato") == "centavos":
            _exigir(campo["largura"] <= 24, "Use até 24 posições em centavos.")


def _fixo(arquivo, cfg):
    """As posições são contadas em bytes, antes de decodificar cada campo."""
    tamanho = sum(c["largura"] for c in cfg["campos"])
    _exigir(tamanho <= 1048576, "Cada registro deve ter até 1 MB.")
    linhas = []
    encoding = cfg.get("codificacao","cp1252")
    with arquivo.open("rb") as f:
        while True:
            bruta = f.readline(tamanho + 3)
            if not bruta:
                break
            n = len(linhas)+1
            bruta = bruta.removesuffix(b"\n").removesuffix(b"\r")
            _exigir(len(bruta) == tamanho, f"Linha {n} fora do tamanho previsto de {tamanho} bytes.")
            inicio, linha = 0, {}
            for j, c in enumerate(cfg["campos"], 1):
                fim = inicio + c["largura"]
                try:
                    valor = bruta[inicio:fim].decode(encoding).rstrip(" ")
                    if not valor.isprintable() and valor:
                        raise ValueError()
                    tipo = c.get("formato")
                    if tipo == "centavos":
                        if not re.fullmatch(r"[+-]?[0-9]+", valor):
                            raise ValueError()
                        v = int(valor)
                        sinal = "-" if v < 0 else ""
                        valor = f"{sinal}{abs(v)//100}.{abs(v)%100:02d}"
                    elif tipo in ("aaaammdd", "ddmmaaaa"):
                        if not re.fullmatch(r"[0-9]{8}", valor):
                            raise ValueError()
                        data = datetime.strptime(valor, "%Y%m%d" if tipo == "aaaammdd" else "%d%m%Y")
                        valor = data.strftime("%d/%m/%Y")
                except (ValueError, UnicodeError):
                    raise ErroIntegracao(f"Linha {n}, campo {j} inválido. Confira formato e codificação.") from None
                linha[c["nome"]] = valor
                inicio = fim
            linhas.append(linha)
    _exigir(linhas, "O arquivo de registros está vazio.")
    return pd.DataFrame(linhas)


def _controles(df, cfg):
    from scripts.perfis import TIPOS, REGRAS
    tipos, regras = cfg.get("tipos", {}), cfg.get("regras", {})
    _exigir(all(k in df and isinstance(v,str) and v in TIPOS for k,v in tipos.items()), "Revise os tipos de coluna.")
    _exigir(all(k in REGRAS and type(v) is bool for k,v in regras.items()), "Revise as regras de limpeza.")
    if regras:
        _exigir(tipos, "Mapeie os tipos das colunas antes de ativar regras.")
    for nome in set(cfg.get("obrigatorias",[])+cfg.get("chave",[])):
        _exigir(nome in df and not df[nome].map(motor.valor_vazio).any(),
                "Coluna obrigatória ausente ou com campo vazio.")
    chave = cfg.get("chave",[])
    if chave:
        _exigir(not df[chave].astype("string").apply(lambda s:s.str.strip()).duplicated().any(),
                "Chave repetida. Nenhum registro foi descartado.")
    if "linhas_esperadas" in cfg:
        _exigir(len(df)==cfg["linhas_esperadas"], "Contagem de registros diferente da esperada.")
    totais = {}
    if "campos" in cfg:
        for c in cfg["campos"]:
            k = cfg.get("renomear",{}).get(c["nome"], c["nome"])
            if c.get("formato") == "centavos":
                _exigir(tipos.get(k, "Texto") == "Texto", "Os centavos já são convertidos pelo layout. Mantenha como Texto para preservar a precisão.")
                totais[k] = sum(int(v.replace(".","")) for v in df[k])
        _exigir(not any(regras.get(k) for k in ("remover_duplicadas","remover_vazias","revisar_rh")),
                "Remoção de registros e revisão de RH estão desativadas na leitura de largura fixa.")
    for nome, total in cfg.get("totais_centavos",{}).items():
        _exigir(type(total) is int and nome in totais and totais[nome] == total,
                "O total de controle em centavos não confere. Revise o arquivo e o layout.")
    return totais


def importar(origem, layout=None):
    """Lê somente arquivo local ou DataFrame. Configurações nunca executam código."""
    cfg = {"versao":VERSAO} if layout is None else layout
    _validar(cfg)
    try:
        if isinstance(origem,pd.DataFrame):
            _exigir(not set(cfg) & {"campos","aba","separador"}, "Para DataFrame, passe as colunas já separadas.")
            dados = origem.copy(deep=True)
        else:
            arquivo = Path(origem)
            _exigir(arquivo.is_file() and not arquivo.is_symlink(), "Selecione um arquivo local existente.")
            if "campos" in cfg:
                dados = _fixo(arquivo, cfg)
            else:
                if "separador" in cfg:
                    _exigir(arquivo.suffix.lower() in leitura.TEXTOS,"Use separador apenas em texto delimitado.")
                if "aba" in cfg:
                    _exigir(arquivo.suffix.lower() not in leitura.TEXTOS,"Um texto delimitado não possui abas.")
                dados, _ = leitura.ler_arquivo(arquivo, cfg.get("aba",""), separador=cfg.get("separador"))
        mapa = cfg.get("renomear",{})
        _exigir(set(mapa).issubset(dados.columns), "Coluna a renomear não encontrada.")
        dados = dados.rename(columns=mapa).reset_index(drop=True)
        _exigir(dados.columns.is_unique and len(dados.columns)>0 and all(_nome(c) for c in dados),
                "Use colunas com nomes de texto exclusivos.")
        return dados, _controles(dados,cfg)
    except ErroIntegracao:
        raise
    except Exception:
        raise ErroIntegracao("Não consegui ler a tabela. Confira tipo, aba, cabeçalhos e permissões.") from None


def processar(origem, layout=None, *, somente_validar=False):
    """API pública. Retorna estrutura JSON v1, sem salvar arquivos ou consultar a rede."""
    dados, totais = importar(origem, layout)
    cfg = layout or {}
    alertas = []
    final = dados
    if cfg.get("regras"):
        tipos = cfg["tipos"]
        try:
            r = motor.limpar(dados, tipos, list(tipos), cfg["regras"])
            final = r.dados
            _controles(final, cfg)
            for (i,c), motivos in r.motivos.items():
                alertas.append({"registro":int(i)+1, "coluna":c, "motivos":motivos})
        except ErroIntegracao:
            raise
        except Exception:
            raise ErroIntegracao("A limpeza não pôde ser concluída. Confira as regras e os tipos.") from None
    resposta = {"versao":VERSAO, "status":"revisar" if alertas else "ok",
                "entrada":len(dados), "saida":len(final), "colunas":list(final),
                "totais_centavos":totais, "alertas":alertas}
    if not somente_validar:
        # Os campos monetários de largura fixa já são strings decimais exatas.
        resposta["registros"] = json.loads(final.to_json(orient="records",date_format="iso",
                                                         force_ascii=False, double_precision=15))
    return resposta


def exemplo(destino):
    pasta = Path(destino)
    pasta.mkdir(exist_ok=False, parents=True)
    cfg = pasta / "layout.json"
    arquivo = pasta / "movimentos.txt"
    cfg.write_text(json.dumps(EXEMPLO, ensure_ascii=False, indent=2), encoding="utf-8")
    arquivo.write_bytes(("0001"+"00000007"+"20260105"+"000000123456"+"Crédito   \r\n"+
                         "0002"+"00000008"+"20260106"+"-00000000001"+"Débito    \r\n").encode("cp1252"))
    return arquivo, cfg


def _salvar_json(caminho, resposta):
    alvo = Path(caminho)
    _exigir(alvo.suffix.lower() == ".json", "A saída deve ter extensão .json.")
    with tempfile.TemporaryDirectory(dir=alvo.parent) as temp:
        novo = Path(temp)/"retorno.json"
        novo.write_text(json.dumps(resposta,ensure_ascii=False, allow_nan=False),encoding="utf8")
        # No Windows, rename falha se o destino já existe. Nunca sobrescreva uma entrada.
        if os.name=="nt":
            novo.rename(alvo)
        else:
            os.link(novo,alvo)


def executar(args):
    """O executável gráfico devolve o código de saída ao processo chamador."""
    import argparse
    parser = argparse.ArgumentParser(description="Integração local com retorno JSON v1.", allow_abbrev=False)
    parser.add_argument("--integrar", required=True)
    parser.add_argument("--layout")
    parser.add_argument("--saida", required=True)
    parser.add_argument("--somente-validar",action="store_true")
    try:
        op = parser.parse_args(args)
    except SystemExit as fim:
        return int(fim.code)
    try:
        cfg = ler_layout(op.layout)
        _exigir(isinstance(cfg,dict), "O layout deve ser um objeto JSON.")
        resposta = processar(op.integrar,cfg,somente_validar=op.somente_validar)
        codigo = 3 if resposta["alertas"] else 0
    except ErroIntegracao as erro:
        resposta, codigo = {"versao":1,"status":"erro","mensagem":str(erro)}, 2
    except Exception:
        resposta, codigo = {"versao":1,"status":"erro","mensagem":"Falha ao ler os dados ou o layout."}, 2
    try:
        _salvar_json(op.saida,resposta)
    except (OSError, ValueError):
        return 4
    return codigo


def abrir(app):
    """Importação assistida de uma tabela legada na mesma prévia do app."""
    from tkinter import filedialog, messagebox
    from scripts import diario as d, sql_local, versao, visual as ui
    j, area = d.janela(app, "Integração com outros sistemas",
        "Use um layout JSON v1 para interpretar os campos do arquivo. O exemplo usa largura fixa em bytes, "
        "contas fictícias e centavos. Não é um padrão bancário oficial.")
    d.frase(area, "1   /   Conheça o formato", ui.CIANO, True)
    d.frase(area, "O exemplo contém duas linhas. O total de controle é 123.455 centavos, equivalente a R$ 1.234,55.")
    def gerar():
        pai = filedialog.askdirectory(parent=j,title="Pasta para o exemplo fictício")
        if pai:
            try:
                pasta = Path(pai)/("Exemplo_integracao_"+datetime.now().strftime("%Y%m%d_%H%M%S"))
                exemplo(pasta)
                messagebox.showinfo("Exemplo criado",f"Selecione movimentos.txt e layout.json em\n{pasta}",parent=j)
            except OSError:
                messagebox.showwarning("Exemplo","Não consegui criar o exemplo nessa pasta.",parent=j)
    d.botao(d.linha(area),"Gerar exemplo fictício",gerar)
    d.frase(area, "2   /   Abrir para conferir", ui.CIANO, True)
    d.frase(area, "O app valida a estrutura e os totais antes de importar. A limpeza na janela usa as caixas "
            "marcadas na tela. A importação segue o modo de histórico selecionado em F8.")
    def escolher():
        if app.dados is not None and not messagebox.askokcancel("Trocar a prévia?", "A prévia atual será substituída.",
                                                              parent=j,default="cancel"):
            return
        arquivo = filedialog.askopenfilename(parent=j,title="Escolha o arquivo de dados")
        if not arquivo:
            return
        layout = filedialog.askopenfilename(parent=j,title="Escolha o layout",filetypes=[("Layout JSON","*.json")])
        if not layout:
            return
        try:
            cfg = ler_layout(layout)
            _exigir(isinstance(cfg,dict),"O layout deve ser um objeto JSON.")
            df, totais = ui.processar(app, "Conferindo a integração", lambda: importar(arquivo,cfg))
            _exigir(not df.empty, "A tabela está vazia.")
            if any(abs(int(v.replace(".",""))) > 999999999999999 for k in totais for v in df[k]):
                raise ErroIntegracao("Valor acima da precisão do Excel. Use a integração JSON em centavos.")
        except (ErroIntegracao, OSError) as erro:
            return messagebox.showwarning("Confira o layout",str(erro),parent=j)
        df.attrs["tabela"] = "Layout v1"
        j.destroy()
        sql_local.carregar(app, df, Path(arquivo).name)
        app.arquivos = [str(arquivo)]
        app.legenda_abas.configure(text="Integração")
        app.mensagem.set("Layout v1 conferido. Confira os tipos antes de limpar. A origem permanece intacta.")
    d.botao(d.linha(area),"Selecionar dados e layout",escolher,True)
    d.frase(area,"3   /   Chamar sem janela", ui.CIANO, True)
    d.frase(area,'O sistema chamador deve aguardar o processo e ler o código de saída e o JSON. '
            'Os arquivos de saída são legíveis. Use uma pasta de acesso restrito.')
    d.frase(area,f'"{versao.PRODUTO}.exe" --integrar movimentos.txt --layout layout.json --saida resultado.json')
    return j


if __name__=="__main__":
    sys.exit(executar(sys.argv[1:]))
