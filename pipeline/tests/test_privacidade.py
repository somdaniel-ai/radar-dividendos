"""O que é público (registo, data/) e a cache não podem mostrar as ações da carteira/favoritos/decisões."""
import datetime as dt
import json
import logging

import pandas as pd
import pytest

from radar import alertas as al
from radar import decisoes as dec
from radar import gerar, pessoais, telegram
from radar.fornecedores import Bloqueado
from tests.test_gerar import LISBOA, Falso

DIA = dt.datetime(2026, 11, 24, 3, 0, tzinfo=LISBOA)
TICKERS = [f"T{i:02d}.US" for i in range(12)]
PESSOAIS = ["T07.US", "T10.US", "T11.US"]  # as últimas: se fossem à frente, notava-se


class Limitado(Falso):
    """O Yahoo bloqueia ao fim de `maximo` históricos (a execução fica a meio)."""

    def __init__(self, preco=10.0, maximo=999):
        super().__init__(preco)
        self.n, self.maximo, self.ordem = 0, maximo, []

    def obter_historico(self, ticker, desde=None):
        if self.n >= self.maximo:
            raise Bloqueado("Too Many Requests")
        self.n += 1
        self.ordem.append(ticker)
        return super().obter_historico(ticker, desde)


def _universo(pasta):
    pasta.mkdir(parents=True)
    (pasta / "sufixos.csv").write_text("sufixo_xtb,sufixo_yahoo\n.US,\n", encoding="utf-8")
    (pasta / "universo_xtb.csv").write_text("ticker_xtb,nome,tipo,ativo,ticker_yahoo\n" + "".join(
        f"{t},Empresa,ACAO,sim,\n" for t in TICKERS), encoding="utf-8")
    return pasta


def _ler(pasta):
    out = {}
    for f in sorted(pasta.rglob("*")):
        if f.is_file():
            nome = f.relative_to(pasta).as_posix()
            if f.suffix == ".json":
                d = json.loads(f.read_text(encoding="utf-8"))
                if nome == "meta.json":
                    d = {k: v for k, v in d.items() if k not in ("duracao_segundos", "decisoes_conta", "alertas_preco")}  # só dizem se há conta ligada
                out[nome] = json.dumps(d)  # mantém a ordem das chaves: também conta
            elif f.suffix != ".gz":  # o gzip leva a hora a que foi escrito
                out[nome] = f.read_text(encoding="utf-8")
            else:
                out[nome] = pd.read_csv(f).to_csv()
    return out


def _correr(base, monkeypatch, caplog, com_conta):
    ctx = {"carteira": {t: 5.0 for t in PESSOAIS[:2]}, "favoritos": PESSOAIS[2:], "escolhas": al.escolhas({}),
           "ultimo_envio": None}
    conta = [{"ticker": "T07.US", "data": "2026-06-15", "decisao": "rejeitar", "valor_extra": 0.0},
             {"ticker": "T10.US", "data": "2026-07-15", "decisao": "confirmar", "valor_extra": 0.15},
             {"ticker": "T11.US", "data": "2026-04-15", "decisao": "confirmar", "valor_extra": 0.15}]
    guardados = {}

    def rpc(nome, corpo, sessao=None):
        if nome == "analises_motor":
            return list(guardados.values())
        assert nome == "registar_analises"
        guardados.update({x["ticker"]: x for x in corpo["itens"]})
        return len(corpo["itens"])
    monkeypatch.setattr(pessoais, "_rpc", rpc)
    monkeypatch.setattr(pessoais, "chave_motor", lambda: "x" * 64 if com_conta else "")
    monkeypatch.setattr(al, "ler_contexto", lambda: ctx if com_conta else None)
    monkeypatch.setattr(dec, "ler_da_conta", lambda: conta if com_conta else None)
    monkeypatch.setattr(al, "registar", lambda itens: len(itens))
    uni, saida, cache = _universo(base / "universo"), base / "data", base / "cache"
    caplog.clear()
    ordens = []
    # noite completa; noite cortada a meio; a seguinte continua; outra completa
    for dia, maximo in ((0, 999), (1, 5), (2, 4), (3, 999)):
        f = Limitado(10.0 - dia, maximo)
        gerar.executar(saida, fornecedor=f, pasta_cache=cache, pasta_universo=uni,
                       agora=DIA + dt.timedelta(days=dia), pausa_bloqueio=0)
        ordens.append(f.ordem)
    registo = [r.getMessage() for r in caplog.records if not r.getMessage().startswith(("Alertas:", "Versões pessoais guardadas"))]
    if com_conta:
        assert set(guardados) == {"T10.US", "T11.US"}  # as confirmações foram mesmo calculadas, à parte
        assert all(g["resumo"]["dividendo"]["num_extraordinarios"] == 1 for g in guardados.values())
    return registo, _ler(saida), _ler(cache), ordens


