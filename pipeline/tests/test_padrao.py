"""Dividendo intercalar e final (radar/calculos/padrao.py), com históricos reais (pagamentos
normais, tal como estavam a 30/11/2026) e alguns casos inventados."""
import copy
import datetime as dt

import pandas as pd
import pytest

from radar import alertas as al
from radar.calculos import consistencia, frequencia
from radar.calculos import padrao as pd_
from radar.parametros import PARAMETROS_PADRAO

P = PARAMETROS_PADRAO["padrao"]
HOJE = dt.date(2026, 11, 30)

REAIS = {
    "NN.NL": (2, [('2023-06-06', 1.79), ('2023-08-31', 1.12), ('2024-05-28', 2.08), ('2024-08-19', 1.28), ('2025-05-19', 2.16), ('2025-08-12', 1.38), ('2026-05-25', 2.5), ('2026-08-10', 1.55)]),
    "ASRNL.NL": (2, [('2023-06-02', 1.72), ('2023-09-06', 1.08), ('2024-05-31', 1.81), ('2024-08-28', 1.16), ('2025-05-23', 1.96), ('2025-08-27', 1.27), ('2026-05-22', 2.14), ('2026-08-26', 1.39)]),
    "AD.NL": (2, [('2023-04-14', 0.59), ('2023-08-11', 0.49), ('2024-04-12', 0.61), ('2024-08-09', 0.5), ('2025-04-11', 0.67), ('2025-08-08', 0.51), ('2026-04-10', 0.73), ('2026-08-07', 0.51)]),
    "ORA.FR": (2, [('2023-06-05', 0.4), ('2023-12-04', 0.3), ('2024-06-04', 0.42), ('2024-12-03', 0.3), ('2025-06-03', 0.45), ('2025-12-02', 0.3), ('2026-06-11', 0.45)]),
    "MELE.BE": (2, [('2023-05-10', 2.2), ('2023-10-17', 1.3), ('2024-05-15', 2.4), ('2024-10-15', 1.3), ('2025-05-20', 2.4), ('2025-10-14', 1.3), ('2026-05-19', 2.4), ('2026-10-13', 1.3)]),
    "PEP.US": (4, [('2023-03-02', 1.15), ('2023-06-01', 1.265), ('2023-08-31', 1.265), ('2023-11-30', 1.265), ('2024-02-29', 1.265), ('2024-06-07', 1.355), ('2024-09-06', 1.355), ('2024-12-06', 1.355), ('2025-03-07', 1.355), ('2025-06-06', 1.423), ('2025-09-05', 1.423), ('2025-12-05', 1.423), ('2026-03-06', 1.423), ('2026-06-05', 1.48), ('2026-09-04', 1.48)]),
    "BCE.US": (4, [('2023-03-14', 0.705), ('2023-06-14', 0.727), ('2023-09-14', 0.714), ('2023-12-14', 0.716), ('2024-03-14', 0.741), ('2024-06-14', 0.726), ('2024-09-16', 0.734), ('2024-12-16', 0.695), ('2025-03-14', 0.718), ('2025-06-16', 0.319), ('2025-09-15', 0.311), ('2025-12-15', 0.315), ('2026-03-16', 0.319), ('2026-06-15', 0.313), ('2026-09-15', 0.315)]),
    "ENEL.IT": (2, [('2023-01-23', 0.2), ('2023-07-24', 0.2), ('2024-01-22', 0.215), ('2024-07-22', 0.215), ('2025-01-20', 0.215), ('2025-07-21', 0.255), ('2026-01-19', 0.23), ('2026-07-20', 0.26)]),
    "DELL.US": (4, [('2023-01-24', 0.33), ('2023-04-24', 0.37), ('2023-07-24', 0.37), ('2023-10-23', 0.37), ('2024-01-22', 0.37), ('2024-04-22', 0.445), ('2024-07-23', 0.445), ('2024-10-22', 0.445), ('2025-01-22', 0.445), ('2025-04-22', 0.525), ('2025-07-22', 0.525), ('2025-10-21', 0.525), ('2026-01-20', 0.525), ('2026-04-21', 0.63), ('2026-07-21', 0.63), ('2026-10-20', 0.63)]),
    "FIX.US": (4, [('2023-03-09', 0.175), ('2023-05-17', 0.2), ('2023-08-16', 0.225), ('2023-11-15', 0.25), ('2024-03-07', 0.25), ('2024-05-10', 0.3), ('2024-08-12', 0.3), ('2024-11-14', 0.35), ('2025-03-10', 0.4), ('2025-05-16', 0.45), ('2025-08-14', 0.5), ('2025-11-13', 0.6), ('2026-03-06', 0.7), ('2026-05-15', 0.8), ('2026-08-13', 0.9), ('2026-11-12', 1.0)]),
    "TPVG.US": (4, [('2023-03-14', 0.4), ('2023-06-14', 0.4), ('2023-09-14', 0.4), ('2023-12-14', 0.4), ('2024-03-13', 0.4), ('2024-06-14', 0.4), ('2024-09-16', 0.3), ('2024-12-13', 0.3), ('2025-03-17', 0.3), ('2025-06-16', 0.3), ('2025-09-16', 0.23), ('2025-12-16', 0.25), ('2026-03-17', 0.23), ('2026-06-16', 0.23), ('2026-09-16', 0.29)]),
    "IF.IT": (2, [('2023-05-22', 0.4), ('2023-11-20', 1.2), ('2024-05-20', 0.9), ('2024-11-18', 1.2), ('2025-05-19', 0.92), ('2025-11-24', 1.2), ('2026-05-18', 0.92)]),
    "RED.ES": (2, [('2021-06-30', 0.7273), ('2022-01-05', 0.2727), ('2022-06-29', 0.7273), ('2023-01-05', 0.2727), ('2023-06-29', 0.7273), ('2024-01-03', 0.2727), ('2024-06-27', 0.7273), ('2025-01-03', 0.2), ('2025-07-04', 0.6), ('2026-01-05', 0.2), ('2026-06-29', 0.6)]),
    "CHRT.UK": (2, [('2018-02-01', 2.55), ('2018-08-23', 5.65), ('2019-01-31', 2.85), ('2019-08-22', 6.25), ('2020-01-30', 3.2), ('2020-08-13', 6.9), ('2020-12-17', 3.5), ('2021-08-19', 7.6), ('2022-01-06', 3.85), ('2022-08-25', 8.35), ('2023-01-05', 4.25), ('2023-08-24', 9.15), ('2024-01-04', 4.7), ('2024-08-22', 10.1), ('2025-01-09', 5.25), ('2025-08-21', 11.05), ('2026-01-08', 5.8), ('2026-08-20', 12.1)]),
}


