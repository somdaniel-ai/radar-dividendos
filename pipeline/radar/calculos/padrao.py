"""Dividendo intercalar e final: empresas que pagam valores diferentes, sempre pela mesma ordem,
ao longo do ano (ex.: intercalar pequeno em agosto e final maior em maio).

Nestas empresas, "último dividendo × pagamentos por ano" engana: depois do final exagera, depois
do intercalar fica curto, e o intercalar parece um "corte". A regra aqui usa o pagamento
HOMÓLOGO (o do mesmo "lugar" um ano antes).

Como se deteta (só pagamentos normais, sem extraordinários):
  - 2 a 4 pagamentos por ano; os últimos de um ano diferem mais de 15% entre si;
  - há 2 anos completos e a diferença REPETE-SE: o peso de cada pagamento no seu ano é igual
    (±15%) ao do seu homólogo;
  - em cada um dos dois anos o valor DESCE e volta a SUBIR (assim não se confundem aumentos
    sempre no mesmo trimestre, nem cortes seguidos, com este padrão).
Para não mudar de um dia para o outro: para SAIR do padrão é preciso que 2 pagamentos seguidos o
quebrem (depois do primeiro, fica "a confirmar").

Valor de cada pagamento dos próximos 12 meses:
  - base = o homólogo; se houve um CORTE recente (≥10% abaixo do homólogo), o corte aplica-se só
    aos homólogos ANTERIORES ao primeiro pagamento cortado (nunca duas vezes);
  - previsão (Calendário) = base × crescimento recente (a menor das subidas, no máximo +5%);
  - o dividendo anual (yield, preço justo, pontuação) usa só a base, sem crescimento;
  - um pagamento que já devia ter aparecido (homólogo + 1 ano) e não tem data ex anunciada fica
    "por confirmar"; passada a tolerância, deixa de contar até aparecer (pode ter sido suspenso ou
    faltar nos dados do Yahoo). Uma data ex anunciada que já passou sem o pagamento aparecer só
    segura o pagamento mais `dias_depois_ex` dias.
"""
from __future__ import annotations

import datetime as dt
import statistics

Pag = list[tuple[dt.date, float]]

REGULAR = "regular"
PADRAO = "intercalar_final"
# dias entre um pagamento e o seu homólogo: até 45 dias antes e 60 depois do aniversário (um final
# que mudou de data até 60 dias continua a ser o mesmo pagamento, como em `preencher_dias`)
JANELA_HOMOLOGO = (320, 425)
FALTAS = ("por_confirmar", "excluido", "nao_pago")  # estados de um pagamento em falta
FALTA_SEM_CONTAR = ("excluido", "nao_pago")  # não contam no dividendo anual


def homologo(pag: Pag, alvo: dt.date) -> tuple[dt.date, float] | None:
    """O pagamento a cerca de um ano antes de `alvo` (entre 320 e 425 dias, o mais perto de 365)."""
    c = [(abs((alvo - d).days - 365), d, v) for d, v in pag if JANELA_HOMOLOGO[0] <= (alvo - d).days <= JANELA_HOMOLOGO[1]]
    if not c:
        return None
    _, d, v = min(c)
    return d, v


def classificar_bruto(pag: Pag, n: int, p: dict) -> tuple[str, str]:
    """(tipo, motivo) só com os pagamentos dados, sem a regra de saída."""
    if n < 2 or n > p["frequencia_maxima"]:
        return REGULAR, "frequencia"
    if len(pag) < n:
        return REGULAR, "poucos"
    vs = [v for _, v in pag[-n:]]
    if min(vs) <= 0 or max(vs) / min(vs) <= 1 + p["diferenca_minima"]:
        return REGULAR, "parecidos"
    if len(pag) < 2 * n + 1:
        return REGULAR, "sem_dois_anos"
    m1 = statistics.mean(vs)
    m0 = statistics.mean(v for _, v in pag[-2 * n:-n])
    if m0 <= 0:
        return REGULAR, "sem_dois_anos"
    for d, v in pag[-n:]:
        h = homologo(pag, d)
        if not h or abs((v / m1) / (h[1] / m0) - 1) > p["tolerancia_repeticao"]:
            return REGULAR, "diferenca_nao_repetida"
    seq = [v for _, v in pag[-2 * n - 1:]]
    mv = p["variacao_sobe_desce"]
    for k in (0, n):
        b = seq[k:k + n + 1]
        sobe = any(y > x * (1 + mv) for x, y in zip(b, b[1:]))
        desce = any(y < x * (1 - mv) for x, y in zip(b, b[1:]))
        if not (sobe and desce):
            return REGULAR, "escada"
    return PADRAO, ""


