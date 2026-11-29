"""Fornecedor Yahoo Finance (através da biblioteca `yfinance`).

Não é uma API oficial: usamos pausas entre pedidos e repetições com espera crescente.
"""
from __future__ import annotations

import datetime as dt
import logging
import time

import pandas as pd
import yfinance as yf

from .base import Bloqueado, ErroFornecedor, Fornecedor

log = logging.getLogger(__name__)

# Moedas "pequenas" em que o Yahoo dá os preços (pence, agorot, cêntimos sul-africanos)
MOEDAS_CENTIMOS = {"GBp": "GBP", "GBX": "GBP", "ILA": "ILS", "ZAc": "ZAR"}

# setores dos fundos no Yahoo (funds_data.sector_weightings) → os nomes usados nas ações
SETORES_FUNDOS = {
    "realestate": "Real Estate", "consumer_cyclical": "Consumer Cyclical", "basic_materials": "Basic Materials",
    "consumer_defensive": "Consumer Defensive", "technology": "Technology", "communication_services": "Communication Services",
    "financial_services": "Financial Services", "utilities": "Utilities", "industrials": "Industrials",
    "energy": "Energy", "healthcare": "Healthcare",
}


def _e_bloqueio(e: Exception) -> bool:
    texto = str(e).lower()
    return type(e).__name__ == "YFRateLimitError" or "too many requests" in texto or "rate limit" in texto


def _repetir(func, tentativas: int = 3, espera: float = 2.0):
    ultimo_erro = None
    for i in range(tentativas):
        try:
            return func()
        except Exception as e:  # noqa: BLE001 — qualquer erro de rede/servidor
            ultimo_erro = e
            log.warning("Tentativa %s falhou: %s", i + 1, e)
            time.sleep(espera * (2 ** i))
    if ultimo_erro is not None and _e_bloqueio(ultimo_erro):
        raise Bloqueado(str(ultimo_erro))
    raise ErroFornecedor(str(ultimo_erro))


def _data(epoch) -> dt.date | None:
    try:
        return dt.datetime.fromtimestamp(int(epoch), dt.UTC).date() if epoch else None
    except (TypeError, ValueError, OSError):
        return None