def pag(t, ate=None):
    n, lista = REAIS[t]
    p = [(dt.date.fromisoformat(d), v) for d, v in lista]
    return n, [x for x in p if ate is None or x[0] <= dt.date.fromisoformat(ate)]


def avaliar(t, hoje=HOJE, ate=None, prox_ex=None):
    n, p = pag(t, ate)
    return pd_.avaliar(p, n, hoje, prox_ex, P)


@pytest.mark.parametrize("t,anual,antiga", [
    ("NN.NL", 4.05, 3.10), ("ASRNL.NL", 3.53, 2.78), ("AD.NL", 1.24, 1.02), ("ORA.FR", 0.75, 0.90), ("MELE.BE", 3.70, 2.60),
])
def test_intercalar_e_final_soma_dos_homologos_sem_crescimento(t, anual, antiga):
    r = avaliar(t)
    n, p = pag(t)
    assert r["tipo"] == pd_.PADRAO and not r["a_confirmar"]
    assert r["anual"] == pytest.approx(anual)  # yield, preço justo e pontuação: sem crescimento
    assert p[-1][1] * n == pytest.approx(antiga)  # a regra antiga (último × n) enganava-se
    assert {x["estado"] for x in r["lugares"]} == {"previsto"}


def test_previsao_do_calendario_com_crescimento_no_maximo_5_por_cento():
    r = avaliar("NN.NL")  # subiu 15,7% e 12,3%: conta o menor, limitado a 5%
    assert r["crescimento"] == pytest.approx(1.05)
    assert [x["previsto"] for x in r["lugares"]] == pytest.approx([2.5 * 1.05, 1.55 * 1.05])
    assert avaliar("AD.NL")["crescimento"] == 1.0  # intercalar igual (0,51): sem crescimento
    assert avaliar("ORA.FR")["crescimento"] == 1.0