def classificar(pag: Pag, n: int, p: dict) -> dict:
    """{"tipo", "a_confirmar", "mudou_em", "tipo_anterior"} com a regra de saída (2 pagamentos)."""
    def efetivo(k: int) -> tuple[str, bool]:
        if classificar_bruto(pag[:k], n, p)[0] == PADRAO:
            return PADRAO, False
        if k > 1 and classificar_bruto(pag[:k - 1], n, p)[0] == PADRAO:
            return PADRAO, True  # só o último pagamento quebrou o padrão: a confirmar
        return REGULAR, False

    tipo, a_conf = efetivo(len(pag))
    mudou_em, anterior = None, None
    # quando mudou pela última vez (procura nos últimos pagamentos)
    for k in range(len(pag) - 1, max(0, len(pag) - 3 * max(n, 1) - 2), -1):
        t_k = efetivo(k)[0]
        if t_k != tipo:
            mudou_em, anterior = pag[k][0], t_k
            break
    return {"tipo": tipo, "a_confirmar": a_conf, "mudou_em": mudou_em, "tipo_anterior": anterior}


def _dist_dias_ano(a: dt.date, b: dt.date) -> int:
    x = abs(a.timetuple().tm_yday - b.timetuple().tm_yday)
    return min(x, 366 - x)


def ultimos_por_lugar(pag: Pag, n: int) -> list[int]:
    """Índices do último pagamento de cada "lugar" (intercalar, final…), do mais antigo ao mais
    recente. Se faltar um pagamento, os "últimos n" seriam dois do mesmo lugar: aqui não."""
    idx: list[int] = []
    for i in range(len(pag) - 1, -1, -1):
        if (pag[-1][0] - pag[i][0]).days > 2 * 365:
            break
        if all(_dist_dias_ano(pag[i][0], pag[j][0]) > 60 for j in idx):
            idx.append(i)
            if len(idx) == n:
                break
    return sorted(idx)


def lugares(pag: Pag, n: int, hoje: dt.date, proxima_ex: dt.date | None, p: dict,
            nao_pagos: list[dt.date] | None = None) -> dict:
    """Os pagamentos dos próximos 12 meses (um por "lugar"), com base, previsão e estado.

    `nao_pagos` = datas confirmadas à mão em que a empresa não pagou: esse lugar fica "nao_pago"
    (não conta no dividendo anual e não deixa o ano "em aberto")."""
    idx = ultimos_por_lugar(pag, n)
    ult = [pag[i] for i in idx]
    razoes = []
    for i in idx:
        d, v = pag[i]
        h = homologo(pag[:i], d)
        if h:
            razoes.append((d, v / h[1]))
    cortes = [(d, r) for d, r in razoes if r < 1 - p["limite_corte"]]
    if cortes:
        inicio = cortes[0][0]
        r_corte = razoes[-1][1] if razoes[-1][1] < 1 - p["limite_corte"] else cortes[-1][1]
        crescimento = 1.0
    else:
        inicio, r_corte = None, None
        g = min(r for _, r in razoes) if razoes and len(razoes) == len(ult) else 1.0
        crescimento = min(max(g, 1.0), 1 + p["limite_subida"])
    out = []
    for d, v in ult:
        base = v * r_corte if (inicio and d < inicio) else v
        prevista = d + dt.timedelta(days=365)
        atraso = (hoje - prevista).days
        # data ex anunciada perto da prevista e ainda não passada (ou passada há poucos dias)
        anunciada = bool(proxima_ex and abs((proxima_ex - prevista).days) <= p["dias_ex_anunciada"]
                         and (hoje - proxima_ex).days <= p.get("dias_depois_ex", 7))
        if any(abs((x - prevista).days) <= p.get("preencher_dias", 60) for x in (nao_pagos or [])):
            estado = "nao_pago"
        elif atraso <= p["dias_por_confirmar"]:
            estado = "previsto"
        elif anunciada:
            estado = "anunciado"
        elif atraso <= p["dias_excluir"]:
            estado = "por_confirmar"
        else:
            estado = "excluido"
        out.append({"homologo": d.isoformat(), "valor_homologo": v, "prevista": prevista.isoformat(),
                    "base": base, "previsto": base * crescimento, "estado": estado})
    anual = sum(x["base"] for x in out if x["estado"] not in FALTA_SEM_CONTAR)
    return {"lugares": out, "anual": anual, "crescimento": crescimento,
            "corte": r_corte, "corte_desde": inicio.isoformat() if inicio else None}


