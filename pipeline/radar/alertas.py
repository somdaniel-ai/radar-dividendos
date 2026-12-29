"""Alertas das ações da carteira e dos favoritos (Fase 6).

Todas as noites, depois de calcular o radar:
  1. pede ao Supabase a lista da carteira (ticker + quantidade), dos favoritos e as escolhas de
     alertas (`alertas_motor`, com a "chave do motor" — acesso mínimo, ver supabase/migracoes/0004);
  2. compara os dados novos com os da noite anterior e prepara os alertas;
  3. guarda-os na conta (`registar_alertas`). Cada alerta tem uma "chave" (impressão digital): o mesmo
     alerta nunca é guardado nem enviado duas vezes.
O envio pelo Telegram é feito à parte, à hora escolhida (radar/telegram.py).

O repositório é público e os registos do GitHub Actions também: aqui só se escrevem CONTAGENS,
nunca os tickers da carteira/favoritos nem valores.
"""
from __future__ import annotations

import copy
import datetime as dt
import logging
import os

import requests

from .calculos.padrao import valor_para
from .parametros import PARAMETROS_PADRAO, _fundir
from .supabase_config import SUPABASE_CHAVE_PUBLICA, SUPABASE_URL

log = logging.getLogger(__name__)

TIPOS = ("abaixo_justo", "dividendo", "atrasado", "yield_alto", "nova_ex", "vespera_ex", "preco_duvidoso", "preco_desatualizado")
# estado do preço (qualidade.py) → tipo de alerta
TIPO_PRECO = {"duvidoso": "preco_duvidoso", "desatualizado": "preco_desatualizado", "nao_negociada": "preco_desatualizado"}


# ——— Supabase ———