@pytest.mark.parametrize("t", ["PEP.US", "BCE.US", "DELL.US", "FIX.US", "TPVG.US"])
def test_regulares_ficam_com_a_regra_normal(t):
    # PEP: aumentos; BCE: corte em 2025; DELL e FIX: aumentam sempre no mesmo trimestre; TPVG: cortes seguidos
    assert avaliar(t)["tipo"] == pd_.REGULAR


def test_enel_so_passa_a_intercalar_e_final_quando_a_diferenca_se_repetir():
    # hoje: 0,23 e 0,26 diferem menos de 15% (e a diferença só apareceu em 2025) → regular
    assert avaliar("ENEL.IT")["tipo"] == pd_.REGULAR
    n, p = pag("ENEL.IT")
    p2 = p + [(dt.date(2027, 1, 18), 0.23), (dt.date(2027, 7, 19), 0.27)]  # inventado: diferença > 15%
    assert pd_.avaliar(p2, n, dt.date(2027, 8, 1), None, P)["tipo"] == pd_.PADRAO


def test_tendencia_compara_com_o_homologo():
    n, p = pag("NN.NL")
    assert pd_.tendencia(p, 0.01) == "aumento"  # 1,55 contra 1,38 (e não contra o final de 2,50)
    n, p = pag("AD.NL")
    assert pd_.tendencia(p, 0.01) == "igual"


def test_if_it_pagamento_por_confirmar_e_depois_excluido():
    r = avaliar("IF.IT")  # intercalar de 24/11/2025 ainda não se repetiu em 2026
    estados = {x["homologo"]: x["estado"] for x in r["lugares"]}
    assert estados == {"2025-11-24": "por_confirmar", "2026-05-18": "previsto"}
    assert r["por_confirmar"] and r["anual"] == pytest.approx(2.12)
    # passada a tolerância (30 dias), deixa de contar
    r2 = avaliar("IF.IT", hoje=dt.date(2026, 12, 30))
    assert {x["homologo"]: x["estado"] for x in r2["lugares"]}["2025-11-24"] == "excluido"
    assert r2["anual"] == pytest.approx(0.92)
    # com data ex anunciada perto da prevista, conta como anunciado
    r3 = avaliar("IF.IT", hoje=dt.date(2026, 12, 30), prox_ex=dt.date(2026, 12, 28))
    assert {x["homologo"]: x["estado"] for x in r3["lugares"]}["2025-11-24"] == "anunciado"
    assert r3["anual"] == pytest.approx(2.12)


def test_data_ex_anunciada_ja_passada_so_segura_o_pagamento_uns_dias():
    estado = lambda hoje, ex: {x["homologo"]: x["estado"] for x in avaliar("IF.IT", hoje=hoje, prox_ex=ex)["lugares"]}["2025-11-24"]
    assert estado(dt.date(2026, 12, 15), dt.date(2026, 12, 20)) == "anunciado"  # ainda no futuro
    assert estado(dt.date(2026, 12, 15), dt.date(2026, 12, 10)) == "anunciado"  # passou há 5 dias (≤ 7)
    assert estado(dt.date(2026, 12, 15), dt.date(2026, 12, 1)) == "por_confirmar"  # passou há 14 dias
    assert estado(dt.date(2027, 1, 15), dt.date(2026, 12, 1)) == "excluido"  # e depois da tolerância deixa de contar
    assert estado(dt.date(2027, 6, 1), dt.date(2026, 12, 1)) == "excluido"  # nunca fica "anunciado" sem limite