def test_com_e_sem_carteira_tudo_o_que_e_publico_fica_igual(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    com = _correr(tmp_path / "com", monkeypatch, caplog, True)
    sem = _correr(tmp_path / "sem", monkeypatch, caplog, False)
    assert com[0] == sem[0]  # registo do GitHub
    assert com[1] == sem[1]  # site publicado
    assert com[2] == sem[2]  # cache do GitHub
    assert com[3] == sem[3]
    # depois de uma noite cortada continua-se pelas que ficaram para trás
    assert com[3][1] == [t[:3] for t in TICKERS[:5]] and com[3][2] == [t[:3] for t in TICKERS[5:9]]
    assert not any("•••" in x for x in com[0])


def test_erro_nos_alertas_nao_mostra_o_ticker(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(dec, "ler_da_conta", lambda: None)
    monkeypatch.setattr(al, "ler_contexto", lambda: {"carteira": {"T07.US": 1.0}, "favoritos": [], "escolhas": {}})

    def falhar(*a, **k):
        raise KeyError("T07.US")
    monkeypatch.setattr(al, "calcular", falhar)
    caplog.set_level(logging.WARNING)
    meta = gerar.executar(tmp_path / "data", fornecedor=Falso(), pasta_cache=tmp_path / "cache",
                          pasta_universo=_universo(tmp_path / "u"), agora=DIA)
    assert meta["total_radar"] == 12  # o motor continua
    assert "KeyError" in caplog.text and "T07" not in caplog.text


def test_decisao_da_conta_com_erro_nao_aparece_no_registo(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(dec, "ler_da_conta", lambda: [
        {"ticker": "T07.US", "data": "2026-06-15", "decisao": "confirmar", "valor_extra": 0.1}])
    original = gerar.analisar

    def analisar(item, *a, **k):
        if a[6]:
            raise ValueError("decisão estragada T07.US")
        return original(item, *a, **k)
    monkeypatch.setattr(gerar, "analisar", analisar)
    caplog.set_level(logging.WARNING)
    meta = gerar.executar(tmp_path / "data", fornecedor=Falso(), pasta_cache=tmp_path / "cache",
                          pasta_universo=_universo(tmp_path / "u"), agora=DIA)
    assert meta["erros"] == [] and meta["total_radar"] == 12
    assert "não foram aplicadas" in caplog.text and "T07" not in caplog.text


@pytest.mark.parametrize("erro", [KeyError("T07.US"), ValueError("T07.US 37,04 ações")])
def test_telegram_erro_inesperado_so_mostra_o_tipo(erro, monkeypatch, capsys):
    monkeypatch.setenv("SUPABASE_CHAVE_MOTOR", "x")

    def falhar(**k):
        raise erro
    monkeypatch.setattr(telegram, "diario", falhar)
    assert telegram.main([]) == 1
    saida = capsys.readouterr()
    assert type(erro).__name__ in saida.out and "T07" not in saida.out + saida.err


def test_telegram_nao_repete_a_descricao_do_erro():
    import io
    import urllib.error

    def abrir(pedido, timeout=None):
        corpo = json.dumps({"description": "Bad Request: can't parse entities near T07.US"}).encode()
        raise urllib.error.HTTPError("https://x", 400, "Bad Request", {}, io.BytesIO(corpo))
    with pytest.raises(RuntimeError) as e:
        telegram.enviar_telegram("t", "c", "m", abrir)
    assert str(e.value) == "Telegram: HTTP 400 can't parse entities"
