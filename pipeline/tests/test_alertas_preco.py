"""Alertas "preço duvidoso" e "preço desatualizado": juntos na primeira noite, depois só quando mudam."""
import copy
import datetime as dt
import json
import logging

import pandas as pd
import pytest

from radar import alertas as al
from radar import decisoes as dec
from radar import gerar, pessoais
from radar import telegram as tg
from tests.test_alertas import HOJE, LIS, Rede, acao, ctx, segredos  # noqa: F401 — "segredos" é um fixture
from tests.test_gerar import Falso
from tests.test_privacidade import DIA, _universo


def com_preco(estado, data_fecho="2026-11-26", **k):
    return acao(preco_qualidade={"estado": estado, "nota": f"Nota {estado}.", "data_fecho": data_fecho}, **k)


def calcular(agora, antes, c=None, primeira=False):
    return al.calcular({"TWO.US": agora}, {"TWO.US": antes}, c or ctx(), HOJE, primeira_vez_precos=primeira)


@pytest.mark.parametrize("estado,tipo,chave", [
    ("duvidoso", "preco_duvidoso", "duvidoso|TWO.US|2026-S48"),
    ("desatualizado", "preco_desatualizado", "parado|TWO.US|2026-11-26"),
    ("nao_negociada", "preco_desatualizado", "parado|TWO.US|2026-11-26")])
def test_avisa_so_quando_muda(estado, tipo, chave):
    r = calcular(com_preco(estado), com_preco("ok"))
    assert [(x["tipo"], x["chave"], x["ticker"]) for x in r] == [(tipo, chave, "TWO.US")]
    assert f"Nota {estado}." in r[0]["texto"] and len(r[0]["texto"]) < 2000
    assert calcular(com_preco(estado), com_preco(estado)) == []  # na noite seguinte não repete


def test_outros_estados_do_preco_nao_avisam():
    for estado in ("ok", "cotacao_antiga", "sem_cotacao", "corrigido_moeda"):
        assert calcular(com_preco(estado), com_preco("ok")) == []
    assert calcular(com_preco("nao_negociada"), com_preco("desatualizado")) == []  # é a mesma paragem
    assert calcular(acao(), acao()) == []  # sem informação do preço


def test_ligados_por_defeito_e_podem_desligar_se():
    e = al.escolhas({"nova_ex": {"favoritos": False}})  # quem já tinha escolhas suas recebe os novos ligados
    assert e["preco_duvidoso"] == e["preco_desatualizado"] == {"carteira": True, "favoritos": True}
    favorito = ctx({}, ["TWO.US"])
    assert len(calcular(com_preco("duvidoso"), com_preco("ok"), favorito)) == 1
    desligado = ctx({}, ["TWO.US"], preco_duvidoso={"favoritos": False})
    assert calcular(com_preco("duvidoso"), com_preco("ok"), desligado) == []
    assert calcular(com_preco("duvidoso"), com_preco("ok"), desligado, primeira=True) == []


def test_primeira_noite_um_so_alerta_e_uma_so_mensagem():
    estados = {f"T{i:02d}.US": ["duvidoso", "desatualizado", "nao_negociada", "ok"][i % 4] for i in range(60)}
    novos = {t: com_preco(e, ticker=t) for t, e in estados.items()}
    antes = {t: com_preco("ok", ticker=t) for t in estados}
    r = al.calcular(novos, antes, ctx({t: 1.0 for t in list(estados)[:30]}, list(estados)[30:]), HOJE, primeira_vez_precos=True)
    assert len(r) == 1 and r[0]["ticker"] is None
    assert r[0]["titulo"] == "Preços a confirmar em 45 ações tuas" and len(r[0]["texto"]) <= 2000
    assert all((t in r[0]["texto"]) == (e != "ok") for t, e in estados.items())
    assert len(tg.mensagens(r, dt.datetime(2026, 11, 27, 8, 30, tzinfo=LIS))) == 1
    # muitas ações: o texto tem um limite na base de dados
    muitas = {f"TICKER{i}.US": com_preco("duvidoso") for i in range(300)}
    texto = al.calcular(muitas, {}, ctx({t: 1.0 for t in muitas}), HOJE, primeira_vez_precos=True)[0]["texto"]
    assert "e mais 260" in texto and len(texto) <= 2000
    # os outros alertas dessa noite continuam a sair
    outro = calcular(com_preco("duvidoso", abaixo_preco_justo_historico=True), com_preco("ok"), primeira=True)
    assert sorted(x["tipo"] for x in outro) == ["abaixo_justo", "preco_duvidoso"]