def test_pagamento_em_falta_nao_conta_como_corte():
    n, p = pag("IF.IT")
    # a tendência compara o último pagamento que existe com o seu homólogo (a falta não entra) e
    # a falta não é tratada como corte no dividendo anual
    assert pd_.tendencia(p, 0.01) != "corte"
    assert avaliar("IF.IT", hoje=dt.date(2027, 3, 1))["corte"] is None
    # nos alertas: o dividendo anual desce porque o pagamento deixou de contar, mas não há pagamento novo
    lg = [{"homologo": "2025-11-24", "valor_homologo": 1.2, "prevista": "2026-11-24", "base": 1.2, "previsto": 1.2, "estado": "previsto"},
          {"homologo": "2026-05-18", "valor_homologo": 0.92, "prevista": "2027-05-18", "base": 0.92, "previsto": 0.92, "estado": "previsto"}]
    pa = {"tipo": "intercalar_final", "homologo_ultimo": 0.9, "lugares": lg}
    pb = {**pa, "lugares": [{**lg[0], "estado": "excluido"}, lg[1]]}
    antes = resumo(pa, ultimo=0.92, data="2026-05-18", anual=2.12)
    depois = resumo(pb, ultimo=0.92, data="2026-05-18", anual=0.92)
    assert al.calcular({"NN.NL": depois}, {"NN.NL": antes}, CTX, dt.date(2026, 12, 30)) == []


def test_red_es_corte_nao_e_contado_duas_vezes():
    # logo depois do intercalar cortado (0,2727 → 0,20): o final ainda antigo também é cortado
    r = avaliar("RED.ES", hoje=dt.date(2025, 2, 1), ate="2025-01-03")
    assert r["corte"] == pytest.approx(0.2 / 0.2727, rel=1e-3)
    assert r["anual"] == pytest.approx(0.2 + 0.7273 * 0.2 / 0.2727, rel=1e-3)
    # hoje os dois homólogos já são os cortados: nenhum corte volta a ser aplicado
    r = avaliar("RED.ES")
    assert r["corte"] is None and r["anual"] == pytest.approx(0.8)


def test_intercalar_cortado_a_metade_corta_tambem_o_final_antigo():
    p = [(dt.date(2023, 5, 10), 2.0), (dt.date(2023, 9, 10), 1.0), (dt.date(2024, 5, 10), 2.0), (dt.date(2024, 9, 10), 1.0),
         (dt.date(2025, 5, 10), 2.0), (dt.date(2025, 9, 10), 0.5)]
    r = pd_.avaliar(p, 2, dt.date(2025, 10, 1), None, P)
    assert r["tipo"] == pd_.PADRAO and r["a_confirmar"]  # 1 pagamento fora do padrão: ainda não sai
    assert r["anual"] == pytest.approx(1.0 + 0.5)  # final antigo (2,0) × 0,5 + intercalar 0,5
    assert r["crescimento"] == 1.0
    assert pd_.tendencia(p, 0.01) == "corte"
    # o final também cai a metade (1,0): o padrão mantém-se, só a escala mudou
    assert pd_.avaliar(p + [(dt.date(2026, 5, 10), 1.0)], 2, dt.date(2026, 6, 1), None, P)["tipo"] == pd_.PADRAO
    # um segundo pagamento fora do padrão (final igual ao intercalar): sai
    p2 = p + [(dt.date(2026, 5, 10), 0.5)]
    assert pd_.avaliar(p2, 2, dt.date(2026, 6, 1), None, P)["tipo"] == pd_.REGULAR


def test_mudanca_de_regra_fica_registada_com_a_data():
    n, p = pag("ENEL.IT")
    p2 = p + [(dt.date(2027, 1, 18), 0.23), (dt.date(2027, 7, 19), 0.27)]
    r = pd_.avaliar(p2, n, dt.date(2027, 8, 1), None, P)
    assert r["tipo"] == pd_.PADRAO and r["mudou_em"] == dt.date(2027, 7, 19) and r["tipo_anterior"] == pd_.REGULAR


