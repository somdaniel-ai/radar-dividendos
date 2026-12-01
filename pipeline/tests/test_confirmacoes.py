"""Ano em aberto, pagamento extraordinário que preenche uma falta e confirmações à mão
(universo/confirmacoes.csv). Históricos reais (Yahoo) de cada ação."""
import copy
import datetime as dt

import pandas as pd
import pytest

from radar import alertas as al
from radar import universo as uni
from radar.analisar import analisar
from radar.calculos import padrao as pd_
from radar.parametros import PARAMETROS_PADRAO, VERSAO_REGRAS, parametros

P = parametros()
HOJE = dt.date(2026, 11, 30)

HIST = {
    # valores exatos do Yahoo (com menos casas decimais um dos rácios cai do outro lado do limite)
    "STAN.UK": [('1993-03-15', 2.6086001), ('1993-08-16', 1.505), ('1994-03-14', 3.3109002), ('1994-08-22', 1.8059001), ('1995-03-20', 4.6152), ('1995-08-21', 2.6086001), ('1996-03-11', 6.2205), ('1996-08-19', 3.4111998), ('1997-03-10', 8.2271), ('1997-08-18', 4.2139), ('1998-03-09', 10.634999), ('1998-08-17', 5.0165), ('1999-03-08', 11.6383), ('1999-08-16', 5.4178), ('2000-03-06', 12.9226), ('2000-08-14', 5.9636), ('2001-02-28', 14.2148), ('2001-08-08', 6.9714003), ('2002-02-27', 16.0529), ('2002-08-14', 7.4244), ('2003-02-26', 16.0047), ('2003-08-13', 7.5143003), ('2004-02-25', 16.4767), ('2004-08-11', 7.6131), ('2005-02-23', 36.0654), ('2005-08-17', 8.6236), ('2006-03-08', 19.9906), ('2006-08-16', 8.9447), ('2007-03-07', 20.2057), ('2007-08-15', 9.1421), ('2008-03-05', 22.7429), ('2008-08-13', 11.2057), ('2009-03-11', 29.0068), ('2009-08-12', 13.501699), ('2010-03-10', 30.099401), ('2010-08-11', 13.494299), ('2011-03-09', 26.9102), ('2011-08-10', 15.0574), ('2012-03-07', 33.4504), ('2012-08-08', 17.766499), ('2013-03-13', 38.6693), ('2013-08-14', 17.0258), ('2014-03-12', 32.286), ('2014-08-13', 17.0287), ('2015-03-12', 35.3735), ('2015-08-13', 8.9449005), ('2018-03-08', 7.8805), ('2018-08-09', 4.5975), ('2019-03-07', 11.5002), ('2019-08-08', 5.3667603), ('2021-03-04', 6.9001203), ('2021-08-12', 2.30004), ('2022-02-24', 6.9001203), ('2022-08-11', 3.06672), ('2023-02-23', 10.7335205), ('2023-08-10', 4.60008), ('2024-03-07', 16.100279), ('2024-08-08', 6.9001203), ('2025-03-27', 21.467041), ('2025-08-07', 9.430164), ('2026-03-19', 37.56732), ('2026-08-06', 15.640272)],
    "BREE.UK": [('2021-08-12', 2.5), ('2022-04-21', 5.5), ('2022-08-25', 3.5), ('2023-04-06', 7.0), ('2023-10-12', 4.0), ('2024-04-04', 9.5), ('2024-09-26', 4.5), ('2025-04-03', 10.0), ('2025-10-02', 4.75), ('2026-05-28', 10.25), ('2026-10-01', 5.0)],
    "ATG.PL": [('2021-06-04', 0.15), ('2022-06-02', 0.2), ('2022-12-02', 0.08), ('2023-06-30', 0.18), ('2023-12-13', 0.08), ('2024-05-29', 0.18), ('2024-12-03', 0.08), ('2025-06-04', 0.18), ('2026-05-29', 0.27)],
    "HST.US": [('2022-03-30', 0.03), ('2022-06-29', 0.06), ('2022-09-29', 0.12), ('2022-12-29', 0.32), ('2023-03-30', 0.12), ('2023-06-29', 0.15), ('2023-09-28', 0.18), ('2023-12-28', 0.45), ('2024-03-27', 0.2), ('2024-06-28', 0.2), ('2024-09-30', 0.2), ('2024-12-31', 0.3), ('2025-03-31', 0.2), ('2025-06-30', 0.2), ('2025-09-30', 0.2), ('2025-12-31', 0.35), ('2026-03-31', 0.2), ('2026-06-30', 0.92), ('2026-09-30', 0.2)],
    "BOL.FR": [('2021-06-10', 0.04), ('2021-09-01', 0.02), ('2022-06-09', 0.04), ('2022-08-30', 0.02), ('2023-07-04', 0.04), ('2023-09-05', 0.02), ('2024-06-25', 0.05), ('2024-09-03', 0.02), ('2025-06-10', 0.06), ('2025-09-26', 0.02), ('2026-06-23', 1.56)],
    "GFI.US": [('2021-03-11', 0.218), ('2021-09-09', 0.138), ('2022-03-10', 0.174), ('2022-09-15', 0.178), ('2023-03-16', 0.243), ('2023-09-07', 0.171), ('2024-03-14', 0.219), ('2024-09-13', 0.169), ('2025-03-14', 0.375), ('2026-03-13', 1.442), ('2026-09-11', 1.014)],
    "IQQY.DE": [('2021-02-11', 0.0594), ('2021-05-13', 0.2725), ('2021-08-12', 0.1978), ('2021-11-11', 0.1451), ('2022-02-11', 0.0676), ('2022-05-12', 0.3116), ('2022-08-11', 0.2784), ('2022-11-17', 0.1188), ('2023-02-16', 0.0926), ('2023-05-19', 0.3373), ('2023-08-17', 0.3064), ('2023-11-16', 0.1201), ('2024-02-15', 0.0898), ('2024-05-16', 0.3777), ('2024-08-16', 0.3166), ('2024-11-14', 0.1205), ('2025-02-13', 0.0964), ('2025-05-15', 0.3738), ('2025-08-14', 0.3462), ('2025-11-13', 0.1193), ('2026-02-19', 0.0967), ('2026-05-21', 0.4272), ('2026-08-20', 0.334), ('2026-11-19', 0.1474)],
    "TM.US": [('2021-03-30', 2.45), ('2021-09-29', 2.098), ('2022-03-30', 2.203), ('2022-09-29', 1.762), ('2023-03-30', 2.496), ('2023-09-28', 2.003), ('2024-03-27', 2.861), ('2024-09-30', 2.601), ('2025-03-31', 3.457)],
    "IF.IT": [('2021-10-18', 1.1), ('2022-05-23', 0.95), ('2022-11-21', 1.0), ('2023-05-22', 0.4), ('2023-11-20', 1.2), ('2024-05-20', 0.9), ('2024-11-18', 1.2), ('2025-05-19', 0.92), ('2025-11-24', 1.2), ('2026-05-18', 0.92)],
}


