"""Programa principal do pipeline: descarrega, calcula e gera os ficheiros JSON.

Uso (dentro da pasta `pipeline`):
    python -m radar.gerar                 # todas as ações do universo
    python -m radar.gerar --tickers KO.US,NOS.PT   # só estas; as restantes mantêm-se no radar
    python -m radar.gerar --limite 10     # só as 10 primeiras (para testar)
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import logging
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from . import alertas as al
from . import decisoes as dec
from . import universo as uni
from . import pessoais, qualidade, recorrencia, xtb
from .agenda import Triagem
from .analisar import analisar
from .supabase_config import URL_APP
from .cache import Cache
from .fornecedores import ErroFornecedor, Fornecedor
from .fornecedores.base import Bloqueado
from .fornecedores.yahoo import Yahoo
from .parametros import PARAMETROS_PADRAO, parametros
from .traducoes import CacheTraducoes, Termos, Tradutor
from .tradutores import criar_tradutor, limite_mensal, minutos_traducao

log = logging.getLogger("radar")
RAIZ = Path(__file__).resolve().parents[2]
LISBOA = ZoneInfo("Europe/Lisbon")


def _escrever(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":"), default=str),
                       encoding="utf-8")


# composições de ETF pedidas de novo por noite (a primeira vez fica repartida por algumas noites)
LIMITE_COMPOSICOES = 200


def _ler_json(caminho: Path, padrao):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def _normalizar(texto: str | None) -> str:
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", t)


def _primeira_palavra(nome: str | None) -> str | None:
    for p in _normalizar(nome).split():
        if len(p) >= 3 and p not in {"the", "inc", "corp", "group", "grp", "sa", "ag", "plc"}:
            return p
    return None


def _descobrir(f: Fornecedor, cache: Cache, item: dict, hoje: dt.date, pasta_universo: Path):
    """Se o símbolo convertido falhar, pesquisa no Yahoo pelo ticker e pelo nome (como o
    `DescobrirsufixoYahoo` do Excel) e guarda o resultado para não repetir."""
    base = item["ticker_xtb"].rsplit(".", 1)[0]
    candidatos = []
    for texto in (base, item.get("nome")):
        if texto:
            candidatos += [c for c in f.procurar(texto) if c.get("simbolo")]
    # só aceitamos resultados cujo nome tenha a 1.ª palavra do nome da empresa
    # (evita trocar a Roche "ROG" pela Rogers Corp., por exemplo)
    palavra = _primeira_palavra(item.get("nome"))
    if palavra:
        candidatos = [c for c in candidatos if palavra in _normalizar(c["nome"])]
    simbolos = [c["simbolo"] for c in candidatos]
    preferidos = [s for s in simbolos if s.split(".")[0].upper() == base.upper()]
    for simbolo in dict.fromkeys(preferidos + simbolos):
        try:
            precos, div = cache.historico(simbolo, hoje)
            uni.guardar_descoberto(item["ticker_xtb"], simbolo, pasta_universo)
            log.info("%s: símbolo descoberto -> %s", item["ticker_xtb"], simbolo)
            return simbolo, precos, div
        except ErroFornecedor:
            continue
    raise ErroFornecedor("Símbolo não encontrado no Yahoo")


URL_PUBLICA = os.environ.get("RADAR_URL_PUBLICA", f"{URL_APP}data/")


def _traducoes_guardadas(saida: Path, pasta_cache: Path) -> dict | None:
    """Traduções já feitas, se a cache local não as tiver: cópia em data/ ou no site publicado."""
    if (pasta_cache / "traducoes.json").exists():
        return None  # a cache local é lida pelo próprio CacheTraducoes
    local = _ler_json(saida / "traducoes.json", None)
    if local:
        return local
    if not URL_PUBLICA:
        return None
    try:
        r = requests.get(URL_PUBLICA + "traducoes.json", timeout=20)
        if r.ok:
            log.info("Traduções recuperadas do site publicado")
            return r.json()
    except (requests.RequestException, ValueError) as e:
        log.info("Sem traduções publicadas para recuperar: %s", e)
    return None


def _aplicar_descricao(detalhe: dict, desc: dict) -> None:
    detalhe["descricao"] = desc["texto"]
    detalhe["descricao_original"] = desc["original"] if desc["estado"] == "traduzida" else None
    detalhe["descricao_estado"] = desc["estado"]
    detalhe["descricao_servico"] = desc["servico"]


def _em_portugues(perfil: dict, termos: Termos) -> dict:
    """Setor, indústria, país e tipo em português (tabela fixa); guarda os originais."""
    return {
        **perfil,
        "setor": termos.setor(perfil.get("setor")),
        "industria": termos.industria(perfil.get("industria")),
        "pais": termos.pais(perfil.get("pais")),
        "tipo_instrumento": termos.tipo(perfil.get("tipo_yahoo")),
        "setor_original": perfil.get("setor"),
        "industria_original": perfil.get("industria"),
        "pais_original": perfil.get("pais"),
    }


def _cotacao_xtb(f: Fornecedor, cache: Cache, item: dict, agora: dt.datetime) -> dict | None:
    """Cotação da linha que existe na XTB, quando os dados de rendimento vêm de outra bolsa
    (ex.: BCE: dados de BCE.TO em CAD, mas na XTB é BCE.US em USD)."""
    simbolo = item.get("ticker_yahoo_xtb")
    if not simbolo or simbolo == item["ticker_yahoo"]:
        return None
    try:
        pf = cache.perfil(simbolo, agora)
        return {"simbolo": simbolo, "preco": pf.get("preco"), "moeda": pf.get("moeda"),
                "variacao_dia": pf.get("variacao_dia"), "cambio_eur": f.obter_cambio(pf.get("moeda")),
                "hora_cotacao": pf.get("hora_cotacao")}
    except ErroFornecedor as e:
        log.warning("%s: cotação XTB (%s) indisponível: %s", item["ticker_xtb"], simbolo, e)
        return None


def _controlos(resumos: list[dict]) -> dict:
    """Contagens do controlo de qualidade dos preços (vão para o meta.json, que é público)."""
    c = {"cotacao_antiga": 0, "sem_cotacao": 0, "corrigido_moeda": 0, "duvidoso": 0,
         "preco_desatualizado": 0, "nao_negociada": 0, "fora_do_intervalo": 0,
         "nao_recorrente": 0, "historico_insuficiente": 0}
    for r in resumos:
        e = (r.get("preco_qualidade") or {}).get("estado")
        if e == "desatualizado":
            c["preco_desatualizado"] += 1
        elif e in c:
            c[e] += 1
        er = (r.get("recorrencia") or {}).get("estado")
        if er in ("nao_recorrente", "historico_insuficiente") and r.get("pagou_recentemente"):
            c[er] += 1
        pos = (r.get("posicao") or {}).get("52s")
        if pos is not None and (pos < -0.02 or pos > 1.02):
            c["fora_do_intervalo"] += 1
    return c


def _minutos_dados() -> float:
    try:
        return float(os.environ.get("RADAR_MINUTOS_DADOS") or 180)
    except ValueError:
        return 180


def _verificar_rapido(f: Fornecedor, cache: Cache, item: dict, hoje: dt.date, pasta_universo: Path,
                      meses: int) -> tuple[str, bool]:
    """Triagem de um instrumento novo: só os últimos ~2 anos (pedido leve).
    Devolve (símbolo Yahoo que funcionou, pagou dividendos nos últimos `meses`)."""
    desde = hoje - dt.timedelta(days=meses * 31 + 30)
    limite = pd.Timestamp(hoje) - pd.DateOffset(months=meses)
    for simbolo in dict.fromkeys(s for s in (item.get("ticker_yahoo"), item.get("alternativa_yahoo")) if s):
        try:
            _, div = f.obter_historico(simbolo, desde)
            return simbolo, bool(len(div) and div.index.max() > limite)
        except Bloqueado:
            raise
        except ErroFornecedor:
            continue
    simbolo, _, div = _descobrir(f, cache, item, hoje, pasta_universo)
    return simbolo, bool(len(div) and div.index.max() > limite)


def executar(saida: Path, tickers: list[str] | None = None, limite: int | None = None,
             fornecedor: Fornecedor | None = None, pasta_cache: Path | None = None,
             pasta_universo: Path | None = None, agora: dt.datetime | None = None,
             tradutor: Tradutor | None = None, lista_xtb: list[dict] | None = None,
             minutos: float | None = None, pausa_bloqueio: float = 120) -> dict:
    """Atualiza os instrumentos e grava os JSON.

    Sem `tickers`/`limite`: segue a agenda da triagem (radar primeiro, depois os novos e os a
    rever) até acabar o tempo (`minutos`, padrão 180 ou RADAR_MINUTOS_DADOS). O que não couber
    fica para a próxima execução. As ações do radar que não foram atualizadas mantêm-se tal
    como estavam (marcadas como desatualizadas se tiverem mais de 2 dias).
    Se o Yahoo bloquear pedidos: pausa de `pausa_bloqueio` segundos; ao 3.º bloqueio para.
    """
    inicio = time.time()
    agora = agora or dt.datetime.now(LISBOA)
    hoje = agora.date()
    p = parametros()
    meses = p["universo"]["meses_sem_dividendo_para_excluir"]
    f = fornecedor or Yahoo()
    pasta_universo = pasta_universo or uni.PASTA
    cache = Cache(pasta_cache or (RAIZ / "pipeline" / "cache"), f)
    triagem = Triagem(cache.pasta)
    if not triagem.dados:  # cache perdida: recupera a triagem a partir da última versão publicada
        n = triagem.recuperar(_ler_json(saida / "universo.json", {}))
        if n:
            log.warning("Triagem recuperada de data/universo.json (%s instrumentos)", n)
    extras = uni.ler_extraordinarios(pasta_universo)
    confirmacoes = uni.ler_confirmacoes(pasta_universo)
    rejeitados = uni.ler_rejeitados(pasta_universo)
    termos = Termos()
    trad = CacheTraducoes(cache.pasta, tradutor if tradutor is not None else criar_tradutor(),
                          limite_mensal=limite_mensal(), mes=hoje.strftime("%Y-%m"),
                          max_segundos=minutos_traducao() * 60,
                          dados_iniciais=_traducoes_guardadas(saida, cache.pasta))
    pendentes_traducao: dict[str, str] = {}

    if lista_xtb is None:
        usar = (os.environ.get("RADAR_LISTA_XTB") or "").strip().lower() in ("sim", "1", "true")
        lista_xtb = xtb.obter_lista(cache.pasta / "xtb", hoje) if usar else []
    todos, resumo_universo = uni.universo_completo(pasta_universo, lista_xtb)
    for i in todos:  # símbolos que já funcionaram antes (descobertos por pesquisa ou alternativa)
        guardado = triagem.simbolo(i["ticker_xtb"])
        if guardado and not i.get("ticker_yahoo_forcado") and guardado != i["ticker_yahoo"]:
            if i["ticker_yahoo_xtb"] == i["ticker_yahoo"]:
                i["ticker_yahoo_xtb"] = guardado
            i["ticker_yahoo"] = guardado
    no_universo = {i["ticker_xtb"] for i in todos}
    if lista_xtb:  # só com a lista completa da XTB se sabe se um ticker não existe
        fora = sorted(set(confirmacoes) - no_universo)
        if fora:
            log.warning("confirmacoes.csv: %s ticker(s) fora do universo: %s", len(fora), ", ".join(fora))
    antigo_radar = {a["ticker"]: a for a in _ler_json(saida / "radar.json", {}).get("acoes", [])}
    antigo_meta = _ler_json(saida / "meta.json", {})

    # decisões sobre extraordinários tomadas na app (conta Supabase), juntas às dos CSV
    conta = dec.ler_da_conta()
    # as decisões da conta NÃO mexem nos dados públicos, que só usam os CSV: assim o site não mostra
    # em que ações se decidiu. O aviso continua publicado e a app de quem decidiu esconde-o; para as
    # confirmações, calcula-se à parte a versão da conta (ver pessoais.py)
    extras_conta, rejeitados_conta = dec.juntar(extras, rejeitados, conta)
    decisoes = pessoais.decisoes_por_acao(conta)
    com_versao = pessoais.com_versao_propria(conta, extras_conta, extras) & no_universo
    privados: dict[str, dict] = {}
    # alertas: carteira (ticker + quantidade), favoritos e escolhas — só com a chave do motor
    ctx_alertas = al.ler_contexto()

    if tickers:
        pedidos = {t.upper() for t in tickers}
        itens = [i for i in todos if i["ticker_xtb"] in pedidos]
        for t in sorted(pedidos - no_universo):
            log.warning("%s não está no universo — ignorado", t)
    elif limite:
        itens = todos[:limite]
    else:
        itens = triagem.ordem(todos, hoje, {t: a.get("atualizado_em", "") for t, a in antigo_radar.items()})
        # PRIVACIDADE: a ordem é igual para todas. Nunca pôr à frente (nem esconder no registo) as
        # ações da carteira, dos favoritos ou das decisões: o registo e as horas dos dados são
        # públicos, e comparando várias execuções descobria-se quais são.
    agendados = len(itens)
    prazo = None if (tickers or limite) else inicio + (minutos if minutos is not None else _minutos_dados()) * 60

    novos, sem_dividendos, erros, processados = {}, [], [], set()
    bloqueios, interrompido = 0, None
    composicoes_pedidas = decisoes_falhadas = 0
    n = 0
    while n < len(itens):
        item = itens[n]
        if prazo and time.time() >= prazo:
            interrompido = "tempo"
            log.warning("Tempo esgotado: faltam %s instrumentos, ficam para a próxima execução", len(itens) - n)
            break
        n += 1
        t = item["ticker_xtb"]
        log.info("[%s/%s] %s (%s)", n, len(itens), t, item["ticker_yahoo"])
        conhecido = triagem.no_radar(t) or t in antigo_radar
        try:
            if not item["ticker_yahoo"]:
                item["ticker_yahoo"], _, _ = _descobrir(f, cache, item, hoje, pasta_universo)
            if not conhecido:  # instrumento novo ou a rever: verificação leve primeiro
                simbolo, pagou = _verificar_rapido(f, cache, item, hoje, pasta_universo, meses)
                if simbolo != item["ticker_yahoo"]:
                    if item.get("ticker_yahoo_xtb") == item["ticker_yahoo"]:
                        item["ticker_yahoo_xtb"] = simbolo
                    item["ticker_yahoo"] = simbolo
                if not pagou:
                    triagem.marcar(t, "sem_dividendos", hoje, simbolo)
                    processados.add(t)
                    sem_dividendos.append(t)
                    continue
            try:
                precos, div = cache.historico(item["ticker_yahoo"], hoje)
            except Bloqueado:
                raise
            except ErroFornecedor:
                item["ticker_yahoo"], precos, div = _descobrir(f, cache, item, hoje, pasta_universo)
            perfil = _em_portugues(cache.perfil(item["ticker_yahoo"], agora), termos)
            fx = f.obter_cambio(perfil.get("moeda"))
            cx = _cotacao_xtb(f, cache, item, agora)
            r = analisar(item, precos, div, perfil, fx, hoje, p, extras.get(t), cx,
                         rejeitados.get(t), confirmacoes.get(t))
            privado = None
            if t in com_versao:
                try:
                    privado = analisar(item, precos, div, perfil, fx, hoje, p, extras_conta.get(t), cx,
                                       rejeitados_conta.get(t), confirmacoes.get(t))
                except Exception:  # noqa: BLE001 — nada no registo (público) que diga qual é a ação
                    decisoes_falhadas += 1
            # a mesma empresa noutras bolsas/moedas da XTB (mesmo ISIN), com a versão em EUR primeiro
            if item.get("versoes_xtb"):
                r["detalhe"]["versoes_xtb"] = item["versoes_xtb"]
            # ETF: 10 maiores posições, setores e TER (renovados de 30 em 30 dias; no máximo
            # LIMITE_COMPOSICOES pedidos novos por noite). A data de cada uma não se publica.
            if r["resumo"]["categoria"] == "ETF":
                comp, pedida = cache.composicao(item["ticker_yahoo"], agora, pedir=composicoes_pedidas < LIMITE_COMPOSICOES)
                composicoes_pedidas += pedida
                if comp is not None:
                    r["detalhe"]["composicao"] = {**{k: v for k, v in comp.items() if k != "obtida_em"}, "setores": [{**x, "setor": termos.setor(x["setor"]) or x["setor"]}
                                                                     for x in comp.get("setores", [])]}
            # nesta fase só se usam traduções já guardadas; as novas são pedidas no fim,
            # pela ordem da pontuação (as ações do topo do radar primeiro)
            desc = trad.descricao(t, perfil.get("descricao"), so_cache=True)
            _aplicar_descricao(r["detalhe"], desc)
            if desc["estado"] == "indisponivel":
                pendentes_traducao[t] = perfil["descricao"]
        except Bloqueado as e:
            bloqueios += 1
            n -= 1  # o mesmo instrumento fica por fazer (ou é tentado outra vez)
            if bloqueios >= 3:
                interrompido = "bloqueio"
                log.error("O Yahoo continua a recusar pedidos (%s): paro por hoje", e)
                break
            log.warning("O Yahoo está a recusar pedidos (%s): pausa de %s s", e, pausa_bloqueio)
            time.sleep(pausa_bloqueio)
            continue
        except Exception as e:  # noqa: BLE001 — um instrumento nunca pode parar o pipeline
            log.error("%s: %s", t, e)
            processados.add(t)
            nao_encontrado = isinstance(e, ErroFornecedor) and "não encontrado" in str(e)
            if nao_encontrado and not conhecido:
                # instrumento novo que o Yahoo não tem: só fica contado na triagem (são muitos)
                triagem.marcar(t, "sem_simbolo", hoje, erro=str(e))
                continue
            triagem.marcar(t, "erro", hoje, erro=str(e))
            erros.append({"ticker": t, "ticker_yahoo": item.get("ticker_yahoo"), "erro": str(e)})
            continue
        processados.add(t)
        if not r["resumo"]["pagou_recentemente"]:
            triagem.marcar(t, "sem_dividendos", hoje, item["ticker_yahoo"])
            sem_dividendos.append(t)
            cache.apagar(item["ticker_yahoo"])
            (saida / "acoes" / f"{t}.json").unlink(missing_ok=True)
            continue
        triagem.marcar(t, "dividendos", hoje, item["ticker_yahoo"])
        r["resumo"]["atualizado_em"] = agora.isoformat(timespec="seconds")
        r["detalhe"]["atualizado_em"] = r["resumo"]["atualizado_em"]
        r["resumo"]["desatualizado"] = False
        _escrever(saida / "acoes" / f"{t}.json", r["detalhe"])
        novos[t] = r["resumo"]
        if privado:
            privados[t] = privado
    triagem.guardar()
    if decisoes_falhadas:
        log.warning("Há decisões da conta que deram erro e não foram aplicadas")

    # preço desatualizado / já não negociada: compara com as outras ações da mesma bolsa
    # processadas nesta execução (num feriado ou numa falha geral do Yahoo, ninguém sai)
    q = p.get("qualidade") or PARAMETROS_PADRAO["qualidade"]
    for r in novos.values():
        r.pop("fora_do_ranking", None)
    qualidade.marcar_desatualizados(list(novos.values()), q)
    # empresa a ser comprada (confirmacoes.csv): fora do ranking e das sugestões, com aviso
    for r in novos.values():
        if r.get("aquisicao") and not r.get("fora_do_ranking"):
            r["fora_do_ranking"] = "a_ser_comprada"
    for t, r in novos.items():
        if r.get("fora_do_ranking"):
            ficheiro = saida / "acoes" / f"{t}.json"
            detalhe = _ler_json(ficheiro, None)
            if detalhe:
                detalhe["preco_qualidade"], detalhe["fora_do_ranking"] = r["preco_qualidade"], r["fora_do_ranking"]
                _escrever(ficheiro, detalhe)

    com_erro = {e["ticker"] for e in erros}
    resultado = dict(novos)
    # o que não foi atualizado agora (ou falhou) mantém a versão anterior, se ainda estiver no universo
    for t, a in antigo_radar.items():
        if t in resultado or t not in no_universo or (t in processados and t not in com_erro):
            continue
        try:
            idade = (agora - dt.datetime.fromisoformat(a.get("atualizado_em") or "")).total_seconds() / 86400
        except (ValueError, TypeError):
            idade = 99
        resultado[t] = {**a, "desatualizado": t in com_erro or idade > 2}
    # o mesmo pagamento (data e valor) em ações sem repetição (ex.: fusão): tratado como especial
    pp_ = p["pontuacao"]
    peso_rend = pp_["peso_rendimento"] / ((pp_["peso_rendimento"] + pp_["peso_consistencia"] + pp_["peso_preco"]) or 1)
    antes = {t: len(r.get("avisos", [])) for t, r in novos.items()}
    pessoais.completar(privados, novos, copy.deepcopy(list(resultado.values())) if privados else [], peso_rend)
    n_rep = recorrencia.marcar_repetidos(list(resultado.values()), peso_rend)
    for t, r in novos.items():
        if len(r.get("avisos", [])) != antes[t]:
            ficheiro = saida / "acoes" / f"{t}.json"
            detalhe = _ler_json(ficheiro, None)
            if detalhe:
                detalhe.update(avisos=r["avisos"], recorrencia=r["recorrencia"], pontuacao=r["pontuacao"])
                _escrever(ficheiro, detalhe)

    # as que estão fora do ranking (preço desatualizado) vão para o fim, sem posição
    resumos = sorted(resultado.values(), key=lambda x: (bool(x.get("fora_do_ranking")), -x["pontuacao"]["total"]))
    i = 0
    for r in resumos:
        if r.get("fora_do_ranking"):
            r["posicao_ranking"] = None
        else:
            i += 1
            r["posicao_ranking"] = i
    controlos = _controlos(resumos)
    controlos["pagamento_repetido"] = n_rep
    rever = sum(1 for r in novos.values() if any(a.get("codigo") == "confirmacao_rever" for a in r.get("avisos", [])))
    if rever:
        log.warning("confirmacoes.csv: %s ação(ões) com confirmações à mão por rever", rever)
    if any(controlos[k] for k in ("duvidoso", "preco_desatualizado", "nao_negociada", "fora_do_intervalo")):
        log.warning("Controlo dos preços: %s", ", ".join(f"{k}={v}" for k, v in controlos.items() if v))
    else:
        log.info("Controlo dos preços: %s", ", ".join(f"{k}={v}" for k, v in controlos.items() if v) or "tudo bem")
    for t in set(antigo_radar) - set(resultado):
        (saida / "acoes" / f"{t}.json").unlink(missing_ok=True)

    # traduções novas: primeiro as ações com melhor pontuação, até aos limites de segurança
    for r in resumos:
        t = r["ticker"]
        if t not in pendentes_traducao or t not in novos:
            continue
        desc = trad.descricao(t, pendentes_traducao[t])
        if desc["estado"] == "traduzida":
            ficheiro = saida / "acoes" / f"{t}.json"
            detalhe = _ler_json(ficheiro, None)
            if detalhe:
                _aplicar_descricao(detalhe, desc)
                _escrever(ficheiro, detalhe)
        if trad.parado:
            break

    # erros de execuções anteriores que ainda não foram resolvidos
    erros = [e for e in antigo_meta.get("erros", []) if e["ticker"] not in processados
             and e["ticker"] in no_universo and triagem.estado(e["ticker"]) == "erro"] + erros
    manuais = {i["ticker_xtb"] for i in todos if i.get("origem") == "manual"}
    sem_div_manual = sorted(t for t in manuais if triagem.estado(t) == "sem_dividendos")
    completa = not interrompido and not tickers and not limite

    cambios = _ler_json(saida / "cambios.json", {}).get("eur_por_unidade", {})
    for m in sorted({r["moeda"] for r in novos.values() if r.get("moeda")}
                    | {r["cotacao_xtb"]["moeda"] for r in novos.values() if r.get("cotacao_xtb", {}).get("moeda")}):
        cambios[m] = f.obter_cambio(m)

    # Saúde da atualização noturna (a app avisa ao fim de 3 noites seguidas com problemas).
    # Uma noite falhada que nem chega a publicar também é detetada pela app: a data da última
    # noite bem-sucedida deixa de avançar.
    noturna = (os.environ.get("RADAR_EXECUCAO") or "").strip().lower() == "noturna"
    ultima_noite_ok = antigo_meta.get("ultima_noite_ok")
    noites_com_problemas = antigo_meta.get("noites_com_problemas", 0)
    if noturna:
        if interrompido == "bloqueio" or (agendados and len(processados) == 0):
            noites_com_problemas += 1
        else:
            noites_com_problemas, ultima_noite_ok = 0, agora.isoformat(timespec="seconds")

    meta = {
        "gerado_em": agora.isoformat(timespec="seconds"),
        "ultima_noite_ok": ultima_noite_ok,
        "noites_com_problemas": noites_com_problemas,
        "data_referencia": hoje.isoformat(),
        "fornecedor": f.nome,
        "tipo_atualizacao": "completa" if completa else "parcial",
        # só a contagem
        "atualizados_nesta_execucao": len(novos),
        "ultima_atualizacao_completa": (agora.isoformat(timespec="seconds") if completa
                                        else antigo_meta.get("ultima_atualizacao_completa")),
        "total_universo": len(todos),
        "total_radar": len(resumos),
        # só os da lista manual (os da lista XTB sem dividendos são milhares: ficam só contados)
        "sem_dividendos_recentes": sem_div_manual,
        "universo": resumo_universo,
        "triagem": {"agendados": agendados, "processados": len(processados),
                    "por_processar": agendados - len(processados), "interrompido": interrompido,
                    "sem_dividendos_nesta_execucao": len(sem_dividendos),
                    "estados": triagem.contagem()},
        # por ordem alfabética
        "erros": sorted(erros[-500:], key=lambda e: e["ticker"]),
        # decisões da conta: só contagens (o meta.json é público)
        "decisoes_conta": {"lidas": conta is not None, "total": len(conta or [])},
        # controlo da qualidade dos preços (só contagens)
        "controlos": controlos,
        "duracao_segundos": round(time.time() - inicio, 1),
        "aviso": "Ferramenta de apoio pessoal. Não constitui aconselhamento financeiro nem fiscal.",
    }
    # lista de possíveis extraordinários (a confirmar ou rejeitar nas Definições da app)
    suspeitos = [{"ticker": r["ticker"], "nome": r["nome"], "moeda": r["moeda"], **s}
                 for r in resumos for s in r.get("extraordinarios_suspeitos", [])]
    meta["total_extraordinarios_suspeitos"] = len(suspeitos)
    # a cópia pública (data/traducoes.json) permite recuperar as traduções e a contagem do mês
    # se a cache local do GitHub se perder, sem gastar a quota outra vez
    trad.guardar(copia_publica=saida / "traducoes.json")
    meta["traducoes"] = trad.resumo()
    meta["traducoes"]["por_traduzir"] = sum(1 for r in resumos if r["ticker"] in pendentes_traducao
                                            and r["ticker"] not in trad.dados["descricoes"])
    meta["termos_sem_traducao"] = termos.relatorio()
    _escrever(saida / "extraordinarios_suspeitos.json", {"gerado_em": meta["gerado_em"], "suspeitos": suspeitos})
    _escrever(saida / "radar.json", {"gerado_em": meta["gerado_em"], "acoes": resumos})
    # tamanho real (sem compressão), para a app mostrar o progresso na primeira abertura
    meta["tamanho_radar"] = (saida / "radar.json").stat().st_size
    meta["alertas_preco"] = bool(antigo_meta.get("alertas_preco"))
    # alertas da carteira e dos favoritos (no registo só contagens: o repositório é público)
    anteriores = pessoais.ler_anteriores()
    if ctx_alertas is not None:
        try:
            # os alertas usam a versão da conta, comparada com a versão da conta da noite anterior
            novos_al, antigos_al, mudou = pessoais.para_alertas(
                {r["ticker"]: r for r in resumos}, antigo_radar, privados, decisoes if conta is not None else None,
                anteriores, com_versao)
            itens_alerta = al.calcular(novos_al, antigos_al, ctx_alertas, hoje, p["pagamentos"]["tolerancia_igual"], mudou,
                                       primeira_vez_precos=not meta["alertas_preco"])
            novos_alertas = al.registar(itens_alerta)
            if novos_alertas is not None:
                meta["alertas_preco"] = True  # já começaram: daqui em diante, um aviso por mudança
            log.info("Alertas: %s calculados, %s novos", len(itens_alerta), novos_alertas if novos_alertas is not None else "?")
        except Exception as e:  # noqa: BLE001 — só o tipo: o texto do erro podia ter tickers
            log.error("Não foi possível calcular os alertas (%s)", type(e).__name__)
    if conta is not None:  # sem ler as decisões, as versões guardadas ficam como estão
        pessoais.guardar(privados, decisoes, com_versao & {r["ticker"] for r in resumos}, meta["gerado_em"])
    # estado de cada instrumento do universo (para o ecrã "Universo" da app)
    no_radar = {r["ticker"] for r in resumos}
    _escrever(saida / "universo.json", {"gerado_em": meta["gerado_em"], "instrumentos": {
        i["ticker_xtb"]: {"n": i.get("nome") or "", "o": "manual" if i.get("origem") == "manual" else "xtb",
                          "e": "radar" if i["ticker_xtb"] in no_radar else (triagem.estado(i["ticker_xtb"]) or "por_verificar")}
        for i in todos}})
    _escrever(saida / "cambios.json", {"gerado_em": meta["gerado_em"], "base": "EUR",
                                       "eur_por_unidade": cambios})
    _escrever(saida / "meta.json", meta)
    _escrever(saida / "definicoes_padrao.json", p)
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gera os dados do Radar de Dividendos.")
    ap.add_argument("--saida", default=str(RAIZ / "data"), help="pasta onde gravar os JSON")
    ap.add_argument("--tickers", help="lista separada por vírgulas (tickers XTB)")
    ap.add_argument("--limite", type=int)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # acentos no terminal do Windows
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        stream=sys.stdout)
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    meta = executar(Path(a.saida), a.tickers.split(",") if a.tickers else None, a.limite)
    print(f"\nConcluído ({meta['tipo_atualizacao']}): {meta['atualizados_nesta_execucao']} "
          f"atualizadas, {meta['total_radar']} no radar, {len(meta['sem_dividendos_recentes'])} sem "
          f"dividendos recentes, {len(meta['erros'])} erros, {meta['duracao_segundos']} s.")
    for e in meta["erros"]:
        print(f"  ERRO {e['ticker']}: {e['erro']}")


if __name__ == "__main__":
    main()