class Yahoo(Fornecedor):
    nome = "yahoo"

    def __init__(self, pausa: float = 0.4):
        self.pausa = pausa
        self._cambios: dict[str, float | None] = {}

    def _esperar(self):
        time.sleep(self.pausa)

    def obter_historico(self, ticker, desde=None):
        def pedir():
            t = yf.Ticker(ticker)
            if desde:
                return t.history(start=desde.isoformat(), interval="1d", auto_adjust=False, actions=True)
            return t.history(period="max", interval="1d", auto_adjust=False, actions=True)

        self._esperar()
        h = _repetir(pedir)
        if h is None or len(h) == 0:
            raise ErroFornecedor(f"Sem dados de preço para {ticker}")
        idx = pd.to_datetime(h.index)
        if idx.tz is not None:
            idx = idx.tz_localize(None)
        idx = idx.normalize()
        df = pd.DataFrame({
            "high": h["High"].values, "low": h["Low"].values,
            "close": h["Close"].values, "adjclose": h["Adj Close"].values,
        }, index=idx)
        df = df[~df.index.duplicated(keep="last")]
        div = pd.Series(h["Dividends"].values, index=idx)
        div = div[div > 0]
        splits = pd.Series(h["Stock Splits"].values, index=idx)
        df.attrs["tem_split"] = bool((splits > 0).any())
        return df, div

    def obter_perfil(self, ticker):
        self._esperar()
        info = _repetir(lambda: yf.Ticker(ticker).info) or {}
        var = info.get("regularMarketChangePercent")
        return {
            "nome": info.get("longName") or info.get("shortName"),
            "tipo_yahoo": info.get("quoteType"),
            "setor": info.get("sector"),
            "industria": info.get("industry"),
            "pais": info.get("country"),
            "bolsa": info.get("fullExchangeName") or info.get("exchange"),
            "moeda": info.get("currency"),
            "capitalizacao": info.get("marketCap") or info.get("totalAssets"),
            "preco": info.get("regularMarketPrice") or info.get("currentPrice"),
            # sem regularMarketPrice, o currentPrice vem sem hora e pode estar parado (ver qualidade.py)
            "preco_sem_hora": info.get("regularMarketPrice") is None,
            "variacao_dia": var / 100 if var is not None else None,
            # hora da cotação: às vezes o Yahoo devolve uma cotação parada há anos (ver qualidade.py)
            "hora_cotacao": (dt.datetime.fromtimestamp(info["regularMarketTime"], dt.timezone.utc).isoformat()
                             if isinstance(info.get("regularMarketTime"), (int, float)) else None),
            "payout": info.get("payoutRatio"),
            "proxima_ex": _data(info.get("exDividendDate")),
            "data_pagamento": _data(info.get("dividendDate")),
            "descricao": (info.get("longBusinessSummary") or "")[:1200] or None,
        }

    def obter_cambio(self, moeda):
        if not moeda:
            return None
        if moeda == "EUR":
            return 1.0
        if moeda in MOEDAS_CENTIMOS:
            base = self.obter_cambio(MOEDAS_CENTIMOS[moeda])
            return base / 100 if base else None
        if moeda not in self._cambios:
            try:
                self._esperar()
                h = _repetir(lambda: yf.Ticker(f"EUR{moeda}=X").history(period="10d"))
                ultimo = float(h["Close"].dropna().iloc[-1])
                self._cambios[moeda] = 1 / ultimo if ultimo else None
            except Exception as e:  # noqa: BLE001
                log.error("Câmbio %s indisponível: %s", moeda, e)
                self._cambios[moeda] = None
        return self._cambios[moeda]

    def obter_composicao(self, ticker):
        """10 maiores posições, setores e custo anual (TER) de um ETF (yfinance: funds_data).
        Muitos ETF europeus (UCITS) não têm estes dados no Yahoo → {'disponivel': False}."""
        self._esperar()
        try:
            fd = yf.Ticker(ticker).funds_data
            top, setores, ops = fd.top_holdings, fd.sector_weightings, fd.fund_operations
        except Exception as e:  # noqa: BLE001
            if _e_bloqueio(e):
                raise Bloqueado(str(e)) from e
            return {"disponivel": False, "posicoes": [], "setores": [], "ter": None}
        posicoes = []
        if top is not None and len(top):
            for simbolo, linha in top.head(10).iterrows():
                peso = linha.get("Holding Percent")
                if peso is not None and peso == peso and peso > 0:
                    posicoes.append({"simbolo": str(simbolo), "nome": linha.get("Name") or str(simbolo), "peso": round(float(peso), 6)})
        lista_setores = sorted(({"setor": SETORES_FUNDOS.get(k, k), "peso": round(float(v), 6)}
                                for k, v in (setores or {}).items() if v and v == v and v > 0),
                               key=lambda x: -x["peso"])
        ter = None
        try:
            if ops is not None and len(ops):
                for nome in ("Annual Report Expense Ratio", "Expense Ratio"):
                    if nome in ops.index:
                        v = ops.loc[nome].iloc[0]
                        if v is not None and v == v and 0 < float(v) < 0.2:
                            ter = round(float(v), 6)
                            break
        except (TypeError, ValueError):
            ter = None
        return {"disponivel": bool(posicoes or lista_setores), "posicoes": posicoes, "setores": lista_setores, "ter": ter}

    def procurar(self, texto):
        try:
            self._esperar()
            r = _repetir(lambda: yf.Search(texto, max_results=8, news_count=0).quotes, tentativas=2)
        except ErroFornecedor:
            return []
        return [{"simbolo": q.get("symbol"), "nome": q.get("longname") or q.get("shortname"),
                 "bolsa": q.get("exchange"), "tipo": q.get("quoteType")} for q in r or []]