def linha(t, tipo, data, valor=None, estado="", verificado="2026-11-30"):
    return {"ticker_xtb": t, "tipo": tipo, "data": data, "valor": valor, "estado": estado,
            "verificado_em": verificado, "fonte": "https://exemplo.org/comunicado", "nota": ""}


def correr(t, hoje=HOJE, conf=None, extras=None, mais=()):
    lista = [x for x in HIST[t] + list(mais) if x[0] <= hoje.isoformat()]
    div = pd.Series([v for _, v in lista], index=pd.to_datetime([d for d, _ in lista])).sort_index()
    idx = pd.bdate_range("2019-01-02", hoje.isoformat())
    df = pd.DataFrame({"high": 21.0, "low": 19.0, "close": 20.0, "adjclose": 20.0}, index=idx)
    perfil = {"nome": t, "moeda": "EUR", "pais": "Portugal", "preco": 20.0}
    base = {"ticker_xtb": t, "ticker_yahoo": t, "tipo": "ACAO"}
    return analisar(base, df, div, perfil, 1.0, hoje, P, extras, None, None, conf)


def hist(r):
    return {h["data"]: h for h in r["detalhe"]["historico_dividendos"]}


def codigos(r):
    return [a["codigo"] for a in r["resumo"]["avisos"]]