def test_chrt_pagamento_escorregado_volta_ao_seu_ano():
    n, p = pag("CHRT.UK")
    movida, mov = pd_.mover_escorregados(p, n, P)
    assert mov == [{"data": "2020-12-17", "conta_em": 2021}]
    s0 = pd.Series([v for _, v in p], index=pd.to_datetime([d for d, _ in p]))
    s1 = pd.Series([v for _, v in movida], index=pd.to_datetime([d for d, _ in movida]))
    pc = PARAMETROS_PADRAO["consistencia"]
    m0, m1 = consistencia.metricas(s0, 2026, pc), consistencia.metricas(s1, 2026, pc)
    assert m0["cortes_ultimos_10"] == 1 and m1["cortes_ultimos_10"] == 0  # o "corte" de 2022 era falso
    assert m1["anos_sem_corte"] == 8  # todos os anos completos destes dados (2018–2025)


def test_pagamento_que_falta_mesmo_nunca_e_preenchido():
    n, p = pag("CHRT.UK")
    sem = [x for x in p if x[0] != dt.date(2020, 12, 17)]  # o intercalar de 2021 nunca foi pago
    assert pd_.mover_escorregados(sem, n, P)[1] == []
    # longe da passagem do ano não se move
    longe = [(dt.date(2020, 10, 1), 3.5) if x[0] == dt.date(2020, 12, 17) else x for x in p]
    assert pd_.mover_escorregados(longe, n, P)[1] == []


def test_final_que_se_repete_todos_os_anos_nao_e_extraordinario():
    # intercalar ≈ 5,6 e final ≈ 12,5 (mais do dobro): o final não é um extra
    d = ["2023-02-09", "2023-08-10", "2024-02-08", "2024-08-08", "2025-02-06", "2025-08-07", "2026-02-05", "2026-08-06"]
    v = [11.5, 5.2, 12.13, 5.63, 13.01, 5.6, 12.52, 5.99]
    s = pd.Series(v, index=pd.to_datetime(d))
    assert not frequencia.marcar_extraordinarios(s, 2.0, 8).any()
    assert frequencia.marcar_extraordinarios(s, 2.0, 8, repeticao=0).iloc[6]  # desligado: como antes
    # especial anual de quem paga todos os trimestres continua extraordinário
    d = [f"{a}-{m}" for a in (2023, 2024, 2025, 2026) for m in ("02-20", "05-18", "08-18", "11-17")]
    v = [2.46 if m.endswith("02-20") else 0.46 for m in d]
    s = pd.Series(v, index=pd.to_datetime(d))
    assert frequencia.marcar_extraordinarios(s, 2.0, 8).sum() == 4


# ——— alertas ———

def resumo(padrao, preco=10.0, abaixo=False, ultimo=1.55, data="2026-08-10", anual=4.05):
    return {"ticker": "NN.NL", "nome": "NN Group", "moeda": "EUR", "cambio_eur": 1.0, "preco": preco,
            "dividendo": {"ultimo": ultimo, "ultimo_data": data, "anual": anual, **({"padrao": padrao} if padrao else {})},
            "imposto": {"taxa": 0.28}, "yield": {"liquido": 0.05}, "armadilhas": [],
            "preco_justo_historico": 50.0, "preco_justo_pontuacao": "historico", "abaixo_preco_justo_historico": abaixo,
            "pagamento": {"atrasado": False, "esperado": None, "proxima_ex_anunciada": None, "data_pagamento": None}}


