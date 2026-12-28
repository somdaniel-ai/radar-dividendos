"""A versão pessoal das ações em que a conta confirmou um extraordinário.

Os dados públicos (data/) nunca usam as decisões da conta. Para as ações com confirmações, o motor
repete a análise com elas e guarda o resultado no Supabase (migração 0006), onde só a conta o lê.
Os alertas comparam a versão pessoal desta noite com a versão pessoal da noite anterior.

No registo do GitHub, que é público, nunca se escrevem tickers nem quantas ações são.
"""
from __future__ import annotations

import copy
import logging

import requests

from .alertas import _rpc, chave_motor
from .recorrencia import marcar_repetidos

log = logging.getLogger(__name__)
LOTE = 20


def decisoes_por_acao(conta: list[dict] | None) -> dict[str, list[dict]]:
    """{ticker: decisões ordenadas}. A app compara-as com as suas para saber se a versão está em dia."""
    por: dict[str, list[dict]] = {}
    for d in conta or []:
        por.setdefault(d["ticker"], []).append(
            {"data": d["data"], "decisao": d["decisao"], "valor_extra": round(d["valor_extra"], 6)})
    return {t: sorted(v, key=lambda d: d["data"]) for t, v in por.items()}


def com_versao_propria(conta: list[dict] | None, extras: dict, extras_csv: dict) -> set[str]:
    """Ações com uma confirmação na conta, ou em que a conta contraria o extraordinarios.csv."""
    confirmadas = {d["ticker"] for d in conta or [] if d["decisao"] == "confirmar" and d["valor_extra"] > 0}
    return confirmadas | {d["ticker"] for d in conta or [] if (extras.get(d["ticker"]) or {}) != (extras_csv.get(d["ticker"]) or {})}


def completar(privados: dict[str, dict], publicos: dict[str, dict], todos_antes: list[dict], peso_rendimento: float) -> None:
    """Aplica às versões pessoais os passos que comparam ações entre si (preço desatualizado,
    empresa a ser comprada, pagamento repetido). `todos_antes` = resumos públicos ANTES de
    marcar_repetidos. Muda `privados` ({ticker: análise}) no próprio sítio; os públicos não mudam."""
    for t, r in privados.items():
        for k in ("preco_qualidade", "fora_do_ranking", "atualizado_em", "desatualizado"):
            if k in publicos[t]:
                r["resumo"][k] = copy.deepcopy(publicos[t][k])
    if privados:
        marcar_repetidos([privados[a["ticker"]]["resumo"] if a["ticker"] in privados else copy.deepcopy(a)
                          for a in todos_antes], peso_rendimento)


def ler_anteriores(chave: str | None = None, sessao=requests) -> dict[str, dict] | None:
    """{ticker: {"decisoes", "resumo"}} da última vez, ou None (sem chave, sem a migração 0006 ou erro)."""
    chave = chave if chave is not None else chave_motor()
    if not chave:
        return None
    try:
        return {x["ticker"]: {"decisoes": x["decisoes"], "resumo": x["resumo"]}
                for x in _rpc("analises_motor", {"chave": chave}, sessao)}
    except Exception as e:  # noqa: BLE001 — o motor continua; só o tipo do erro
        log.warning("Não foi possível ler as versões pessoais (%s)", type(e).__name__)
        return None


def guardar(privados: dict[str, dict], decisoes: dict[str, list[dict]], manter: set[str], calculado_em: str,
            chave: str | None = None, sessao=requests) -> bool:
    chave = chave if chave is not None else chave_motor()
    if not chave:
        return False
    itens = [{"ticker": t, "decisoes": decisoes[t], "resumo": r["resumo"],
              "historico": r["detalhe"]["historico_dividendos"], "calculado_em": calculado_em}
             for t, r in sorted(privados.items())]
    try:
        for i in range(0, len(itens), LOTE):
            _rpc("registar_analises", {"chave": chave, "itens": itens[i:i + LOTE], "manter": None}, sessao)
        # só depois de tudo guardado é que saem as que já não têm versão própria
        _rpc("registar_analises", {"chave": chave, "itens": [], "manter": sorted(manter)}, sessao)
        log.info("Versões pessoais guardadas na conta")
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("Não foi possível guardar as versões pessoais (%s)", type(e).__name__)
        return False


def para_alertas(novos: dict[str, dict], antigos: dict[str, dict], privados: dict[str, dict],
                 decisoes: dict[str, list[dict]] | None, anteriores: dict[str, dict] | None,
                 com_versao: set[str]) -> tuple[dict, dict, set[str]]:
    """(resumos desta noite, da noite anterior, ações cuja base mudou), do ponto de vista da conta.

    `decisoes` = None quando não foi possível ler a conta: usa-se a última versão pessoal nos dois
    lados. "Base mudou" = as decisões mudaram ou não há versão pessoal anterior com que comparar."""
    novos, antigos, mudou = dict(novos), dict(antigos), set()
    ant = anteriores or {}
    for t in (set(ant) if decisoes is None else com_versao):
        a = ant.get(t)
        mesma = a is not None and (decisoes is None or a["decisoes"] == decisoes.get(t))
        if t in privados:
            novos[t] = privados[t]["resumo"]
            if mesma:
                antigos[t] = a["resumo"]
            else:
                mudou.add(t)
        elif mesma and t in novos:  # não foi calculada esta noite: fica a versão pessoal anterior
            novos[t] = antigos[t] = a["resumo"]
        else:
            mudou.add(t)
    return novos, antigos, mudou