# ——— a lista à mão ———

def test_lista_real_e_valida_e_tem_fonte_em_cada_linha():
    linhas = uni.ler_csv(uni.PASTA / "confirmacoes.csv")
    sufixos = uni.ler_sufixos()
    assert linhas, "confirmacoes.csv vazio"
    for r in linhas:
        assert uni.validar_confirmacao(r, sufixos) is None, r
        assert r["fonte"].startswith("https://") and r["verificado_em"]
    assert sum(len(x) for x in uni.ler_confirmacoes().values()) == len(linhas)


@pytest.mark.parametrize("muda,erro", [
    ({"tipo": "talvez"}, "tipo desconhecido"),
    ({"data": "30/11/2026"}, "data inválida"),
    ({"verificado_em": ""}, "verificado_em inválida"),
    ({"fonte": ""}, "falta a fonte"),
    ({"ticker_xtb": "XPTO"}, "ticker inválido"),
    ({"ticker_xtb": "XPTO.ZZ"}, "sufixo desconhecido"),
    ({"valor": "abc"}, "valor inválido"),
    ({"tipo": "a_ser_comprada", "estado": "talvez"}, "estado da compra"),
    ({"tipo": "calendario", "valor": "5"}, "valor inválido"),
])
def test_linha_errada_e_apanhada(muda, erro):
    r = {"ticker_xtb": "TM.US", "tipo": "pago", "data": "2026-03-31", "valor": "3.13", "estado": "",
         "verificado_em": "2026-11-30", "fonte": "https://exemplo.org", "nota": "", **muda}
    assert erro in (uni.validar_confirmacao(r, uni.ler_sufixos()) or "")


def test_linha_errada_nao_para_a_leitura(tmp_path):
    (tmp_path / "sufixos.csv").write_text("sufixo_xtb,sufixo_yahoo,pais\n.US,,EUA\n", encoding="utf-8")
    (tmp_path / "confirmacoes.csv").write_text(
        "ticker_xtb,tipo,data,valor,estado,verificado_em,fonte,nota\n"
        "TM.US,pago,2026-03-31,3.13,,2026-11-30,https://x.org,\n"
        "TM.US,inventado,2026-03-31,3.13,,2026-11-30,https://x.org,\n"
        "XX.ZZ,pago,2026-03-31,3.13,,2026-11-30,https://x.org,\n", encoding="utf-8")
    c = uni.ler_confirmacoes(tmp_path)
    assert list(c) == ["TM.US"] and len(c["TM.US"]) == 1


# ——— pagamento marcado como extraordinário que preenche uma falta ———

def test_stan_final_que_subiu_65_por_cento_conta_como_final():
    r = correr("STAN.UK")
    assert r["resumo"]["dividendo"]["anual"] == pytest.approx(37.56732 + 15.640272, rel=1e-4)
    h = hist(r)["2026-03-19"]
    assert not h["extraordinario"] and h["preenche_falta"]


def test_bree_final_que_mudou_55_dias_de_data():
    r = correr("BREE.UK")
    assert r["resumo"]["dividendo"]["padrao"]["tipo"] == "intercalar_final"
    assert r["resumo"]["dividendo"]["anual"] == pytest.approx(15.25)
    assert hist(r)["2026-05-28"]["preenche_falta"]


def test_hst_especial_junto_ao_normal():
    # com a parte especial declarada à mão (0,72) e sem ela (a regra divide: normal = homólogo 0,20)
    for extras in ({"2026-06-30": 0.72}, None):
        r = correr("HST.US", extras=extras)
        assert r["resumo"]["dividendo"]["anual"] == pytest.approx(0.2 + 0.2 + 0.2 + 0.35)
        assert hist(r)["2026-06-30"]["parte_extraordinaria"] == pytest.approx(0.72)


def test_bol_especial_de_1_50_com_o_saldo_de_0_06():
    r = correr("BOL.FR", extras={"2026-06-23": 1.50})
    assert hist(r)["2026-06-23"]["parte_extraordinaria"] == pytest.approx(1.50)
    assert r["resumo"]["dividendo"]["anual"] <= 0.08 + 1e-9  # nunca o especial no dividendo anual


