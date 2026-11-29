"""Qualidade do preço: confirma a cotação do Yahoo com o último fecho do histórico.

O Yahoo às vezes devolve em `regularMarketPrice` uma cotação parada há anos (ex.: linhas da
Bolsa de Londres com cotação de 2022), ou não devolve cotação nenhuma. O histórico diário
(fechos) é mais fiável, por isso:

- cotação mais antiga do que o último fecho (ou sem cotação) → usa-se o último fecho;
- cotação recente mas muito diferente do fecho:
    - fator 100 (GBp/GBP) → usa-se o fecho (é o que bate com o histórico e os extremos);
    - outro caso → "preço duvidoso": conta o preço MAIS ALTO dos dois (yield mais baixo),
      para a ação não subir no ranking à custa de um erro.

A verificação "preço desatualizado" (nem cotação nem fecho recentes) compara com as outras
ações da mesma bolsa e é feita em `gerar.py` (precisa de todas as ações da execução).
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

ESTADOS_COM_NOTA = ("cotacao_antiga", "sem_cotacao", "corrigido_moeda", "duvidoso")


def _data(x) -> dt.date | None:
    if x is None or x == "":
        return None
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    try:
        return pd.Timestamp(x).date()
    except (ValueError, TypeError):
        return None


def _fmt(d: dt.date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "?"


def _num(v: float) -> str:
    return f"{v:,.4g}".replace(",", " ").replace(".", ",")


def validar_preco(cotacao: float | None, hora_cotacao, df_precos: pd.DataFrame | None, q: dict) -> dict:
    """Escolhe o preço a usar. Devolve {preco, variacao_dia (None = manter a do Yahoo), estado,
    nota, cotacao, hora_cotacao, fecho, data_fecho}."""
    hora = _data(hora_cotacao)
    fecho = data_fecho = fecho_ant = data_ant = None
    if df_precos is not None and len(df_precos):
        c = df_precos["close"].dropna()
        c = c[c > 0]
        if len(c):
            fecho, data_fecho = float(c.iloc[-1]), c.index[-1].date()
            if len(c) > 1:
                fecho_ant, data_ant = float(c.iloc[-2]), c.index[-2].date()
    var_fecho = (fecho / fecho_ant - 1) if (fecho and fecho_ant) else None
    out = {"preco": cotacao, "variacao_dia": None, "estado": "ok", "nota": None, "cotacao": cotacao,
           "hora_cotacao": hora.isoformat() if hora else None, "fecho": fecho,
           "data_fecho": data_fecho.isoformat() if data_fecho else None}

    if fecho is None:  # sem histórico: não há como confirmar
        return out
    if cotacao is None or cotacao <= 0:
        out.update(preco=fecho, variacao_dia=var_fecho, estado="sem_cotacao",
                   nota=f"O Yahoo não deu a cotação do momento: usado o último fecho ({_fmt(data_fecho)}).")
        return out
    # sem hora (perfis antigos ou o Yahoo não a deu): não se assume nada, só se comparam valores
    if hora is not None and hora < data_fecho:
        out.update(preco=fecho, variacao_dia=var_fecho, estado="cotacao_antiga")
        if (data_fecho - hora).days > q.get("dias_aviso_cotacao_antiga", 3):
            out["nota"] = (f"A cotação do Yahoo ({_num(cotacao)}) é de {_fmt(hora)}: "
                           f"usado o último fecho ({_num(fecho)}, {_fmt(data_fecho)}).")
        return out

    # com a bolsa aberta (ou logo a seguir ao fecho), a última vela diária é a do próprio dia e tem
    # o mesmo valor da cotação: compara-se com o fecho da SESSÃO ANTERIOR. (Os fechos do Yahoo vêm
    # ajustados aos desdobramentos; um desdobramento recente obriga a recarregar o histórico.)
    usa_ant = bool(hora is not None and hora == data_fecho and fecho_ant)
    ref, data_ref = (fecho_ant, data_ant) if usa_ant else (fecho, data_fecho)
    r = cotacao / ref
    if abs(r - 1) <= q["limite_diferenca_preco"]:
        return out
    tol = q.get("tolerancia_fator", 0.03)
    for fator in (100.0, 0.01):
        if abs(r / fator - 1) <= tol:
            out.update(preco=cotacao / fator if usa_ant else fecho, variacao_dia=None, estado="corrigido_moeda",
                       nota=f"A cotação do Yahoo ({_num(cotacao)}) estava noutra unidade (×{_num(fator)}): corrigida.")
            return out
    desdobramento = next((k for k in (2, 3, 4, 5, 10, 20) if abs(r * k - 1) <= tol or abs(r / k - 1) <= tol), None)
    alto = max(cotacao, ref)
    out.update(preco=alto, variacao_dia=None, estado="duvidoso", fecho=ref, data_fecho=data_ref.isoformat(),
               nota=(f"Preço duvidoso: o Yahoo dá {_num(cotacao)} agora e {_num(ref)} no fecho anterior "
                     f"({_fmt(data_ref)})" + (f", talvez por um desdobramento (×{desdobramento})" if desdobramento else "")
                     + ". Para não subir no ranking por engano, conta o mais alto."))
    return out


def dias_uteis_atraso(data_fecho: str | None, referencia: str | None) -> int | None:
    """Dias úteis (seg-sex) entre o último fecho da ação e o último fecho da sua bolsa."""
    if not data_fecho or not referencia or data_fecho >= referencia:
        return 0 if data_fecho and referencia else None
    return int(np.busday_count(data_fecho, referencia))


def sufixo_bolsa(ticker_yahoo: str) -> str:
    """Bolsa pelo sufixo do símbolo do Yahoo ('' = EUA)."""
    return ticker_yahoo.rsplit(".", 1)[1] if "." in ticker_yahoo else ""


def referencias_por_bolsa(resumos: list[dict], minimo: int) -> dict[str, str]:
    """Último fecho mais comum (moda) das ações de cada bolsa, com pelo menos `minimo` ações.
    Usa-se a moda e não o máximo para uma ação com uma data errada não puxar a referência."""
    por: dict[str, list[str]] = {}
    for r in resumos:
        d = (r.get("preco_qualidade") or {}).get("data_fecho")
        if d:
            por.setdefault(sufixo_bolsa(r.get("ticker_yahoo") or ""), []).append(d)
    out = {}
    for b, datas in por.items():
        if len(datas) >= minimo:
            s = pd.Series(datas)
            out[b] = max(s.mode())  # a mais recente das mais comuns
    return out


def marcar_desatualizados(resumos: list[dict], q: dict) -> dict:
    """Marca 'preço desatualizado' (sai do ranking) e 'parece já não ser negociada'.
    Só compara com as outras ações da mesma bolsa na mesma execução: num feriado ou numa
    falha geral do Yahoo, todas ficam iguais e ninguém é retirado. Devolve contagens."""
    refs = referencias_por_bolsa(resumos, q["min_acoes_mesma_bolsa"])
    cont = {"preco_desatualizado": 0, "nao_negociada": 0}
    for r in resumos:
        pq = r.get("preco_qualidade")
        if not pq:
            continue
        ref = refs.get(sufixo_bolsa(r.get("ticker_yahoo") or ""))
        dias = dias_uteis_atraso(pq.get("data_fecho"), ref)
        pq["dias_uteis_atraso"] = dias
        if dias is None or dias < q["dias_uteis_desatualizado"]:
            continue
        nao_neg = dias >= q["dias_uteis_nao_negociada"]
        pq["estado"] = "nao_negociada" if nao_neg else "desatualizado"
        pq["nota"] = (f"{'Parece já não ser negociada' if nao_neg else 'Preço desatualizado'}: "
                      f"o último fecho é de {_fmt(_data(pq.get('data_fecho')))} "
                      f"({dias} dias úteis antes das outras ações desta bolsa). Fora do ranking.")
        r["fora_do_ranking"] = pq["estado"]
        cont["nao_negociada" if nao_neg else "preco_desatualizado"] += 1
    return cont
