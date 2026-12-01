"""Junta todos os cálculos para um instrumento (sem acesso à internet)."""
from __future__ import annotations

import datetime as dt
import math

import pandas as pd

from . import qualidade, recorrencia
from .calculos import categoria, consistencia, frequencia, padrao, pagamentos, pontuacao, precos, rendimento
from .parametros import PARAMETROS_PADRAO, VERSAO_REGRAS


def _r(x, n=6):
    """Arredonda para o JSON (e troca NaN por None)."""
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), n)


def _data(d) -> str | None:
    if d is None or (isinstance(d, float) and math.isnan(d)):
        return None
    return pd.Timestamp(d).date().isoformat()


def _extras_manuais(div: pd.Series, extras: dict[str, float] | None) -> pd.Series:
    """Parte extraordinária declarada à mão de cada pagamento (aceita ±5 dias de diferença)."""
    parte = pd.Series(0.0, index=div.index)
    for d, v in (extras or {}).items():
        if len(div) == 0:
            break
        ts = pd.Timestamp(d)
        perto = div.index[abs((div.index - ts).days) <= 5]
        if len(perto):
            alvo = perto[abs((perto - ts).days).argmin()]
            parte[alvo] = min(v, float(div[alvo]))
    return parte


def analisar(base: dict, df_precos: pd.DataFrame, dividendos: pd.Series, perfil: dict,
             cambio_eur: float | None, hoje: dt.date, p: dict,
             extras_manuais: dict[str, float] | None = None, cotacao_xtb: dict | None = None,
             rejeitados: list[str] | None = None, confirmacoes: list[dict] | None = None) -> dict:
    """Calcula todas as métricas de um instrumento.

    `base` tem a identificação vinda do universo (ticker_xtb, ticker_yahoo, nome, tipo).
    `cambio_eur` = quantos EUR vale 1 unidade da moeda do instrumento (GBp já dividido por 100).
    `extras_manuais` = {data: valor} da parte extraordinária de pagamentos (extraordinarios.csv).
    `cotacao_xtb` = cotação da linha que existe na XTB quando os dados de rendimento vêm de
    outra bolsa (ex.: BCE.US em USD, com dados de BCE.TO): {'simbolo','preco','moeda','variacao_dia','cambio_eur'}.
    `confirmacoes` = linhas de confirmacoes.csv desta ação (pagamentos que o Yahoo não mostra,
    "não pago", suspensão, empresa a ser comprada, mudança de calendário).
    Devolve {'resumo': {...}, 'detalhe': {...}}.
    """
    pf, pp, pc, pt = p["frequencia"], p["preco"], p["consistencia"], p["pontuacao"]
    ppd = p.get("padrao") or PARAMETROS_PADRAO["padrao"]
    pcf = p.get("confirmacoes") or PARAMETROS_PADRAO["confirmacoes"]
    conf = _confirmacoes_por_tipo(confirmacoes, hoje)
    avisos = []

    div = frequencia.limpar_dividendos(dividendos)
    # 0) pagamentos confirmados à mão: entram uma só vez (se o Yahoo já o tiver, conta o do Yahoo)
    div, confirmados = _juntar_confirmados(div, conf["pago"], pcf["dias_mesmo_pagamento"])
    # 1) extras declarados à mão: separa a parte extra do pagamento
    parte_manual = _extras_manuais(div, extras_manuais)
    base_div = (div - parte_manual)
    base_div = base_div[base_div > 1e-9]
    # 2) extras pelo valor (> 2× a mediana dos vizinhos)
    extra = frequencia.marcar_extraordinarios(base_div, pf["fator_extraordinario"], pf["janela_extraordinario"],
                                             pf.get("repeticao_extraordinario", 1.5))
    # 3) extras pela contagem (pagamentos a mais num ano, fora do ritmo)
    if pf.get("extra_por_contagem", True):
        cand = base_div[~extra]
        f0 = frequencia.detetar_frequencia(cand, pf)
        por_contagem = frequencia.marcar_excesso_no_ano(cand, f0["pagamentos_ano"], f0["mediana_intervalo"],
                                                        pf["fracao_intervalo_fora_ritmo"])
        extra = extra | por_contagem.reindex(extra.index, fill_value=False)
    # um pagamento confirmado à mão como normal nunca é extraordinário
    for d in confirmados:
        if d in extra.index:
            extra[d] = False
    normais = base_div[~extra] if pf["excluir_extraordinarios"] else div
    freq = _calendario(frequencia.detetar_frequencia(normais, pf), conf["calendario"])

    # 4) intercalar e final: um pagamento marcado como extraordinário que cai perto de um pagamento em
    # falta preenche-o (ex.: final que subiu muito, especial pago junto com o normal, ETF com pico)
    prox_ex_d = pd.Timestamp(perfil["proxima_ex"]).date() if perfil.get("proxima_ex") else None
    if prox_ex_d and len(normais) and prox_ex_d <= normais.index[-1].date():
        prox_ex_d = None  # o Yahoo repete muitas vezes a data ex do último pagamento: não é nova
    nao_pagos = [dt.date.fromisoformat(x["data"]) for x in conf["nao_pago"]]
    parte_dividida = pd.Series(0.0, index=base_div.index)
    preenchidos: list[dt.date] = []
    if pf["excluir_extraordinarios"] and extra.any():
        pre = padrao.avaliar([(d.date(), float(v)) for d, v in normais.items()], freq["pagamentos_ano"], hoje,
                             prox_ex_d, ppd, nao_pagos)
        if pre["tipo"] == padrao.PADRAO:
            cand = [(d.date(), float(v)) for d, v in base_div[extra].items()]
            for d, normal in padrao.preencher_faltas(pre["lugares"], cand, ppd):
                ts = pd.Timestamp(d)
                extra[ts] = False
                parte_dividida[ts] = max(0.0, float(base_div[ts]) - normal)
                base_div[ts] = normal
                preenchidos.append(d)
            if preenchidos:
                normais = base_div[~extra]
                freq = _calendario(frequencia.detetar_frequencia(normais, pf), conf["calendario"])
    # parte extraordinária de cada pagamento (para o histórico e para o TTM)
    parte_extra = parte_manual.add(base_div[extra], fill_value=0.0).add(parte_dividida[parte_dividida > 0],
                                                                         fill_value=0.0).reindex(div.index, fill_value=0.0)
    tem_extra = parte_extra > 1e-9

    cat = categoria.detetar_categoria(base.get("tipo"), perfil.get("tipo_yahoo"),
                                      perfil.get("industria_original", perfil.get("industria")),
                                      perfil.get("descricao"), perfil.get("nome") or base.get("nome"))
    if cat == "CEF":
        avisos.append({"codigo": "devolucao_capital", "texto": categoria.AVISO_CEF})

    # preço confirmado com o último fecho (o Yahoo às vezes dá uma cotação parada há anos)
    q = p.get("qualidade") or PARAMETROS_PADRAO["qualidade"]
    cotacao = None if perfil.get("preco_sem_hora") else perfil.get("preco")
    vp = qualidade.validar_preco(cotacao, perfil.get("hora_cotacao"), df_precos, q)
    if cotacao is None and perfil.get("preco") is not None and vp["fecho"] is None:
        vp["preco"] = perfil.get("preco")  # sem histórico: fica o que houver
    preco = vp["preco"]
    var_dia = vp["variacao_dia"] if vp["estado"] != "ok" else perfil.get("variacao_dia")
    if vp["nota"]:
        avisos.append({"codigo": "preco_" + vp["estado"], "texto": vp["nota"]})
    fx = cambio_eur
    preco_eur = preco * fx if (preco is not None and fx) else None

    da = rendimento.dividendo_anual(normais, div, freq["pagamentos_ano"], hoje,
                                    p["rendimento"]["metodo_dividendo_anual"])
    # pagamentos que não se repetem (dividendo especial, (re)começou a pagar): não se anualizam
    desde_precos = df_precos.index[0].date() if (df_precos is not None and len(df_precos)) else None
    rec = recorrencia.avaliar(div, desde_precos, hoje, p.get("recorrencia") or PARAMETROS_PADRAO["recorrencia"])
    if not rec["anualizar"]:
        da["anual"] = 0.0
    if rec["texto"]:
        avisos.append({"codigo": "recorrencia_" + rec["estado"], "texto": rec["texto"]})
    # dividendo intercalar e final (valores diferentes, sempre pela mesma ordem): ver calculos/padrao.py
    pag_lista = [(d.date(), float(v)) for d, v in normais.items()]
    pdr = padrao.avaliar(pag_lista, freq["pagamentos_ano"], hoje, prox_ex_d, ppd, nao_pagos) if rec["anualizar"]         else padrao.avaliar([], 0, hoje, None, ppd)
    e_padrao = pdr["tipo"] == padrao.PADRAO
    anual_regra_antiga = da["anual"]
    if e_padrao:
        # soma dos homólogos (com corte recente, sem crescimento); com um pagamento por confirmar,
        # a regra nova não pode fazer a ação subir (fica o menor dos dois)
        da["anual"] = min(pdr["anual"], anual_regra_antiga) if pdr["por_confirmar"] else pdr["anual"]
        da["metodo_usado"] = "padrao"
        avisos.extend(_avisos_padrao(pdr, moeda=perfil.get("moeda"), dias_excluir=ppd["dias_excluir"]))
    if pdr.get("mudou_em") and (hoje - pdr["mudou_em"]).days <= ppd["dias_aviso_mudanca"]:
        antes = "intercalar e final" if pdr["tipo_anterior"] == padrao.PADRAO else "pagamentos regulares"
        agora = "intercalar e final" if e_padrao else "pagamentos regulares"
        avisos.append({"codigo": "padrao_mudou", "texto": (
            f"Desde {pdr['mudou_em'].strftime('%d/%m/%Y')} a previsão do dividendo usa a regra de {agora} "
            f"(antes: {antes}). Dividendo anual com a regra antiga: {anual_regra_antiga:.4g}; "
            f"com a regra atual: {da['anual']:.4g}.")})
    # confirmações à mão: suspensão, empresa a ser comprada, linhas por rever
    ult_normal = normais.index[-1].date() if len(normais) else None
    susp = _suspensao(conf["suspenso"], ult_normal)
    if susp:
        da["anual"] = 0.0
        avisos.append({"codigo": "dividendo_suspenso", "texto": (
            f"Dividendo suspenso desde {_dmy(susp['data'])} (confirmado à mão: {susp.get('nota') or susp['fonte']}). "
            "O dividendo anual conta como 0 até haver um pagamento novo.")})
    compra = conf["a_ser_comprada"][-1] if conf["a_ser_comprada"] else None
    compra = compra if compra and compra["estado"] != "cancelada" else None
    if compra:
        estado = "concluída" if compra["estado"] == "concluida" else "em curso"
        avisos.append({"codigo": "a_ser_comprada", "texto": " ".join(x for x in (
            "Empresa a ser comprada: o dividendo pode acabar.", compra.get("nota") or "",
            f"(estado: {estado}; verificado a {_dmy(compra['verificado_em'])}).",
            "Fica fora do ranking e das sugestões.") if x)})
    rever = _confirmacoes_a_rever(conf, normais, hoje, pcf["dias_rever"], ppd.get("preencher_dias", 60))
    if rever:
        avisos.append({"codigo": "confirmacao_rever", "texto": "Confirmação à mão por rever: " + "; ".join(rever) + "."})
    anual_eur = da["anual"] * fx if fx else None
    imposto = rendimento.taxa_imposto(perfil.get("pais"), p["impostos"])
    y = rendimento.yields(anual_eur or 0.0, preco_eur, imposto["taxa"])
    if not imposto["conhecida"]:
        avisos.append({"codigo": "imposto_pais", "texto": f"Sem taxa de retenção definida para "
                       f"{perfil.get('pais') or 'este país'}: foi usado só o imposto português."})

    # cotação na XTB (para a carteira): igual à principal, exceto quando os dados vêm de outra bolsa
    # (se a cotação dessa outra linha for mais antiga do que o último fecho, usa-se a principal)
    cx_antiga = False
    if cotacao_xtb and cotacao_xtb.get("preco") is not None:
        h = qualidade._data(cotacao_xtb.get("hora_cotacao"))
        df_ = qualidade._data(vp["data_fecho"])
        cx_antiga = bool(df_ and h and (df_ - h).days > q.get("dias_aviso_cotacao_antiga", 3))
    if cotacao_xtb and cotacao_xtb.get("preco") is not None and not cx_antiga:
        cx = {k: v for k, v in cotacao_xtb.items() if k != "hora_cotacao"}
    else:
        # na Carteira conta o último fecho confirmado: num "preço duvidoso", o preço prudente (o mais
        # alto, para o ranking) mostraria um lucro a mais
        duv = vp["estado"] == "duvidoso" and vp["fecho"] is not None
        cx = {"simbolo": base["ticker_yahoo"], "preco": vp["fecho"] if duv else preco, "moeda": perfil.get("moeda"),
              "variacao_dia": None if duv else var_dia, "cambio_eur": fx}
        if duv:
            cx["nota"] = "Preço duvidoso: a carteira usa o último fecho confirmado."
        if cx_antiga:
            avisos.append({"codigo": "preco_xtb_antigo", "texto": (
                f"A cotação da linha da XTB ({cotacao_xtb.get('simbolo')}) no Yahoo é antiga: "
                f"usado o preço de {base['ticker_yahoo']}.")})
    cx["preco_eur"] = cx["preco"] * cx["cambio_eur"] if (cx.get("preco") is not None and cx.get("cambio_eur")) else None

    justo = precos.preco_justo(da["anual"], pp["yield_alvo"])
    justo_eur = justo * fx if (justo and fx) else None
    # preço justo histórico: dividendo anual ÷ yield médio da própria ação nos últimos N anos
    yh = precos.yields_historicos(df_precos, normais, pf, hoje)
    # no intercalar e final o "último × n" oscila: usa-se sempre a série dos 12 meses
    ymed, anos_usados = precos.yield_medio(yh, "ttm" if e_padrao else p["rendimento"]["metodo_dividendo_anual"],
                                           freq["pagamentos_ano"], pp["anos_media_yield"])
    justo_h = da["anual"] / ymed if (ymed and da["anual"]) else None
    justo_h_eur = justo_h * fx if (justo_h and fx) else None
    usar_hist = pp.get("preco_justo_pontuacao", "historico") == "historico" and justo_h_eur is not None
    justo_pont_eur = justo_h_eur if usar_hist else justo_eur

    # possíveis extraordinários (avisos a confirmar), sem os já declarados ou rejeitados
    ja_decididos = list((extras_manuais or {}).keys()) + list(rejeitados or [])         + [d.date().isoformat() for d in confirmados] + [d.isoformat() for d in preenchidos]
    suspeitos = [s for s in frequencia.suspeitos_extraordinarios(normais, hoje.year, pf, freq["pagamentos_ano"])
                 if not any(abs((pd.Timestamp(s["data"]) - pd.Timestamp(x)).days) <= 5 for x in ja_decididos)]
    if suspeitos:
        avisos.append({"codigo": "possivel_extra", "texto": (
            f"{len(suspeitos)} possível(eis) dividendo(s) extraordinário(s), a confirmar "
            f"(último: {suspeitos[-1]['data']}). Confirme ou rejeite nas Definições.")})
    ext = precos.extremos(df_precos, hoje)
    pos = precos.posicoes(preco, ext, pp["usar_precos_ajustados"])
    var12 = precos.variacao_12m(df_precos, hoje)

    ultima = normais.index[-1].date() if len(normais) else None
    prox = pagamentos.proximo_pagamento(ultima, freq["pagamentos_ano"], freq["mediana_intervalo"], hoje)
    prox_ex = perfil.get("proxima_ex")
    atrasado = pagamentos.esta_atrasado(prox["dias_para_pagamento"], freq["mediana_intervalo"],
                                        p["pagamentos"], prox_ex, hoje)
    tend = padrao.tendencia(pag_lista, p["pagamentos"]["tolerancia_igual"]) if e_padrao         else pagamentos.tendencia(normais, p["pagamentos"]["tolerancia_igual"])

    # contagem por ano civil: no intercalar e final, um pagamento que escorregou para o ano ao lado
    # volta ao seu ano (só nesta contagem; ver padrao.mover_escorregados)
    escorregados = []
    normais_anos = normais
    if e_padrao:
        movida, escorregados = padrao.mover_escorregados(pag_lista, freq["pagamentos_ano"], ppd, hoje)
        if escorregados:
            normais_anos = pd.Series([v for _, v in movida], index=pd.to_datetime([d for d, _ in movida]))
    # ano já fechado com um pagamento em falta: fica "em aberto" (o nível fica como estava) até ao
    # prazo; um "não pago", uma suspensão ou dois pagamentos em falta contam logo
    aberto = padrao.ano_em_aberto(pdr, hoje, ppd, sem_prazo=bool(compra and compra["estado"] == "em_curso"),
                                  suspenso=bool(susp)) if e_padrao else None
    ano_ref = aberto["ano"] if aberto else hoje.year
    if aberto:
        ate = f"até {_dmy(aberto['ate'])}" if aberto["ate"] else "enquanto a compra estiver em curso"
        avisos.append({"codigo": "ano_em_aberto", "texto": (
            f"Ano {aberto['ano']} incompleto, por confirmar {ate}: falta o pagamento previsto para cerca de "
            f"{_dmy(aberto['prevista'])}. Até lá esse ano não conta como corte nem como ano sem cortes"
            + (". Está em nível 0 por atraso, que pode ser uma falha nos dados; volta ao normal quando o "
               "pagamento aparecer." if atrasado and not susp else ", e o nível fica como estava."))})
    met = consistencia.metricas(normais_anos, ano_ref, pc)
    sem_dados = preco is None or not fx or len(div) == 0
    niv = consistencia.nivel(met, freq["pagamentos_ano"], atrasado or bool(susp), sem_dados, pc)
    if susp and not sem_dados:
        niv = {**niv, "motivos": [f"Dividendo suspenso (confirmado à mão, desde {_dmy(susp['data'])})."]}
    elif aberto and atrasado and not sem_dados:
        niv = {**niv, "motivos": [f"Nível 0 por atraso: falta o pagamento previsto para cerca de {_dmy(aberto['prevista'])}. "
                                  "Pode ser uma falha nos dados; volta ao normal quando o pagamento aparecer."]}

    arm = pontuacao.armadilhas(y["liquido"], perfil.get("payout"), var12, atrasado, pt, cat)
    bat = pontuacao.fora_batentes(y["liquido"], pt)
    pont = pontuacao.pontuacao(y["liquido"], niv["nivel"], met, preco_eur, justo_pont_eur, pos.get("52s"), arm, pt,
                               rec["limite_rendimento"])

    limite = pd.Timestamp(hoje) - pd.DateOffset(months=p["universo"]["meses_sem_dividendo_para_excluir"])
    pagou_recente = bool(len(div) and div.index[-1] > limite)

    resumo = {
        "ticker": base["ticker_xtb"],
        "versao_regras": VERSAO_REGRAS,
        "ticker_yahoo": base["ticker_yahoo"],
        "nome": perfil.get("nome") or base.get("nome"),
        "tipo": base.get("tipo"),
        "tipo_yahoo": perfil.get("tipo_yahoo"),
        "categoria": cat,
        "categoria_nome": categoria.CATEGORIAS[cat],
        "avisos": avisos,
        "tipo_instrumento": perfil.get("tipo_instrumento"),
        "setor": perfil.get("setor"),
        "industria": perfil.get("industria"),
        "pais": perfil.get("pais"),
        "setor_original": perfil.get("setor_original"),
        "industria_original": perfil.get("industria_original"),
        "pais_original": perfil.get("pais_original"),
        "bolsa": perfil.get("bolsa"),
        "moeda": perfil.get("moeda"),
        "capitalizacao": perfil.get("capitalizacao"),
        "cambio_eur": _r(fx, 8),
        "preco": _r(preco),
        "preco_eur": _r(preco_eur),
        "variacao_dia": _r(var_dia),
        "variacao_12m": _r(var12),
        "cotacao_xtb": {"simbolo": cx.get("simbolo"), "preco": _r(cx.get("preco")), "moeda": cx.get("moeda"),
                        "variacao_dia": _r(cx.get("variacao_dia")), "cambio_eur": _r(cx.get("cambio_eur"), 8),
                        "preco_eur": _r(cx.get("preco_eur")), **({"nota": cx["nota"]} if cx.get("nota") else {})},
        "dividendo": {
            "ultimo": _r(da["ultimo"]),
            "ultimo_data": _data(ultima),
            # pagamento normal anterior ao último (base dos alertas de aumento/corte quando as regras mudam)
            "anterior": _r(float(normais.iloc[-2])) if len(normais) >= 2 else None,
            "anual": _r(da["anual"]),
            "anual_eur": _r(anual_eur),
            "ttm": _r(da["ttm"]),
            "ttm_eur": _r(da["ttm"] * fx) if fx else None,
            "ttm_total": _r(da["ttm_total"]),
            "metodo": da["metodo_usado"],
            "num_extraordinarios": int(tem_extra.sum()),
            "ultimo_extraordinario": _data(div[tem_extra].index[-1]) if tem_extra.any() else None,
            "padrao": _resumo_padrao(pdr, anual_regra_antiga, escorregados),
        },
        "frequencia": freq["nome"],
        "pagamentos_ano": freq["pagamentos_ano"],
        "intervalo_mediano_dias": _r(freq["mediana_intervalo"], 1),
        "imposto": {"taxa": _r(imposto["taxa"], 4), "retencao": _r(imposto["retencao"], 4),
                    "conhecida": imposto["conhecida"]},
        "yield": {"bruto": _r(y["bruto"]), "mensal": _r(y["mensal"]), "liquido": _r(y["liquido"])},
        "preco_justo": _r(justo),
        "preco_justo_eur": _r(justo_eur),
        "abaixo_preco_justo": bool(preco is not None and justo and preco < justo),
        "yields_historicos": yh,
        "yield_medio_historico": _r(ymed),
        "anos_media_usados": anos_usados,
        "preco_justo_historico": _r(justo_h),
        "preco_justo_historico_eur": _r(justo_h_eur),
        "abaixo_preco_justo_historico": bool(preco is not None and justo_h and preco < justo_h),
        "preco_justo_pontuacao": "historico" if usar_hist else "alvo",
        "extraordinarios_suspeitos": [{**s, "valor": _r(s["valor"]), "extra_estimado": _r(s["extra_estimado"])}
                                      for s in suspeitos],
        "extremos": {k: ({kk: _r(vv) for kk, vv in v.items()} if v else None) for k, v in ext.items()},
        "posicao": {k: _r(v, 4) for k, v in pos.items()},
        # qualidade do preço (ver qualidade.py) e desde quando há preços (barras "5 anos"/"Sempre")
        "preco_qualidade": {"estado": vp["estado"], "nota": vp["nota"], "cotacao_yahoo": _r(vp["cotacao"]),
                            "hora_cotacao": vp["hora_cotacao"], "fecho": _r(vp["fecho"]),
                            "data_fecho": vp["data_fecho"]},
        "precos_desde": _data(df_precos.index[0]) if (df_precos is not None and len(df_precos)) else None,
        "payout": _r(perfil.get("payout"), 4),
        "pagamento": {
            "ultimo_ex": _data(ultima),
            "esperado": _data(prox["esperado"]),
            "dias_para_pagamento": prox["dias_para_pagamento"],
            "atrasado": atrasado,
            "proxima_ex_anunciada": _data(prox_ex),
            "data_pagamento": _data(perfil.get("data_pagamento")),
        },
        "tendencia": tend,
        "consistencia": {k: (_r(v, 4) if isinstance(v, float) else v)
                         for k, v in met.items() if k != "valores_anuais"},
        # valores anuais comparáveis (para a app recalcular a consistência com outros limites)
        "valores_anuais": met["valores_anuais"],
        "ano_referencia": ano_ref,
        "ano_em_aberto": aberto,
        "aquisicao": ({k: compra[k] for k in ("estado", "data", "fonte", "verificado_em")} if compra else None),
        "nivel": niv,
        "armadilhas": arm,
        "fora_batentes": bat,
        "pontuacao": pont,
        "pagou_recentemente": pagou_recente,
        # repetição dos pagamentos (ver recorrencia.py); a app respeita o "não anualizar"
        "recorrencia": rec,
    }

    detalhe = {
        **resumo,
        "descricao": (perfil.get("descricao") or None),
        "historico_dividendos": [
            {"data": _data(d), "valor": _r(v), "extraordinario": bool(parte_extra[d] > 1e-9),
             "parte_extraordinaria": _r(parte_extra[d]),
             **({"confirmado": confirmados[d]} if d in confirmados else {}),
             **({"preenche_falta": True} if d.date() in preenchidos else {})}
            for d, v in div.items()
        ],
        "valores_anuais": met["valores_anuais"],
        "precos": _serie_precos(df_precos, hoje),
    }
    return {"resumo": resumo, "detalhe": detalhe}