def test_iqqy_pico_do_etf_conta_como_o_pagamento_de_agosto():
    r = correr("IQQY.DE")
    assert r["resumo"]["dividendo"]["anual"] == pytest.approx(0.0967 + 0.4272 + 0.334 + 0.1474, rel=1e-4)


def test_cada_pagamento_preenche_so_uma_falta_e_cada_falta_uma_vez():
    lg = [{"homologo": "2025-04-01", "valor_homologo": 1.0, "prevista": "2026-04-01", "estado": "excluido"},
          {"homologo": "2025-05-15", "valor_homologo": 1.0, "prevista": "2026-05-15", "estado": "excluido"}]
    # um só pagamento perto das duas faltas: preenche só a mais próxima
    assert pd_.preencher_faltas(lg, [(dt.date(2026, 4, 5), 1.5)], P["padrao"]) == [(dt.date(2026, 4, 5), 1.5)]
    # dois pagamentos perto da mesma falta: só o mais perto a preenche (o outro preenche a outra, se perto)
    out = pd_.preencher_faltas(lg[:1], [(dt.date(2026, 4, 3), 1.2), (dt.date(2026, 4, 20), 1.3)], P["padrao"])
    assert out == [(dt.date(2026, 4, 3), 1.2)]
    # acima de 2× o homólogo: só a parte normal (o homólogo) conta
    assert pd_.preencher_faltas(lg[:1], [(dt.date(2026, 4, 3), 5.0)], P["padrao"]) == [(dt.date(2026, 4, 3), 1.0)]
    # um "não pago" confirmado nunca é preenchido
    assert pd_.preencher_faltas([{**lg[0], "estado": "nao_pago"}], [(dt.date(2026, 4, 3), 1.2)], P["padrao"]) == []


# ——— confirmações à mão ———

def test_atg_passou_a_um_pagamento_por_ano():
    sem = correr("ATG.PL")
    conf = [linha("ATG.PL", "pago", "2026-05-29", 0.27), linha("ATG.PL", "calendario", "2026-05-26", 1)]
    r = correr("ATG.PL", conf=conf)
    # 0,27 por ano (nem 0,18 × 2 nem 0,27 × 2) e sem duplicar o pagamento que o Yahoo já tem
    assert r["resumo"]["dividendo"]["anual"] == pytest.approx(0.27)
    assert r["resumo"]["pagamentos_ano"] == 1 and not r["resumo"]["pagamento"]["atrasado"]
    assert hist(r)["2026-05-29"]["confirmado"] == "yahoo" and not hist(r)["2026-05-29"]["extraordinario"]
    assert len(r["detalhe"]["historico_dividendos"]) == len(sem["detalhe"]["historico_dividendos"])
    # sem as linhas: a regra do preenchimento já dá 0,27, mas a ação continua com 2 pagamentos/ano
    # (o adiantamento de dezembro fica "em falta" todos os anos)
    assert sem["resumo"]["pagamentos_ano"] == 2


def test_gfi_partes_normal_e_especial_e_intercalar_que_falta_no_yahoo():
    conf = [linha("GFI.US", "pago", "2025-09-12", 0.402), linha("GFI.US", "pago", "2026-03-13", 1.1599),
            linha("GFI.US", "pago", "2026-09-11", 1.014)]
    r = correr("GFI.US", conf=conf, extras={"2026-03-13": 0.2821})
    h = hist(r)
    assert h["2025-09-12"]["confirmado"] == "a_mao" and h["2025-09-12"]["valor"] == pytest.approx(0.402)
    assert h["2026-03-13"]["parte_extraordinaria"] == pytest.approx(0.2821)
    assert not h["2026-09-11"]["extraordinario"]
    assert not r["resumo"]["pagamento"]["atrasado"]


