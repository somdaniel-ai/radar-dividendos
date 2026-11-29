"""Pagamentos que se repetem (ou não): os casos reais que levaram a esta regra."""
import datetime as dt

import pandas as pd

from radar import recorrencia
from radar.analisar import analisar
from radar.parametros import parametros

R = parametros()["recorrencia"]
HOJE = dt.date(2026, 11, 29)


def _p(*datas, valor=1.0):
    return pd.Series([valor] * len(datas), index=pd.to_datetime(list(datas)))


def _estado(serie, desde=dt.date(2010, 1, 4)):
    return recorrencia.avaliar(serie, desde, HOJE, R)


def test_pagamento_unico_nao_e_anualizado():
    e = _estado(_p("2026-11-03", valor=8.13))  # SUPN: dividendo especial ligado a uma fusão
    assert e["estado"] == "nao_recorrente" and e["motivo"] == "unico" and not e["anualizar"]
    assert "Pagamento único até agora" in e["texto"] and "volta a contar quando houver um segundo" in e["texto"]


def test_recomecou_apos_anos():
    e = _estado(_p("2017-03-29", "2022-09-16", "2026-07-13"))  # STRS
    assert e["estado"] == "nao_recorrente" and e["motivo"] == "recomecou" and e["anos_pausa"] == 4
    assert "Recomeçou a pagar após 4 anos" in e["texto"]


def test_anual_regular_mesmo_dia_todos_os_anos():  # CCJ: sem falsos positivos no limite da janela
    assert _estado(_p("2022-11-29", "2023-11-29", "2024-11-27", "2025-12-01"))["estado"] == "recorrente"


def test_anual_que_antecipou_o_pagamento():  # VBK: o de 2025 veio em dezembro de 2024
    assert _estado(_p("2021-02-15", "2022-02-15", "2023-02-15", "2024-02-15", "2024-12-10"))["estado"] == "recorrente"


def test_anual_que_ainda_nao_pagou_este_ano_continua_recorrente():  # o atraso é outro aviso
    assert _estado(_p("2021-05-20", "2022-05-20", "2023-05-20", "2024-05-20", "2025-05-20"))["estado"] == "recorrente"


def test_trimestral_que_comecou_ha_pouco():
    assert _estado(_p("2025-12-01", "2026-03-01", "2026-06-01", "2026-09-01"))["estado"] == "recorrente"


def test_falhou_um_ano():  # CARM: 2025 em falta (talvez no Yahoo)
    e = _estado(_p("2021-05-10", "2022-05-10", "2023-05-10", "2024-04-25", "2026-05-12"))
    assert e["estado"] == "com_falhas" and e["anualizar"]


def test_historico_insuficiente_com_um_pagamento():  # HSBK: o Yahoo só tem dados desde 17/07/2026
    e = _estado(_p("2026-08-25", valor=2.43731), desde=dt.date(2026, 7, 17))
    assert e["estado"] == "historico_insuficiente" and not e["anualizar"]
    assert "só tem dados desde 17/07/2026" in e["texto"]


def test_historico_insuficiente_coerente_mantem_com_limite():
    e = _estado(_p("2025-06-01", "2025-12-01", "2026-06-01"), desde=dt.date(2025, 3, 1))
    assert e["estado"] == "recorrente"  # 3 pagamentos em 24 meses: já é recorrente
    e = _estado(_p("2025-12-01", "2026-06-01"), desde=dt.date(2025, 6, 1))
    assert e["estado"] == "historico_insuficiente" and e["anualizar"] and e["limite_rendimento"] == 50


def test_historico_insuficiente_incoerente_nao_anualiza():
    e = recorrencia.avaliar(pd.Series([0.1, 2.0], index=pd.to_datetime(["2025-12-01", "2026-06-01"])),
                            dt.date(2025, 6, 1), HOJE, R)
    assert e["estado"] == "historico_insuficiente" and not e["anualizar"]


def _r(t, estado, anualizar, ultimos, rend=40.0):
    return {"ticker": t, "avisos": [], "pontuacao": {"total": 60.0, "rendimento": rend},
            "recorrencia": {"estado": estado, "anualizar": anualizar, "ultimos": ultimos, "limite_rendimento": None}}


def test_mesmo_pagamento_em_duas_acoes():
    supn = _r("SUPN.US", "nao_recorrente", False, [["2026-11-03", 8.13]])
    indv = _r("INDV.US", "historico_insuficiente", True, [["2026-07-01", 8.0], ["2026-11-03", 8.13]])
    regular = _r("MAIN.US", "recorrente", True, [["2026-11-03", 8.13]])  # coincidência: não conta
    assert recorrencia.marcar_repetidos([supn, indv, regular], 0.5) == 2
    assert not indv["recorrencia"]["anualizar"] and indv["pontuacao"] == {"total": 40.0, "rendimento": 0}
    assert any("INDV.US" in a["texto"] for a in supn["avisos"])
    assert regular["avisos"] == [] and regular["pontuacao"]["total"] == 60.0
    # outra noite: o aviso não se repete
    recorrencia.marcar_repetidos([supn, indv], 0.5)
    assert sum(a["codigo"] == "pagamento_repetido" for a in supn["avisos"]) == 1


def test_analisar_nao_anualiza_e_mostra_o_valor():
    idx = pd.bdate_range(end="2026-11-27", periods=2000)
    df = pd.DataFrame({"close": 30.0, "adjclose": 30.0, "high": 30.0, "low": 30.0}, index=idx)
    perfil = {"nome": "S", "moeda": "USD", "pais": "United States", "preco": 30.0, "hora_cotacao": "2026-11-28T10:00:00"}
    r = analisar({"ticker_xtb": "S.US", "ticker_yahoo": "S", "tipo": "ACAO"}, df, _p("2026-11-03", valor=8.13),
                 perfil, 0.9, HOJE, parametros())["resumo"]
    assert r["dividendo"]["anual"] == 0 and r["yield"]["bruto"] == 0 and r["pontuacao"]["rendimento"] == 0
    assert r["dividendo"]["ttm_total"] == 8.13
    assert r["recorrencia"]["estado"] == "nao_recorrente"
    assert any(a["codigo"] == "recorrencia_nao_recorrente" for a in r["avisos"])