def _dmy(iso) -> str:
    return dt.date.fromisoformat(str(iso)[:10]).strftime("%d/%m/%Y")


def _confirmacoes_por_tipo(linhas: list[dict] | None, hoje: dt.date) -> dict[str, list[dict]]:
    """Linhas de confirmacoes.csv por tipo (só as com data até hoje), da mais antiga à mais recente."""
    out = {t: [] for t in ("pago", "nao_pago", "suspenso", "a_ser_comprada", "calendario")}
    for r in sorted(linhas or [], key=lambda x: x["data"]):
        if r["tipo"] in out and r["data"] <= hoje.isoformat():
            out[r["tipo"]].append(r)
    return out


def _juntar_confirmados(div: pd.Series, pagos: list[dict], dias: int) -> tuple[pd.Series, dict]:
    """Junta os pagamentos confirmados à mão. Se o Yahoo já tiver um pagamento a ≤ `dias` dias, conta
    o do Yahoo (nunca os dois). Devolve (série, {data: "yahoo" | "a_mao"})."""
    marcados: dict = {}
    novos: dict = {}
    for r in pagos:
        ts = pd.Timestamp(r["data"])
        perto = div.index[abs((div.index - ts).days) <= dias] if len(div) else []
        if len(perto):
            marcados[perto[abs((perto - ts).days).argmin()]] = "yahoo"
        elif ts not in novos:
            novos[ts] = float(r["valor"])
    if novos:
        div = pd.concat([div, pd.Series(novos, dtype=float)]).sort_index()
        marcados.update({ts: "a_mao" for ts in novos})
    return div, marcados


