"""Qualidade do preço: cotação parada, sem cotação, fator 100, duvidoso, desatualizado."""
import datetime as dt

import pandas as pd
import pytest

from radar import qualidade
from radar.analisar import analisar
from radar.parametros import parametros

Q = parametros()["qualidade"]


def _fechos(ultimo: float, ate="2026-11-27", anterior=None, dias=300):
    idx = pd.bdate_range(end=ate, periods=dias)
    c = pd.Series(ultimo, index=idx, dtype=float)
    if anterior is not None:
        c.iloc[-2] = anterior
    return pd.DataFrame({"close": c, "adjclose": c, "high": c, "low": c})


def test_cotacao_parada_ha_anos_usa_o_ultimo_fecho():
    # caso real: HSBK.L com cotação de 21/07/2022 (8,90) e fecho de 27/11/2026 (32,20)
    v = qualidade.validar_preco(8.9, "2022-07-21T15:35:14+00:00", _fechos(32.2, anterior=32.05), Q)
    assert v["preco"] == 32.2 and v["estado"] == "cotacao_antiga"
    assert v["variacao_dia"] == pytest.approx(32.2 / 32.05 - 1)
    assert "21/07/2022" in v["nota"] and "27/11/2026" in v["nota"]


def test_cotacao_de_um_dia_antes_usa_o_fecho_sem_aviso():
    v = qualidade.validar_preco(59.11, "2026-11-25T16:00:00+00:00", _fechos(57.31), Q)
    assert v["preco"] == 57.31 and v["estado"] == "cotacao_antiga" and v["nota"] is None


def test_sem_cotacao_usa_o_fecho():
    v = qualidade.validar_preco(None, None, _fechos(214.4), Q)
    assert v["preco"] == 214.4 and v["estado"] == "sem_cotacao" and "último fecho" in v["nota"]


def test_cotacao_recente_e_proxima_fica():
    v = qualidade.validar_preco(33.0, "2026-11-28T10:00:00+00:00", _fechos(32.2), Q)
    assert v["preco"] == 33.0 and v["estado"] == "ok" and v["nota"] is None and v["variacao_dia"] is None


def test_sem_hora_so_compara_valores():
    assert qualidade.validar_preco(15.09, None, _fechos(15.0), Q)["estado"] == "ok"
    assert qualidade.validar_preco(10.0, None, _fechos(15.0), Q)["estado"] == "duvidoso"


def test_fator_100_gbp():
    v = qualidade.validar_preco(21440.0, "2026-11-28T10:00:00+00:00", _fechos(214.4), Q)
    assert v["preco"] == 214.4 and v["estado"] == "corrigido_moeda"


def test_duvidoso_conta_o_preco_mais_alto():
    # cotação 30% abaixo do fecho: sem certeza, conta o mais alto (yield mais baixo)
    v = qualidade.validar_preco(7.0, "2026-11-28T10:00:00+00:00", _fechos(10.0), Q)
    assert v["estado"] == "duvidoso" and v["preco"] == 10.0 and "duvidoso" in v["nota"].lower()
    v = qualidade.validar_preco(13.0, "2026-11-28T10:00:00+00:00", _fechos(10.0), Q)
    assert v["estado"] == "duvidoso" and v["preco"] == 13.0


def test_possivel_desdobramento_fica_duvidoso():
    v = qualidade.validar_preco(5.0, "2026-11-28T10:00:00+00:00", _fechos(10.0), Q)
    assert v["estado"] == "duvidoso" and "×2" in v["nota"]


def _r(t, data_fecho, yahoo=None):
    return {"ticker": t, "ticker_yahoo": yahoo or t, "preco_qualidade": {"estado": "ok", "data_fecho": data_fecho}}


def test_desatualizado_e_ja_nao_negociada_comparando_com_a_mesma_bolsa():
    rs = [_r(f"A{i}", "2026-11-27") for i in range(6)]
    rs += [_r("BKH", "2026-11-23"),  # 4 dias úteis: ainda fica
           _r("VELHA", "2026-11-18"),  # 7 dias úteis: desatualizado
           _r("INDV", "2026-11-02")]  # 19 dias úteis: já não negociada
    c = qualidade.marcar_desatualizados(rs, Q)
    por = {r["ticker"]: r for r in rs}
    assert "fora_do_ranking" not in por["BKH"] and "fora_do_ranking" not in por["A0"]
    assert por["VELHA"]["fora_do_ranking"] == "desatualizado"
    assert por["INDV"]["fora_do_ranking"] == "nao_negociada"
    assert "já não ser negociada" in por["INDV"]["preco_qualidade"]["nota"]
    assert c == {"preco_desatualizado": 1, "nao_negociada": 1}


def test_feriado_ou_falha_geral_nao_retira_ninguem():
    # todas as ações da bolsa ficaram paradas no mesmo dia (feriado, ou o Yahoo falhou nessa noite)
    rs = [_r(f"A{i}", "2026-11-18") for i in range(8)]
    assert qualidade.marcar_desatualizados(rs, Q) == {"preco_desatualizado": 0, "nao_negociada": 0}