def test_tm_confirmado_a_mao_e_sem_duplicado_quando_o_yahoo_o_mostrar():
    conf = [linha("TM.US", "pago", "2025-09-30", 2.8673), linha("TM.US", "pago", "2026-03-31", 3.1341)]
    r = correr("TM.US", conf=conf)
    h = hist(r)
    assert h["2025-09-30"]["confirmado"] == "a_mao" and h["2026-03-31"]["confirmado"] == "a_mao"
    n = len(r["detalhe"]["historico_dividendos"])
    # o Yahoo passa a mostrar o de setembro (com 1 dia de diferença): conta o do Yahoo, uma só vez
    r2 = correr("TM.US", conf=conf, mais=[("2025-10-01", 2.86)])
    h2 = hist(r2)
    assert len(r2["detalhe"]["historico_dividendos"]) == n
    assert "2025-09-30" not in h2 and h2["2025-10-01"]["confirmado"] == "yahoo"


# ——— ano em aberto ———

def test_ano_em_aberto_dura_90_dias_e_o_nivel_fica_como_estava():
    # IF.IT: o intercalar de novembro de 2026 não aparece
    dez = correr("IF.IT", hoje=dt.date(2026, 12, 20))["resumo"]
    jan = correr("IF.IT", hoje=dt.date(2027, 1, 5))["resumo"]
    assert jan["ano_em_aberto"] == {"ano": 2026, "ate": "2027-02-22", "prevista": "2026-11-24"}
    assert jan["ano_referencia"] == 2026 and "2026" not in jan["valores_anuais"]
    assert jan["nivel"]["nivel"] == dez["nivel"]["nivel"]
    assert jan["consistencia"]["anos_sem_corte"] == dez["consistencia"]["anos_sem_corte"]
    assert "ano_em_aberto" in [a["codigo"] for a in jan["avisos"]]
    # passado o prazo, 2026 conta (com o pagamento em falta)
    mar = correr("IF.IT", hoje=dt.date(2027, 2, 23))["resumo"]
    assert mar["ano_em_aberto"] is None and mar["ano_referencia"] == 2027 and "2026" in mar["valores_anuais"]


def test_atraso_no_ano_em_aberto_da_nivel_0_e_volta_quando_o_pagamento_aparece():
    antes = correr("IF.IT", hoje=dt.date(2026, 11, 1))["resumo"]["nivel"]["nivel"]
    assert antes > 0
    jan = correr("IF.IT", hoje=dt.date(2027, 1, 5))["resumo"]
    assert jan["pagamento"]["atrasado"] and jan["nivel"]["nivel"] == 0
    assert "Nível 0 por atraso" in jan["nivel"]["motivos"][0] and "falha nos dados" in jan["nivel"]["motivos"][0]
    txt = next(a["texto"] for a in jan["avisos"] if a["codigo"] == "ano_em_aberto")
    assert "nível 0 por atraso" in txt and "volta ao normal quando o pagamento aparecer" in txt
    # o pagamento chega atrasado (10/01/2027): volta ao nível de antes e o ano deixa de estar em aberto
    fev = correr("IF.IT", hoje=dt.date(2027, 1, 15), mais=[("2027-01-10", 1.2)])["resumo"]
    assert not fev["pagamento"]["atrasado"] and fev["ano_em_aberto"] is None
    assert fev["nivel"]["nivel"] == antes


def test_suspensao_confirmada_conta_logo():
    r = correr("IF.IT", hoje=dt.date(2027, 1, 5), conf=[linha("IF.IT", "suspenso", "2026-11-12")])
    s = r["resumo"]
    assert s["ano_em_aberto"] is None and s["ano_referencia"] == 2027
    assert s["dividendo"]["anual"] == 0 and s["nivel"]["nivel"] == 0
    assert "dividendo_suspenso" in codigos(r) and "suspenso" in s["nivel"]["motivos"][0]


def test_nao_pago_confirmado_conta_logo():
    r = correr("IF.IT", hoje=dt.date(2027, 1, 5), conf=[linha("IF.IT", "nao_pago", "2026-11-23")])
    s = r["resumo"]
    assert s["ano_em_aberto"] is None and s["ano_referencia"] == 2027
    assert [x["estado"] for x in s["dividendo"]["padrao"]["lugares"]][0] == "nao_pago"