def _calendario(freq: dict, linhas: list[dict]) -> dict:
    """Mudança de calendário confirmada à mão (ex.: passou a pagar uma vez por ano)."""
    if not linhas:
        return freq
    n = int(linhas[-1]["valor"])
    nomes = {1: "Anual", 2: "Semestral", 3: "Quadrimestral", 4: "Trimestral", 6: "Bimestral", 12: "Mensal"}
    return {**freq, "pagamentos_ano": n, "mediana_intervalo": 365 / n, "nome": nomes.get(n, freq.get("nome"))}


def _suspensao(linhas: list[dict], ultimo_normal: dt.date | None) -> dict | None:
    """Suspensão confirmada à mão que ainda vale (sem pagamento normal depois dela)."""
    if not linhas:
        return None
    s = linhas[-1]
    if ultimo_normal and ultimo_normal > dt.date.fromisoformat(s["data"]) + dt.timedelta(days=15):
        return None  # voltou a pagar: a linha fica por rever (ver _confirmacoes_a_rever)
    return s


def _confirmacoes_a_rever(conf: dict, normais: pd.Series, hoje: dt.date, dias_rever: int, dias_perto: int) -> list[str]:
    """Linhas "suspenso", "não pago" e "a ser comprada" que precisam de ser revistas: apareceu um
    pagamento novo ou passaram `dias_rever` dias desde a última verificação."""
    datas = [d.date() for d in normais.index]
    nomes = {"suspenso": "suspensão", "nao_pago": "pagamento não pago", "a_ser_comprada": "compra da empresa"}
    out = []
    for tipo in ("suspenso", "nao_pago", "a_ser_comprada"):
        for r in conf[tipo]:
            d = dt.date.fromisoformat(r["data"])
            if tipo == "nao_pago":
                novo = any(abs((x - d).days) <= dias_perto for x in datas)
            else:
                novo = any(x > d + dt.timedelta(days=15) for x in datas)
            if novo:
                out.append(f"{nomes[tipo]} de {_dmy(r['data'])} — apareceu um pagamento depois")
            elif (hoje - dt.date.fromisoformat(r["verificado_em"])).days > dias_rever:
                out.append(f"{nomes[tipo]} de {_dmy(r['data'])} — verificada a {_dmy(r['verificado_em'])}")
    return out