def tendencia(pag: Pag, tolerancia: float) -> str | None:
    """Último pagamento face ao seu homólogo (não face ao anterior, que é de outro tipo)."""
    if not pag:
        return None
    h = homologo(pag[:-1], pag[-1][0])
    if not h or h[1] <= 0:
        return None
    var = pag[-1][1] / h[1] - 1
    return "aumento" if var > tolerancia else "corte" if var < -tolerancia else "igual"


def _mais_um_ano(d: dt.date) -> dt.date:
    try:
        return d.replace(year=d.year + 1)
    except ValueError:  # 29 de fevereiro
        return d.replace(year=d.year + 1, day=28)


def _lugar(d: dt.date, refs: list[dt.date]) -> int:
    return min(range(len(refs)), key=lambda i: _dist_dias_ano(d, refs[i]))


def mover_escorregados(pag: Pag, n: int, p: dict, hoje: dt.date | None = None) -> tuple[Pag, list[dict]]:
    """Para a contagem por ano civil (níveis, anos sem cortes): um pagamento que "escorregou" para
    o ano ao lado, junto à passagem do ano, volta ao ano a que pertence.

    Só se move quando: falta esse pagamento num ano E o ano ao lado o tem em duplicado E os dois anos
    juntos têm exatamente 2 × n pagamentos (nunca se inventa nem se esconde um pagamento: se faltar
    mesmo um, nada se move); o pagamento está a ≤ `escorregado_dias_passagem_ano` dias da passagem
    do ano e a ≤ `escorregado_dias_lugar` dias do dia habitual desse pagamento. Os valores não mudam.

    Ano em aberto que fecha com o pagamento atrasado: um pagamento que chegou no ano seguinte até
    `prazo_ano_aberto` dias depois da data prevista (homólogo + 1 ano), quando o ano dessa data não
    tem nenhum pagamento perto dela, conta nesse ano. Só enquanto o ano em que chegou está a correr
    ou já tem o seu próprio pagamento desse lugar (assim nenhum ano fica com um pagamento a menos).
    """
    if n < 2 or len(pag) < 2 * n:
        return pag, []
    refs = [d for d, _ in pag[-n:]]
    por_ano: dict[int, dict[int, list[dt.date]]] = {}
    for d, _ in pag:
        por_ano.setdefault(d.year, {}).setdefault(_lugar(d, refs), []).append(d)
    conta = {y: sum(len(x) for x in s.values()) for y, s in por_ano.items()}
    lim_ano, lim_lugar = p["escorregado_dias_passagem_ano"], p["escorregado_dias_lugar"]
    mover: dict[dt.date, dt.date] = {}
    for y in sorted(por_ano):
        for s in range(n):
            if s in por_ano[y]:
                continue
            for z in (y - 1, y + 1):
                ds = por_ano.get(z, {}).get(s, [])
                if len(ds) < 2 or conta.get(y, 0) + conta[z] != 2 * n:
                    continue
                d = ds[-1] if z < y else ds[0]  # o mais perto do ano em falta
                perto_passagem = (dt.date(z, 12, 31) - d).days <= lim_ano if z < y else (d - dt.date(z, 1, 1)).days <= lim_ano
                if perto_passagem and _dist_dias_ano(d, refs[s]) <= lim_lugar and d not in mover:
                    mover[d] = dt.date(y, 1, 1) if z < y else dt.date(y, 12, 31)
                    break
    prazo, perto = p.get("prazo_ano_aberto"), p.get("preencher_dias", 60)
    if prazo and hoje:
        for i, (d, _) in enumerate(pag):
            h = homologo(pag[:i], d)
            if d in mover or not h:
                continue
            prev = _mais_um_ano(h[0])
            if prev.year != d.year - 1 or not 0 < (d - prev).days <= prazo:
                continue
            if any(x.year == prev.year and abs((x - prev).days) <= perto for x, _ in pag):
                continue  # esse ano já tem o pagamento: não é um atraso
            proprio = any(x.year == d.year and x > d and _dist_dias_ano(x, d) <= perto for x, _ in pag)
            if d.year >= hoje.year or proprio:
                mover[d] = dt.date(prev.year, 12, 31)
    if not mover:
        return pag, []
    novo = sorted(((mover.get(d, d), v) for d, v in pag), key=lambda x: x[0])
    return novo, [{"data": d.isoformat(), "conta_em": nd.year} for d, nd in sorted(mover.items())]


