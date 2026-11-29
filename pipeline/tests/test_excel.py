"""Casos reais copiados do Excel (folha "Lista Ações", dados de 24/11/2026).

Confirma que as fórmulas novas dão os mesmos números que o Excel quando recebem
os mesmos dados de entrada.
"""
import datetime as dt

import pandas as pd
import pytest

from radar.calculos import pagamentos, precos, rendimento


def excel_data(n: int) -> dt.date:
    return dt.date(1899, 12, 30) + dt.timedelta(days=n)


HOJE = excel_data(46350)  # "Data atual" no Excel = 24/11/2026
USD_EUR = 0.9136  # folha "Valor Moedas"

# ticker, preço USD, último dividendo, pagamentos/ano, data último (série Excel),
# mín 52s, máx 52s, % Ano DY (Excel), Preço Justo EUR (Excel), 52 Semanas % (Excel), Dias p/ pagamento (Excel)
CASOS = [
    ("WHR", 25.87, 0.9, 4, 46080, 24.665, 94.82, 13.915732508697335, 54.816, 0.01717625258356499, 181),
    ("PSEC", 1.35, 0.035, 12, 46293, 1.22, 3.125, 31.111111111111114, 6.395200000000001, 0.06824146981627302, 27),
    ("EIX", 62.42, 0.878, 4, 46210, 51.1, 81.62, 5.6264017942967, 53.47605333333333, 0.3709043250327654, 48),
    ("AGD", 10.57, 0.12, 12, 46287, 10.03, 12.89, 13.623462630085147, 21.926399999999997, 0.18881118881118905, 33),
]


@pytest.mark.parametrize("t,preco,div,freq,ult,mn,mx,dy,justo,pos52,dias", CASOS)
def test_igual_ao_excel(t, preco, div, freq, ult, mn, mx, dy, justo, pos52, dias):
    datas = pd.to_datetime([excel_data(ult)])
    serie = pd.Series([div], index=datas)
    da = rendimento.dividendo_anual(serie, serie, freq, HOJE, "ultimo")
    anual_eur = da["anual"] * USD_EUR
    y = rendimento.yields(anual_eur, preco * USD_EUR, 0.30)
    assert y["bruto"] * 100 == pytest.approx(dy, rel=1e-9)  # % Ano DY
    assert precos.preco_justo(anual_eur, 0.06) == pytest.approx(justo, rel=1e-9)
    assert precos.posicao(preco, mn, mx) == pytest.approx(pos52, rel=1e-9)
    # O Excel calcula HOJE − esperado (positivo = atrasado); nós esperado − HOJE.
    prox = pagamentos.proximo_pagamento(excel_data(ult), freq, None, HOJE)
    assert prox["dias_para_pagamento"] == -dias


def test_whr_marcada_como_suspensa():
    # WHR: último dividendo em 27/02/2026, trimestral → 181 dias de atraso no Excel
    p = {"modo_atraso": "dias", "dias_atraso": 30, "percentagem_atraso": 0.5}
    assert pagamentos.esta_atrasado(-181, 91, p)


def test_imposto_simples_como_excel():
    # "Imposto por Ano" do Excel = 30% do valor por ano
    assert rendimento.taxa_imposto("United States", {"modo": "simples", "taxa_simples": 0.30})["taxa"] == 0.30