def _avisos_padrao(pdr: dict, moeda: str | None, dias_excluir: int = 30) -> list[dict]:
    """Avisos dos pagamentos que já deviam ter aparecido."""
    out = []
    for x in pdr["lugares"]:
        dp = dt.date.fromisoformat(x["prevista"]).strftime("%d/%m/%Y")
        if x["estado"] == "por_confirmar":
            out.append({"codigo": "padrao_por_confirmar", "texto": (
                f"Pagamento por confirmar: o homólogo de {dt.date.fromisoformat(x['homologo']).strftime('%d/%m/%Y')} "
                f"({x['valor_homologo']:.4g} {moeda or ''}) devia ter-se repetido por volta de {dp} e ainda não "
                "apareceu, sem data ex anunciada. Enquanto isso, a regra do intercalar e final não faz a ação subir.")})
        elif x["estado"] == "excluido":
            out.append({"codigo": "padrao_excluido", "texto": (
                f"O pagamento previsto para cerca de {dp} ({x['valor_homologo']:.4g} {moeda or ''}) não apareceu "
                f"mais de {dias_excluir} dias depois: pode ter sido suspenso ou ser uma falha nos dados do Yahoo. Deixou de "
                "contar, por isso o dividendo anual está provavelmente incompleto até o pagamento aparecer.")})
    return out