CTX = {"carteira": {"NN.NL": 10.0}, "favoritos": [], "escolhas": al.escolhas({"yield_limite": 0.04}), "ultimo_envio": None}
PADRAO = {"tipo": "intercalar_final", "homologo_ultimo": 1.38,
          "lugares": [{"homologo": "2026-05-25", "valor_homologo": 2.5, "prevista": "2027-05-25", "base": 2.5, "previsto": 2.625, "estado": "previsto"},
                      {"homologo": "2026-08-10", "valor_homologo": 1.55, "prevista": "2027-08-10", "base": 1.55, "previsto": 1.6275, "estado": "previsto"}]}


def test_mudanca_de_regra_nao_gera_alertas_nem_nessa_noite_nem_na_seguinte():
    # noite 0 (antes da regra): abaixo do justo = não; yield 3%
    n0 = resumo(None, abaixo=False, anual=3.10); n0["yield"] = {"liquido": 0.03}
    # noite 1: a ação NÃO foi atualizada (atualização parcial ou com tempo limitado) → fica igual
    n1 = copy.deepcopy(n0)
    assert al.calcular({"NN.NL": n1}, {"NN.NL": n0}, CTX, HOJE) == []
    # noite 2: atualizada com a regra nova → justo e yield mudam só por causa da regra: nada é enviado
    n2 = resumo(PADRAO, abaixo=True); n2["yield"] = {"liquido": 0.05}
    assert al.calcular({"NN.NL": n2}, {"NN.NL": n1}, CTX, HOJE) == []
    # noite 3: regra nova contra regra nova, sem mudanças → continua sem alertas
    n3 = copy.deepcopy(n2)
    assert al.calcular({"NN.NL": n3}, {"NN.NL": n2}, CTX, HOJE + dt.timedelta(days=1)) == []
    # noite 4: o preço cai de verdade e passa abaixo do justo → aí sim
    n3b = copy.deepcopy(n2); n3b["abaixo_preco_justo_historico"] = False
    n4 = copy.deepcopy(n2); n4["preco"] = 9.0
    assert [x["tipo"] for x in al.calcular({"NN.NL": n4}, {"NN.NL": n3b}, CTX, HOJE)] == ["abaixo_justo"]


def test_intercalar_compara_com_o_homologo_e_nao_com_o_final():
    antes = resumo(PADRAO, ultimo=2.5, data="2026-05-25")
    agora = resumo(PADRAO, ultimo=1.55, data="2026-08-10")
    r = al.calcular({"NN.NL": agora}, {"NN.NL": antes}, CTX, HOJE)
    assert [x["tipo"] for x in r] == ["dividendo_aumento"]  # 1,55 contra 1,38 (e não "corte" contra 2,50)
    assert "mesmo pagamento do ano anterior" in r[0]["texto"] and "+12,3%" in r[0]["titulo"]


def test_data_ex_usa_o_valor_previsto_para_esse_pagamento():
    a = resumo(PADRAO, ultimo=1.55)
    a["pagamento"]["proxima_ex_anunciada"] = "2027-05-24"
    r = al.calcular({"NN.NL": a}, {"NN.NL": copy.deepcopy(a)}, CTX, dt.date(2027, 5, 10))
    t = [x for x in r if x["tipo"] == "nova_ex"][0]["texto"]
    assert "Dividendo ≈ 2,6250 €" in t  # final previsto, não o último intercalar (1,55)
    assert "≈ 18,90 € líquidos" in t  # 2,625 × 10 × 0,72
    # valor já anunciado (data ex igual à do último pagamento no histórico) ganha sempre
    b = resumo(PADRAO, ultimo=2.7, data="2027-05-24")
    b["pagamento"]["proxima_ex_anunciada"] = "2027-05-24"
    r = al.calcular({"NN.NL": b}, {"NN.NL": copy.deepcopy(b)}, CTX, dt.date(2027, 5, 10))
    assert "Dividendo ≈ 2,7000 €" in [x for x in r if x["tipo"] == "nova_ex"][0]["texto"]


# ——— versão das regras (a correção dos extraordinários muda também ações "regulares") ———