def test_empresa_a_ser_comprada():
    em_curso = [linha("IF.IT", "a_ser_comprada", "2026-10-01", estado="em_curso")]
    r = correr("IF.IT", hoje=dt.date(2027, 3, 1), conf=em_curso)
    s = r["resumo"]
    assert s["aquisicao"]["estado"] == "em_curso" and "a_ser_comprada" in codigos(r)
    assert s["ano_em_aberto"]["ate"] is None  # em aberto enquanto a compra estiver em curso
    assert "Empresa a ser comprada: o dividendo pode acabar." in [a["texto"] for a in s["avisos"] if a["codigo"] == "a_ser_comprada"][0]
    # compra cancelada: volta ao normal
    r2 = correr("IF.IT", hoje=dt.date(2027, 3, 1), conf=em_curso + [linha("IF.IT", "a_ser_comprada", "2026-12-01", estado="cancelada")])
    assert r2["resumo"]["aquisicao"] is None and "a_ser_comprada" not in codigos(r2)


def test_linhas_por_rever_avisam():
    # 6 meses sem revisão
    r = correr("IF.IT", hoje=dt.date(2027, 1, 5), conf=[linha("IF.IT", "nao_pago", "2026-11-23", verificado="2026-06-01")])
    assert "confirmacao_rever" in codigos(r)
    # suspensão e depois um pagamento novo: a suspensão deixa de valer e a linha fica por rever
    r = correr("IF.IT", conf=[linha("IF.IT", "suspenso", "2025-12-01")])
    assert "dividendo_suspenso" not in codigos(r) and "confirmacao_rever" in codigos(r)
    assert r["resumo"]["dividendo"]["anual"] > 0


# ——— versão 3 das regras: sem alertas na noite da mudança ———

def resumo(versao, ultimo, data, abaixo, y, extra=None, anterior=None):
    r = {"ticker": "STAN.UK", "nome": "Standard Chartered", "moeda": "GBp", "cambio_eur": 0.0115, "preco": 1200.0,
         "dividendo": {"ultimo": ultimo, "ultimo_data": data, "anterior": anterior, "anual": 53.2,
                       "ultimo_extraordinario": extra, "padrao": {"tipo": "intercalar_final", "homologo_ultimo": 9.43}},
         "imposto": {"taxa": 0.28}, "yield": {"liquido": y}, "armadilhas": [],
         "preco_justo_historico": 1300.0, "preco_justo_pontuacao": "historico", "abaixo_preco_justo_historico": abaixo,
         "pagamento": {"atrasado": False, "esperado": None, "proxima_ex_anunciada": None, "data_pagamento": None}}
    if versao:
        r["versao_regras"] = versao
    return r


def test_versao_3_sem_alertas_na_noite_da_mudanca():
    assert VERSAO_REGRAS == 3
    ctx = {"carteira": {"STAN.UK": 10.0}, "favoritos": [], "escolhas": al.escolhas({"yield_limite": 0.015}), "ultimo_envio": None}
    v2 = resumo(2, 15.64, "2026-08-06", False, 0.011, extra="2026-03-19")
    v3 = resumo(3, 15.64, "2026-08-06", True, 0.019)  # o final de março passou a contar: justo e yield mudam
    assert al.calcular({"STAN.UK": v3}, {"STAN.UK": v2}, ctx, HOJE) == []
    # ação não atualizada nessa noite (fica na versão 2) e atualizada na seguinte: também nada
    assert al.calcular({"STAN.UK": copy.deepcopy(v2)}, {"STAN.UK": v2}, ctx, HOJE) == []
    assert al.calcular({"STAN.UK": v3}, {"STAN.UK": copy.deepcopy(v2)}, ctx, HOJE + dt.timedelta(days=1)) == []
    assert al.calcular({"STAN.UK": copy.deepcopy(v3)}, {"STAN.UK": v3}, ctx, HOJE + dt.timedelta(days=2)) == []


def test_parametros_novos():
    pd0 = PARAMETROS_PADRAO["padrao"]
    assert pd0["prazo_ano_aberto"] == 90 and pd0["preencher_dias"] == 60 and pd0["preencher_fator"] == 2.0
    assert PARAMETROS_PADRAO["confirmacoes"] == {"dias_mesmo_pagamento": 10, "dias_rever": 180}