class Precos(Falso):
    """T07 parada há muitos dias; as de `longe` com a cotação 30% acima do último fecho."""

    def __init__(self, longe):
        super().__init__(10.0)
        self.longe = longe

    def obter_historico(self, ticker, desde=None):
        df, div = super().obter_historico(ticker, desde)
        return (df[df.index <= pd.Timestamp("2026-11-12")] if ticker == "T07" else df), div

    def obter_perfil(self, ticker):
        return {**super().obter_perfil(ticker), "preco": 13.0 if ticker in self.longe else 10.0}


def test_do_motor_ao_telegram_sem_nomes_nos_registos(tmp_path, monkeypatch, caplog, segredos, capsys):  # noqa: F811
    contexto = {"carteira": {"T07.US": 5.0, "T10.US": 5.0}, "favoritos": ["T11.US"], "escolhas": al.escolhas({}), "ultimo_envio": None}
    guardados, falhar = {}, [True]

    def registar(itens):
        if falhar[0]:
            return None  # o Supabase não respondeu
        novos = [x for x in itens if x["chave"] not in guardados]
        guardados.update({x["chave"]: x for x in novos})
        return len(novos)
    monkeypatch.setattr(al, "ler_contexto", lambda: contexto)
    monkeypatch.setattr(al, "registar", registar)
    monkeypatch.setattr(dec, "ler_da_conta", lambda: None)
    monkeypatch.setattr(pessoais, "ler_anteriores", lambda: None)
    caplog.set_level(logging.INFO)
    uni = _universo(tmp_path / "u")

    def noite(dia, longe):
        return gerar.executar(tmp_path / "data", fornecedor=Precos(longe), pasta_cache=tmp_path / "cache", pasta_universo=uni,
                              agora=DIA + dt.timedelta(days=dia), pausa_bloqueio=0)
    de_preco = lambda: [x for x in guardados.values() if x["tipo"].startswith("preco_")]  # noqa: E731

    # se não ficou guardado, a noite seguinte ainda é a primeira
    assert noite(0, {"T10"})["alertas_preco"] is False
    falhar[0] = False
    assert noite(1, {"T10"})["alertas_preco"] is True
    assert [x["chave"] for x in de_preco()] == ["preco|inicio"]
    assert "T07.US" in de_preco()[0]["texto"] and "T10.US" in de_preco()[0]["texto"] and "T11.US" not in de_preco()[0]["texto"]
    noite(2, {"T10"})
    assert len(de_preco()) == 1
    noite(3, {"T10", "T11"})  # agora outra: um aviso só para essa
    assert [x["ticker"] for x in de_preco()] == [None, "T11.US"]

    pendentes = [{**x, "id": x["chave"]} for x in guardados.values()]
    rede = Rede({"alertas": {}, "ultimo_envio": None, "carteira": {}, "favoritos": []}, pendentes)
    tg.diario(dt.datetime(2026, 11, 28, 8, 31, tzinfo=LIS), abrir=rede)
    assert len(rede.enviadas) == 1 and "T11.US" in rede.enviadas[0]

    # registos públicos: nenhuma linha dos alertas ou dos preços com nomes
    saida = capsys.readouterr()
    texto_envio = saida.out + saida.err
    linhas = [r.getMessage() for r in caplog.records if "lerta" in r.getMessage() or "preço" in r.getMessage().lower()]
    assert linhas and not any(t in x for x in [*linhas, texto_envio] for t in ("T07", "T10", "T11"))
    assert not any("alerta" in f.read_text(encoding="utf-8").lower() and "preco|inicio" in f.read_text(encoding="utf-8")
                   for f in (tmp_path / "data").rglob("*.json"))
    assert json.loads((tmp_path / "data" / "meta.json").read_text(encoding="utf-8"))["alertas_preco"] is True


def test_nao_muda_os_dados_recebidos():
    a, b = com_preco("duvidoso"), com_preco("ok")
    c, d = copy.deepcopy(a), copy.deepcopy(b)
    calcular(a, b)
    assert (a, b) == (c, d)