def drw3(versao, ultimo, data, anterior, extra, abaixo, y):
    """Drägerwerk pref. (valores reais): 0,19 até 2023; 1,80/2,03/2,27 de 2024 a 2026, antes marcados
    como extraordinários e agora dividendos normais (repetem-se todos os anos)."""
    r = {"ticker": "DRW3.DE", "nome": "Drägerwerk", "moeda": "EUR", "cambio_eur": 1.0, "preco": 60.0,
         "dividendo": {"ultimo": ultimo, "ultimo_data": data, "anterior": anterior, "anual": ultimo,
                       "ultimo_extraordinario": extra, "padrao": {"tipo": "regular"}},
         "imposto": {"taxa": 0.28}, "yield": {"liquido": y}, "armadilhas": [],
         "preco_justo_historico": 70.0, "preco_justo_pontuacao": "historico", "abaixo_preco_justo_historico": abaixo,
         "pagamento": {"atrasado": False, "esperado": None, "proxima_ex_anunciada": None, "data_pagamento": None}}
    if versao:
        r["versao_regras"] = versao
    return r


CTX_D = {"carteira": {"DRW3.DE": 10.0}, "favoritos": [], "escolhas": al.escolhas({"yield_limite": 0.02}), "ultimo_envio": None}


def test_drw3_reclassificacao_nao_gera_alertas():
    # noite 0: regras antigas (sem versão = 1): último normal 0,19 de 2023; o de 2026 era "extraordinário"
    n0 = drw3(None, 0.19, "2023-05-08", 0.19, "2026-05-11", False, 0.002)
    # noite 1: a ação não foi atualizada → resumo igual, sem alertas
    n1 = copy.deepcopy(n0)
    assert al.calcular({"DRW3.DE": n1}, {"DRW3.DE": n0}, CTX_D, HOJE) == []
    # noite 2: regras novas (versão 2): o "último" passa a 2,27 de 2026 (+1095%), o yield passa o limite e
    # a ação fica abaixo do justo — tudo só por causa da regra → nada é enviado
    n2 = drw3(2, 2.27, "2026-05-11", 2.03, None, True, 0.027)
    assert al.calcular({"DRW3.DE": n2}, {"DRW3.DE": n1}, CTX_D, HOJE) == []
    # noite 3: regra nova contra regra nova → continua sem alertas
    assert al.calcular({"DRW3.DE": copy.deepcopy(n2)}, {"DRW3.DE": n2}, CTX_D, HOJE) == []
    # em 2027 chega um pagamento novo: aumento face a 2,27
    n4 = drw3(2, 2.5, "2027-05-10", 2.27, None, True, 0.03)
    r = al.calcular({"DRW3.DE": n4}, {"DRW3.DE": n2}, CTX_D, dt.date(2027, 5, 11))
    assert [x["tipo"] for x in r] == ["dividendo_aumento"] and "+10,1%" in r[0]["titulo"]


def test_pagamento_novo_na_noite_da_mudanca_compara_com_a_base_certa():
    n0 = drw3(None, 0.19, "2023-05-08", 0.19, "2026-05-11", False, 0.002)
    # na mesma noite em que as regras mudam chega um pagamento realmente novo (2,50): compara-se com o
    # anterior segundo as regras novas (2,27), não com 0,19 das regras antigas
    n1 = drw3(2, 2.5, "2027-05-10", 2.27, None, True, 0.03)
    r = al.calcular({"DRW3.DE": n1}, {"DRW3.DE": n0}, CTX_D, dt.date(2027, 5, 11))
    assert [x["tipo"] for x in r] == ["dividendo_aumento"]  # sem abaixo_justo nem yield_alto (mudança de regra)
    assert "+10,1%" in r[0]["titulo"] and "antes 2,2700 €" in r[0]["texto"]
    # um corte real nessa noite também dispara
    n2 = drw3(2, 1.5, "2027-05-10", 2.27, None, False, 0.02)
    r = al.calcular({"DRW3.DE": n2}, {"DRW3.DE": n0}, CTX_D, dt.date(2027, 5, 11))
    assert [x["tipo"] for x in r] == ["dividendo_corte"]