def _resumo_padrao(pdr: dict, anual_antigo: float, escorregados: list) -> dict:
    """O que vai para o JSON (pequeno nas ações regulares)."""
    r = {"tipo": pdr["tipo"]}
    if pdr.get("mudou_em"):
        r["mudou_em"] = pdr["mudou_em"].isoformat()
        r["tipo_anterior"] = pdr["tipo_anterior"]
    if pdr["tipo"] != padrao.PADRAO:
        return r
    r.update({
        "a_confirmar": pdr["a_confirmar"],
        "anual": _r(pdr["anual"]),
        "anual_regra_antiga": _r(anual_antigo),
        "por_confirmar": pdr["por_confirmar"],
        "crescimento": _r(pdr["crescimento"], 4),
        "corte": _r(pdr["corte"], 4),
        "corte_desde": pdr["corte_desde"],
        "homologo_ultimo": _r(pdr["homologo_ultimo"]),
        "lugares": [{"homologo": x["homologo"], "valor_homologo": _r(x["valor_homologo"]), "prevista": x["prevista"],
                     "base": _r(x["base"]), "previsto": _r(x["previsto"]), "estado": x["estado"]} for x in pdr["lugares"]],
    })
    if escorregados:
        r["escorregados"] = escorregados
    return r


def _serie_precos(df: pd.DataFrame, hoje: dt.date) -> dict:
    """Preços resumidos para gráficos: semanais (5 anos) e mensais (desde sempre)."""
    if df is None or len(df) == 0:
        return {"semanal": [], "mensal": []}
    c = df["close"].dropna()
    sem = c[c.index > pd.Timestamp(hoje) - pd.Timedelta(days=5 * 365)].resample("W-FRI").last().dropna()
    mes = c.resample("ME").last().dropna()
    return {
        "semanal": [[_data(d), _r(v, 4)] for d, v in sem.items()],
        "mensal": [[_data(d), _r(v, 4)] for d, v in mes.items()],
    }
