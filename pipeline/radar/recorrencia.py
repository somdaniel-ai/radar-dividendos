"""Pagamentos que se repetem (ou não): dividendos especiais e empresas que (re)começam a pagar.

Um dividendo especial pago uma só vez não deve ser anualizado como se fosse voltar a acontecer
(ex.: 8,13 USD da Indivior/Supernus, ligado a uma fusão). A repetição conta TODOS os pagamentos
(normais e extraordinários: interessa saber se a empresa paga alguma coisa todos os anos) e mede-se
até ao último pagamento; o atraso desde o último pagamento é tratado à parte ("atrasado").

Estados:
- recorrente: ≥ 3 pagamentos nos 24 meses até ao último, ou o anterior até 18 meses antes;
- com_falhas: falhou um ano (intervalo até 26 meses) mas pagava em ≥ 3 anos dos 5 anteriores
  (pode ser um ano que falta no Yahoo): mantém o yield, com aviso;
- historico_insuficiente: os dados do Yahoo começam há menos de 24 meses. Com 1 só pagamento,
  não se anualiza; com ≥ 2 de ritmo e valores coerentes, mantém o yield com os pontos limitados;
- nao_recorrente: o resto. Não se anualiza (yield 0, sem pontos de rendimento) e mostra-se o
  valor recebido. "Pagamento único até agora" quando (re)começou a pagar.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

DIAS_MES = 30.44


def _meses(a: pd.Timestamp, b: pd.Timestamp) -> float:
    return (b - a).days / DIAS_MES


def _fmt(d) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


def _num(v: float) -> str:
    return f"{v:.4g}".replace(".", ",")


def avaliar(pagamentos: pd.Series, dados_desde: dt.date | None, hoje: dt.date, r: dict) -> dict:
    """`pagamentos` = todos os pagamentos (data → valor), incluindo extraordinários.
    Devolve {estado, motivo, anualizar (bool), limite_rendimento (None ou 0–100), texto, anos_pausa,
    ultimos: [[data, valor], …] (até 2, para encontrar o mesmo pagamento noutra ação)}."""
    p = pagamentos[pagamentos > 0].sort_index() if pagamentos is not None else pd.Series(dtype=float)
    base = {"estado": "recorrente", "motivo": None, "anualizar": True, "limite_rendimento": None, "texto": None,
            "anos_pausa": None, "ultimos": [[d.date().isoformat(), round(float(v), 6)] for d, v in p.iloc[-2:].items()]}
    if not r.get("ativa", True) or len(p) == 0:
        return base
    datas = list(p.index)
    ult = datas[-1]
    ant = datas[-2] if len(datas) > 1 else None
    if sum(1 for d in datas if _meses(d, ult) <= 24) >= r["min_pagamentos_24m"]:
        return base
    inicio = min([x for x in (dados_desde, datas[0].date()) if x is not None])
    curto = _meses(pd.Timestamp(inicio), pd.Timestamp(hoje)) < r["meses_historico_minimo"]
    # com 1 ou 2 pagamentos e dados curtos, a repetição ainda não está comprovada (ver abaixo)
    if not curto and ant is not None and _meses(ant, ult) <= r["meses_intervalo_recorrente"]:
        return base
    anos_antes = {d.year for d in datas[:-1] if _meses(d, ult) <= 60}
    if ant is not None and _meses(ant, ult) <= r["meses_intervalo_com_falhas"] and len(anos_antes) >= r["anos_com_pagamento_antes"]:
        return {**base, "estado": "com_falhas", "motivo": "falhou_um_ano",
                "texto": (f"Pagamentos com uma falha: nada entre {_fmt(ant)} e {_fmt(ult)} "
                          "(pode ser um ano que falta nos dados do Yahoo).")}

    recebido = f"{_num(float(p.iloc[-1]))} em {_fmt(ult)}"
    if curto:
        texto_ins = f"Histórico insuficiente: o Yahoo só tem dados desde {_fmt(inicio)}."
        if len(p) >= 2:
            iv = [_meses(a, b) for a, b in zip(datas[:-1], datas[1:])]
            med = float(p.median())
            # ritmo: intervalos parecidos e nenhum maior do que o de uma pagadora anual (18 meses)
            ritmo_ok = (min(iv) > 0 and max(iv) / min(iv) <= r["coerencia_ritmo"]
                        and max(iv) <= r["meses_intervalo_recorrente"])
            valores_ok = med > 0 and max(abs(float(v) / med - 1) for v in p) <= r["coerencia_valores"]
            if ritmo_ok and valores_ok:
                return {**base, "estado": "historico_insuficiente", "motivo": "coerente",
                        "limite_rendimento": r["limite_rendimento_historico_curto"],
                        "texto": texto_ins + f" Os {len(p)} pagamentos têm ritmo e valores coerentes: "
                                             "o yield conta, com os pontos de rendimento limitados."}
        return {**base, "estado": "historico_insuficiente", "motivo": "um_pagamento" if len(p) == 1 else "incoerente",
                "anualizar": False,
                "texto": texto_ins + f" Recebido {recebido}; não é anualizado nem dá pontos de rendimento."}

    if ant is None or _meses(ant, ult) > r["meses_intervalo_com_falhas"]:
        pausa = None if ant is None else round(_meses(ant, ult) / 12)
        texto = (f"Pagamento único até agora ({recebido}); volta a contar quando houver um segundo."
                 if ant is None else
                 f"Recomeçou a pagar após {pausa} anos ({recebido}): pagamento único até agora; "
                 "volta a contar quando houver um segundo.")
        return {**base, "estado": "nao_recorrente", "motivo": "unico" if ant is None else "recomecou",
                "anualizar": False, "anos_pausa": pausa, "texto": texto}
    return {**base, "estado": "nao_recorrente", "motivo": "irregular", "anualizar": False,
            "texto": f"Pagamentos sem ritmo regular (último: {recebido}): não é anualizado nem dá pontos de rendimento."}


def marcar_repetidos(resumos: list[dict], peso_rendimento: float) -> int:
    """O mesmo pagamento (data e valor) em ações diferentes que já não são recorrentes ou têm
    histórico insuficiente (ex.: SUPN e INDV, 8,13 USD a 03/11/2026, por causa de uma fusão).
    Só se compara entre estas: valores iguais no mesmo dia são comuns em pagadoras regulares.
    Se numa o pagamento não é anualizado (especial), aplica-se o mesmo à outra. Devolve quantas."""
    por: dict[tuple, list[dict]] = {}
    for r in resumos:
        rec = r.get("recorrencia") or {}
        if rec.get("estado") not in ("nao_recorrente", "historico_insuficiente"):
            continue
        for d, v in rec.get("ultimos", []):
            por.setdefault((d, v), []).append(r)
    n = 0
    for (d, v), grupo in por.items():
        tickers = {r["ticker"] for r in grupo}
        if len(tickers) < 2 or all(r["recorrencia"]["anualizar"] for r in grupo):
            continue
        for r in grupo:
            outras = sorted(tickers - {r["ticker"]})
            rec = r["recorrencia"]
            rec["repetido_em"] = outras
            r["avisos"] = [a for a in r.get("avisos", []) if a.get("codigo") != "pagamento_repetido"]
            r["avisos"].append({"codigo": "pagamento_repetido", "texto": (
                f"O mesmo pagamento ({_num(v)} em {_fmt(d)}) aparece em {', '.join(outras)}: "
                "provavelmente uma operação entre empresas (ex.: fusão); tratado como especial.")})
            if rec["anualizar"]:  # histórico curto mas coerente: deixa de dar pontos de rendimento
                rec.update(anualizar=False, limite_rendimento=0, motivo="repetido")
                pont = r.get("pontuacao") or {}
                if pont.get("rendimento"):
                    pont["total"] = round(pont["total"] - peso_rendimento * pont["rendimento"], 1)
                    pont["rendimento"] = 0
            n += 1
    return n