def avaliar(pag: Pag, n: int, hoje: dt.date, proxima_ex: dt.date | None, p: dict,
            nao_pagos: list[dt.date] | None = None) -> dict:
    """Tudo o que o resto do motor precisa. Para as ações regulares só {"tipo": "regular", ...}."""
    if not p.get("ativa", True) or not pag:
        return {"tipo": REGULAR, "a_confirmar": False, "mudou_em": None, "tipo_anterior": None}
    c = classificar(pag, n, p)
    if c["tipo"] != PADRAO:
        return c
    lg = lugares(pag, n, hoje, proxima_ex, p, nao_pagos)
    h = homologo(pag[:-1], pag[-1][0])
    return {**c, **lg, "homologo_ultimo": h[1] if h else None,
            "por_confirmar": any(x["estado"] in FALTAS for x in lg["lugares"])}


def preencher_faltas(lugares_: list[dict], candidatos: Pag, p: dict) -> list[tuple[dt.date, float]]:
    """Pagamentos marcados como extraordinários pelo detetor que caem perto (≤ `preencher_dias`) da
    data prevista de um pagamento que não aparece: preenchem esse pagamento.

    Devolve [(data, parte normal)]: até `preencher_fator` × o homólogo conta todo como normal; acima
    disso, a parte normal é o valor do homólogo (o resto continua extraordinário). Cada pagamento
    preenche no máximo UMA falta e cada falta é preenchida no máximo uma vez (o mais perto primeiro).
    """
    dias, fator = p.get("preencher_dias", 60), p.get("preencher_fator", 2.0)
    pares = []
    for i, l in enumerate(lugares_):
        if l["estado"] == "nao_pago":
            continue
        prev, hom = dt.date.fromisoformat(l["prevista"]), dt.date.fromisoformat(l["homologo"])
        for d, v in candidatos:
            dist = abs((d - prev).days)
            if dist <= dias and (d - hom).days > 200 and v > 0:
                pares.append((dist, i, d, v))
    usados_l, usados_d, out = set(), set(), []
    for _, i, d, v in sorted(pares):
        if i in usados_l or d in usados_d:
            continue
        usados_l.add(i)
        usados_d.add(d)
        h = lugares_[i]["valor_homologo"]
        out.append((d, v if v <= fator * h else h))
    return sorted(out)


def ano_em_aberto(pdr: dict, hoje: dt.date, p: dict, sem_prazo: bool = False,
                  suspenso: bool = False) -> dict | None:
    """Ano civil já fechado com UM pagamento em falta: fica "em aberto" — não conta como corte nem
    como ano sem cortes (o nível fica como estava) — até `prazo_ano_aberto` dias depois da data
    prevista. Conta logo (None) se faltarem dois pagamentos, se houver um "não pago" ou uma
    suspensão confirmados à mão. `sem_prazo`: empresa a ser comprada (fica em aberto até se saber)."""
    if pdr.get("tipo") != PADRAO or suspenso:
        return None
    faltas = [x for x in pdr.get("lugares") or [] if x["estado"] in FALTAS]
    if len(faltas) != 1 or faltas[0]["estado"] == "nao_pago":
        return None
    prev = dt.date.fromisoformat(faltas[0]["prevista"])
    if prev.year >= hoje.year:
        return None  # o ano ainda não fechou: não há nada a segurar
    ate = prev + dt.timedelta(days=p.get("prazo_ano_aberto", 90))
    if hoje > ate and not sem_prazo:
        return None
    return {"ano": prev.year, "ate": None if sem_prazo else ate.isoformat(), "prevista": prev.isoformat()}


def valor_para(lugares_: list[dict], data_ex: dt.date, dias: int = 60) -> float | None:
    """Previsão do pagamento com data ex perto de `data_ex` (para os alertas e o Calendário)."""
    c = [(abs((dt.date.fromisoformat(x["prevista"]) - data_ex).days), x["previsto"]) for x in lugares_]
    c = [x for x in c if x[0] <= dias]
    return min(c)[1] if c else None