def _rpc(nome: str, corpo: dict, sessao=requests):
    r = sessao.post(f"{SUPABASE_URL}/rest/v1/rpc/{nome}", json=corpo, timeout=30,
                    headers={"apikey": SUPABASE_CHAVE_PUBLICA, "Content-Type": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"{nome}: HTTP {r.status_code}")  # nunca a chave nem o corpo
    return r.json()


def chave_motor() -> str:
    return os.environ.get("SUPABASE_CHAVE_MOTOR", "").strip()


def ler_contexto(chave: str | None = None, sessao=requests) -> dict | None:
    """{"carteira": {ticker: qtd}, "favoritos": [..], "escolhas": {...}, "ultimo_envio": str|None} ou None."""
    chave = chave if chave is not None else chave_motor()
    if not chave:
        log.info("Sem SUPABASE_CHAVE_MOTOR: sem alertas")
        return None
    try:
        d = _rpc("alertas_motor", {"chave": chave}, sessao)
    except Exception as e:  # noqa: BLE001 — sem alertas o motor continua
        log.warning("Não foi possível ler a lista dos alertas (%s)", e if isinstance(e, RuntimeError) else type(e).__name__)
        return None
    return {
        "carteira": {str(t).upper(): float(q) for t, q in (d.get("carteira") or {}).items()},
        "favoritos": [str(t).upper() for t in d.get("favoritos") or []],
        "escolhas": escolhas(d.get("alertas") or {}),
        "ultimo_envio": d.get("ultimo_envio"),
    }


def escolhas(alteracoes: dict) -> dict:
    """Escolhas de alertas do utilizador por cima das de defeito."""
    e = copy.deepcopy(PARAMETROS_PADRAO["alertas"])
    if isinstance(alteracoes, dict):
        _fundir(e, alteracoes)
    return e


def registar(itens: list[dict], chave: str | None = None, sessao=requests) -> int | None:
    """Guarda os alertas na conta; devolve quantos eram novos (None se falhou)."""
    chave = chave if chave is not None else chave_motor()
    if not chave or not itens:
        return 0 if chave else None
    try:
        n = 0
        for i in range(0, len(itens), 300):
            n += int(_rpc("registar_alertas", {"chave": chave, "itens": itens[i:i + 300]}, sessao))
        return n
    except Exception as e:  # noqa: BLE001
        log.warning("Não foi possível guardar os alertas (%s)", e if isinstance(e, RuntimeError) else type(e).__name__)
        return None


# ——— Formatação (pt-PT) ———

def numero(x: float, casas: int = 2) -> str:
    s = f"{abs(x):,.{casas}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return ("-" if x < 0 else "") + s


def valor(x: float | None, moeda: str | None, cambio: float | None, em_euros: bool, casas: int = 2) -> str:
    """'0,15 € (0,17 USD)' — ou só a moeda original, se o utilizador não quiser valores em €."""
    if x is None:
        return "—"
    m = (moeda or "").upper()
    original = f"{numero(x, casas)} {m}".strip()
    if m == "EUR":
        return f"{numero(x, casas)} €"
    if not em_euros or not cambio:
        return original
    return f"{numero(x * cambio, casas)} € ({original})"


def pct(x: float | None, casas: int = 1) -> str:
    return "—" if x is None else f"{numero(x * 100, casas)}%"


def data_curta(iso: str) -> str:
    a, m, d = iso[:10].split("-")
    return f"{d}/{m}"


def dia_util_anterior(d: dt.date) -> dt.date:
    """Dia útil anterior (só fins de semana; feriados não contam)."""
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


# ——— Cálculo ———

def _ativo(escolhas_: dict, tipo: str, na_carteira: bool) -> bool:
    e = escolhas_.get(tipo) or {}
    return bool(e.get("carteira" if na_carteira else "favoritos"))


def _semana(hoje: dt.date) -> str:
    a, s, _ = hoje.isocalendar()
    return f"{a}-S{s:02d}"


def _tipo_preco(a: dict | None) -> str | None:
    return TIPO_PRECO.get(((a or {}).get("preco_qualidade") or {}).get("estado"))


def _resumo_inicial(novos: dict[str, dict], interesse: list[str], carteira: dict, e: dict) -> list[dict]:
    """Na primeira noite dos alertas de preço: UM só alerta com todas as ações que já estão assim."""
    por = {"preco_duvidoso": [], "preco_desatualizado": []}
    for t in interesse:
        tipo = _tipo_preco(novos.get(t))
        if tipo and _ativo(e, tipo, t in carteira):
            por[tipo].append(t)
    n = sum(map(len, por.values()))
    if not n:
        return []

    def lista(ts: list[str]) -> str:
        return ", ".join(ts[:40]) + (f" e mais {len(ts) - 40}" if len(ts) > 40 else "")
    partes = []
    if por["preco_duvidoso"]:
        partes.append(f"Preço duvidoso (muito longe do último fecho): {lista(por['preco_duvidoso'])}.")
    if por["preco_desatualizado"]:
        partes.append(f"Preço desatualizado (sem fechos novos): {lista(por['preco_desatualizado'])}.")
    partes.append("Já estavam assim quando estes alertas começaram. A partir de agora só recebes um aviso quando isto acontecer a outra ação.")
    return [{"chave": "preco|inicio", "tipo": "preco_desatualizado" if por["preco_desatualizado"] else "preco_duvidoso",
             "ticker": None, "titulo": f"Preços a confirmar em {n} {'ação tua' if n == 1 else 'ações tuas'}", "texto": " ".join(partes)}]


def calcular(novos: dict[str, dict], antigos: dict[str, dict], ctx: dict, hoje: dt.date,
             tolerancia_igual: float = 0.01, base_mudou: set[str] | None = None,
             primeira_vez_precos: bool = False) -> list[dict]:
    """Alertas [{chave, tipo, ticker, titulo, texto}] para as ações da carteira e dos favoritos.

    `novos`/`antigos` = resumos do radar desta noite e da anterior, por ticker.
    `base_mudou` = ações em que uma decisão da conta mudou os números (ver pessoais.py): tratam-se
    como numa mudança de regras, para não dar aumentos, cortes ou preços justos falsos.
    `primeira_vez_precos` = a noite em que os alertas de preço começam: as ações que já estão com o
    preço duvidoso ou desatualizado vêm juntas num só alerta, em vez de um por ação.
    """
    e = ctx["escolhas"]
    eur = bool(e.get("valores_em_euros", True))
    lim = float(e.get("yield_limite") or 0.10)
    carteira = ctx["carteira"]
    interesse = list(dict.fromkeys([*carteira, *ctx["favoritos"]]))
    semana = _semana(hoje)
    out: list[dict] = _resumo_inicial(novos, interesse, carteira, e) if primeira_vez_precos else []

    for t in interesse:
        a = novos.get(t)
        if not a:
            continue
        v = antigos.get(t)
        cart = t in carteira
        qtd = carteira.get(t, 0.0)
        m, fx = a.get("moeda"), a.get("cambio_eur")
        div = a.get("dividendo") or {}
        pag = a.get("pagamento") or {}
        imposto = (a.get("imposto") or {}).get("taxa") or 0.0
        y = (a.get("yield") or {}).get("liquido")
        nome = a.get("nome") or t

        padrao_novo = (div.get("padrao") or {})
        e_padrao = padrao_novo.get("tipo") == "intercalar_final"
        # as regras mudaram entre a noite anterior e esta (versão das regras ou tipo de dividendo): o
        # preço justo, o yield e o "último dividendo" podem ter mudado só por isso → os alertas que
        # dependem disso não se enviam para esta ação agora; na noite seguinte já se compara regra nova
        # com regra nova. Uma ação não atualizada esta noite guarda o resumo (e a versão) anterior.
        vd = (v or {}).get("dividendo") or {}
        mudou_regra = bool(v) and (
            t in (base_mudou or ()) or
            int(v.get("versao_regras") or 1) != int(a.get("versao_regras") or 1)
            or (vd.get("padrao") or {}).get("tipo", "regular") != padrao_novo.get("tipo", "regular"))

        def recebe(por_acao: float | None = None) -> str:
            """'Com as tuas 37,04 ações: ≈ 4,40 € líquidos.' (só na carteira e com valores em €)."""
            por_acao = div.get("ultimo") if por_acao is None else por_acao
            if not cart or not eur or por_acao is None or not fx:
                return ""
            liq = por_acao * fx * qtd * (1 - imposto)
            return f" Com as tuas {numero(qtd, 4).rstrip('0').rstrip(',')} ações: ≈ {numero(liq)} € líquidos."

        def novo(tipo: str, chave: str, titulo: str, texto: str):
            out.append({"chave": chave, "tipo": tipo, "ticker": t, "titulo": f"{t} — {titulo}", "texto": f"{nome}. {texto}".strip()})

        # 💚 abaixo do preço justo (o que a pontuação usa: histórico ou yield alvo)
        if _ativo(e, "abaixo_justo", cart) and v and not mudou_regra:
            hist = a.get("preco_justo_pontuacao") == "historico"
            campo = "abaixo_preco_justo_historico" if hist else "abaixo_preco_justo"
            if a.get(campo) and not v.get(campo):
                justo = a.get("preco_justo_historico" if hist else "preco_justo")
                novo("abaixo_justo", f"justo|{t}|{semana}", "abaixo do preço justo",
                     f"Preço {valor(a.get('preco'), m, fx, eur)}, abaixo do preço justo "
                     f"{'histórico ' if hist else ''}{valor(justo, m, fx, eur)}. Yield líquido {pct(y)}.")

        # 📈📉 aumento ou corte (um pagamento novo diferente do anterior)
        if _ativo(e, "dividendo", cart) and v:
            ud, ud_antes = div.get("ultimo_data"), vd.get("ultimo_data")
            # pagamento realmente novo: mais recente do que todos os da noite anterior, incluindo os que
            # estavam marcados como extraordinários (se um desses deixou de o ser, o "último" avança sem
            # haver pagamento novo — isso não é aumento nem corte)
            novo_pag = bool(ud and ud_antes and ud > ud_antes and ud > (vd.get("ultimo_extraordinario") or ""))
            # intercalar e final: compara-se com o pagamento homólogo (o mesmo, um ano antes), não com
            # o anterior, que é do outro tipo; o valor é sempre o realmente pago. Se as regras mudaram,
            # a base é o pagamento anterior segundo as regras novas.
            if e_padrao:
                base = padrao_novo.get("homologo_ultimo")
            elif mudou_regra:
                base = div.get("anterior")
            else:
                base = vd.get("ultimo")
            if novo_pag and div.get("ultimo") and base:
                var = div["ultimo"] / base - 1
                if abs(var) > tolerancia_igual:
                    tipo = "dividendo_aumento" if var > 0 else "dividendo_corte"
                    antes = f"no mesmo pagamento do ano anterior {valor(base, m, fx, eur, 4)}" if e_padrao                         else f"antes {valor(base, m, fx, eur, 4)}"
                    novo(tipo, f"div|{t}|{div['ultimo_data']}", f"{'aumento' if var > 0 else 'corte'} do dividendo ({'+' if var > 0 else ''}{pct(var)})",
                         f"Último dividendo {valor(div['ultimo'], m, fx, eur, 4)} por ação ({antes}), "
                         f"data ex {data_curta(div['ultimo_data'])}.{recebe(div['ultimo'])}")

        # ⏰ pagamento atrasado / possivelmente suspenso
        if _ativo(e, "atrasado", cart) and v and pag.get("atrasado") and not (v.get("pagamento") or {}).get("atrasado"):
            esperado = pag.get("esperado")
            novo("atrasado", f"atraso|{t}|{esperado or hoje.isoformat()}", "pagamento atrasado",
                 f"O dividendo era esperado por volta de {data_curta(esperado) if esperado else '—'} e ainda não apareceu"
                 " (pode estar atrasado ou suspenso).")

        # 🔥 yield acima de X% (ao passar o limite)
        if _ativo(e, "yield_alto", cart) and v and not mudou_regra and y is not None and y > lim:
            antes = (v.get("yield") or {}).get("liquido")
            if antes is not None and antes <= lim:
                arm = a.get("armadilhas") or []
                aviso = (" ⚠️ Atenção: " + "; ".join(x.get("texto", "") for x in arm)) if arm else ""
                novo("yield_alto", f"yield|{t}|{semana}", f"yield líquido acima de {pct(lim, 0)} ({pct(y)})",
                     f"Preço {valor(a.get('preco'), m, fx, eur)}; dividendo anual {valor(div.get('anual'), m, fx, eur)}.{aviso}")

        # ❔🕰️ preço duvidoso ou desatualizado, quando passa a estar assim (qualidade.py)
        tp = _tipo_preco(a)
        if tp and v and not primeira_vez_precos and tp != _tipo_preco(v) and _ativo(e, tp, cart):
            pq = a["preco_qualidade"]
            nota = pq.get("nota") or ""
            if tp == "preco_duvidoso":
                novo(tp, f"duvidoso|{t}|{semana}", "preço duvidoso", f"{nota} Confirma o preço na XTB antes de decidir.")
            else:  # uma só vez por paragem: a chave é o dia do último fecho
                parada = pq["estado"] == "nao_negociada"
                novo(tp, f"parado|{t}|{pq.get('data_fecho')}", "parece já não ser negociada" if parada else "preço desatualizado",
                     f"{nota} Vê na XTB se ainda se pode negociar.")

        # 📅 nova data ex-dividendo anunciada + 🔔 véspera (último dia para comprar)
        ex = pag.get("proxima_ex_anunciada")
        if ex and ex >= hoje.isoformat():
            dex = dt.date.fromisoformat(ex)
            ultimo = dia_util_anterior(dex)
            pg = pag.get("data_pagamento")
            pg_txt = f" Pagamento a {data_curta(pg)}." if pg and pg >= ex else ""
            # valor deste pagamento: o anunciado (já no histórico) ou, no intercalar e final, o previsto
            # para esta data (homólogo); nos outros, o último
            if div.get("ultimo_data") == ex:
                v_ex = div.get("ultimo")
            elif e_padrao:
                v_ex = valor_para(padrao_novo.get("lugares") or [], dex)
                v_ex = div.get("ultimo") if v_ex is None else v_ex
            else:
                v_ex = div.get("ultimo")
            por_acao = f" Dividendo ≈ {valor(v_ex, m, fx, eur, 4)} por ação." if v_ex else ""
            if _ativo(e, "nova_ex", cart):
                compra = "Já tens a ação: recebes se não venderes antes." if cart else \
                    f"Para receber, compra até {data_curta(ultimo.isoformat())}."
                novo("nova_ex", f"ex|{t}|{ex}", f"data ex-dividendo a {data_curta(ex)}",
                     f"{compra}{por_acao}{pg_txt}{recebe(v_ex)}")
            if _ativo(e, "vespera_ex", cart) and ultimo == hoje:
                o_que = "Mantém a ação até amanhã para receber." if cart else "Hoje é o último dia para comprar e receber este dividendo."
                novo("vespera_ex", f"vespera|{t}|{ex}", f"data ex-dividendo {'amanhã' if (dex - hoje).days == 1 else 'no próximo dia útil'} ({data_curta(ex)})",
                     f"{o_que}{por_acao}{pg_txt}{recebe(v_ex)}")
    return out