def test_bolsas_diferentes_nao_se_misturam_e_poucas_acoes_nao_comparam():
    rs = [_r(f"A{i}", "2026-11-27") for i in range(6)] + [_r(f"L{i}", "2026-11-13", f"L{i}.L") for i in range(3)]
    qualidade.marcar_desatualizados(rs, Q)
    assert not any(r.get("fora_do_ranking") for r in rs)  # só 3 ações em Londres: não se compara


def test_analisar_usa_o_fecho_e_recalcula_o_yield():
    hoje = dt.date(2026, 11, 29)
    div = pd.Series(0.5, index=pd.date_range("2016-03-10", "2026-09-10", freq="QS-MAR") + pd.Timedelta(days=9))
    perfil = {"nome": "Banco X", "moeda": "USD", "pais": "United States", "preco": 8.9,
              "hora_cotacao": "2022-07-21T15:35:14+00:00", "variacao_dia": 0.0}
    base = {"ticker_xtb": "BX.UK", "ticker_yahoo": "BX.L", "tipo": "ACAO"}
    r = analisar(base, _fechos(32.2, anterior=32.05, dias=900), div, perfil, 0.9, hoje, parametros())["resumo"]
    assert r["preco"] == 32.2 and r["yield"]["bruto"] == pytest.approx(2.0 / 32.2, rel=1e-4)
    assert r["preco_qualidade"]["estado"] == "cotacao_antiga"
    assert any(a["codigo"] == "preco_cotacao_antiga" for a in r["avisos"])
    assert 0 <= r["posicao"]["52s"] <= 1  # já não dá −395%
    assert r["precos_desde"] is not None


def test_preco_duvidoso_carteira_usa_o_fecho():
    # o ranking usa o preço prudente (o mais alto); a carteira, o último fecho confirmado
    hoje = dt.date(2026, 11, 29)
    div = pd.Series(0.5, index=pd.date_range("2016-03-10", "2026-09-10", freq="QS-MAR") + pd.Timedelta(days=9))
    perfil = {"nome": "X", "moeda": "USD", "pais": "United States", "preco": 13.0,
              "hora_cotacao": "2026-11-28T10:00:00+00:00", "variacao_dia": 0.3}
    base = {"ticker_xtb": "X.US", "ticker_yahoo": "X", "tipo": "ACAO"}
    r = analisar(base, _fechos(10.0, dias=900), div, perfil, 0.9, hoje, parametros())["resumo"]
    assert r["preco_qualidade"]["estado"] == "duvidoso"
    assert r["preco"] == 13.0  # prudente: yield mais baixo no ranking
    assert r["cotacao_xtb"]["preco"] == 10.0 and r["cotacao_xtb"]["preco_eur"] == pytest.approx(9.0)
    assert "último fecho" in r["cotacao_xtb"]["nota"]


def _com_hoje(ultimo_anterior: float, hoje_valor: float, dia="2026-11-30"):
    """Histórico com a vela do próprio dia (bolsa aberta): a última vela tem o valor da cotação."""
    df = _fechos(ultimo_anterior, ate="2026-11-27")
    extra = pd.DataFrame({"close": [hoje_valor], "adjclose": [hoje_valor], "high": [hoje_valor], "low": [hoje_valor]},
                         index=pd.to_datetime([dia]))
    return pd.concat([df, extra])


def test_bolsa_aberta_compara_com_a_sessao_anterior():
    # a vela de hoje (24,0) é igual à cotação: comparar com ela nunca dispararia
    v = qualidade.validar_preco(24.0, "2026-11-30T14:00:00+00:00", _com_hoje(32.2, 24.0), Q)
    assert v["estado"] == "duvidoso" and v["preco"] == 32.2  # prudente só nesse dia
    assert v["fecho"] == 32.2 and v["data_fecho"] == "2026-11-27"  # a carteira usa o fecho confirmado
    # subida normal com a bolsa aberta: fica
    assert qualidade.validar_preco(33.0, "2026-11-30T14:00:00+00:00", _com_hoje(32.2, 33.0), Q)["estado"] == "ok"


def test_queda_verdadeira_deixa_de_ser_duvidosa_no_dia_seguinte():
    df = pd.concat([_com_hoje(32.2, 24.0), pd.DataFrame({"close": [23.8], "adjclose": [23.8], "high": [23.8], "low": [23.8]},
                                                        index=pd.to_datetime(["2026-12-01"]))])
    assert qualidade.validar_preco(23.8, "2026-12-01T14:00:00+00:00", df, Q)["estado"] == "ok"


def test_desdobramento_com_historico_ajustado_nao_e_duvidoso():
    # desdobramento 1:2 hoje; o histórico recarregado já vem dividido por 2
    v = qualidade.validar_preco(16.2, "2026-11-30T14:00:00+00:00", _com_hoje(16.1, 16.2), Q)
    assert v["estado"] == "ok"


def test_fim_de_semana_cotacao_de_sexta():
    v = qualidade.validar_preco(32.2, "2026-11-27T21:00:00+00:00", _fechos(32.2, anterior=32.05), Q)
    assert v["estado"] == "ok" and v["preco"] == 32.2
