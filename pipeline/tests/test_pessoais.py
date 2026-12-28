"""A versão da conta: calculada à parte, guardada só no Supabase e usada nos alertas."""
import datetime as dt
import json
import logging

from radar import alertas as al
from radar import decisoes as dec
from radar import gerar, pessoais
from tests.test_gerar import LISBOA, Falso, _radar, _universo

DIA = dt.datetime(2026, 11, 24, 3, 0, tzinfo=LISBOA)
CONF = {"ticker": "BBB.US", "data": "2026-07-15", "decisao": "confirmar", "valor_extra": 0.15}
REJ = {"ticker": "AAA.US", "data": "2026-06-15", "decisao": "rejeitar", "valor_extra": 0.0}


class Conta:
    """O Supabase de mentira: decisões + as duas funções da migração 0006."""

    def __init__(self, monkeypatch, decisoes):
        self.decisoes, self.linhas, self.alertas, self.pedidos, self.falhar = decisoes, {}, [], [], False
        monkeypatch.setattr(dec, "ler_da_conta", lambda: self.decisoes)
        monkeypatch.setattr(pessoais, "chave_motor", lambda: "x" * 64)
        monkeypatch.setattr(pessoais, "_rpc", self.rpc)
        ctx = {"carteira": {"BBB.US": 10.0}, "favoritos": [], "escolhas": al.escolhas({}), "ultimo_envio": None}
        for e in ctx["escolhas"].values():
            if isinstance(e, dict) and "carteira" in e:
                e["carteira"] = True
        monkeypatch.setattr(al, "ler_contexto", lambda: ctx)
        monkeypatch.setattr(al, "registar", lambda itens: self.alertas.append(itens) or len(itens))

    def rpc(self, nome, corpo, sessao=None):
        self.pedidos.append(nome)
        if self.falhar:
            raise RuntimeError(f"{nome}: HTTP 404 BBB.US")
        if nome == "analises_motor":
            return [{k: x[k] for k in ("ticker", "decisoes", "resumo")} for x in self.linhas.values()]
        json.dumps(corpo)  # tem de poder ir por JSON
        self.linhas.update({x["ticker"]: json.loads(json.dumps(x)) for x in corpo["itens"]})
        if corpo["manter"] is not None:
            self.linhas = {t: x for t, x in self.linhas.items() if t in corpo["manter"]}
        return len(corpo["itens"])


def _correr(tmp_path, dia=0, **k):
    return gerar.executar(tmp_path / "data", fornecedor=Falso(), pasta_cache=tmp_path / "cache",
                          pasta_universo=tmp_path / "u", agora=DIA + dt.timedelta(days=dia), **k)


def test_publico_neutro_e_versao_da_conta_igual_a_do_csv(tmp_path, monkeypatch):
    _universo(tmp_path / "u")
    conta = Conta(monkeypatch, [CONF, REJ])
    _correr(tmp_path)
    publico = _radar(tmp_path / "data")
    # público: a BBB fica igual às outras, que têm os mesmos dados
    assert publico["BBB.US"]["pontuacao"] == publico["CCC.US"]["pontuacao"]
    assert publico["BBB.US"]["dividendo"]["num_extraordinarios"] == 0
    # só a confirmação tem versão própria (uma rejeição não muda contas)
    assert set(conta.linhas) == {"BBB.US"}
    minha = conta.linhas["BBB.US"]
    assert minha["decisoes"] == [{"data": "2026-07-15", "decisao": "confirmar", "valor_extra": 0.15}]
    assert minha["resumo"]["dividendo"]["num_extraordinarios"] == 1
    assert [h for h in minha["historico"] if h["extraordinario"]] == [
        {"data": "2026-07-15", "valor": 0.2, "extraordinario": True, "parte_extraordinaria": 0.15}]

    # é exatamente o que o motor calculava antes, com a mesma decisão no CSV
    b = tmp_path / "b"
    b.mkdir()
    (_universo(b / "u") / "extraordinarios.csv").write_text(
        "ticker_xtb,data,valor_extraordinario,nota\nBBB.US,2026-07-15,0.15,x\n", encoding="utf-8")
    conta.decisoes = None
    gerar.executar(b / "data", fornecedor=Falso(), pasta_cache=b / "cache", pasta_universo=b / "u", agora=DIA)
    esperado = {k: v for k, v in _radar(b / "data")["BBB.US"].items() if k != "posicao_ranking"}
    assert minha["resumo"] == esperado
    assert minha["historico"] == json.loads((b / "data" / "acoes" / "BBB.US.json").read_text(encoding="utf-8"))["historico_dividendos"]


def test_desfazer_uma_decisao_apaga_so_essa_versao(tmp_path, monkeypatch):
    _universo(tmp_path / "u")
    conta = Conta(monkeypatch, [CONF, {**CONF, "ticker": "CCC.US"}])
    _correr(tmp_path)
    assert set(conta.linhas) == {"BBB.US", "CCC.US"}
    conta.decisoes = [CONF]
    _correr(tmp_path, 1)
    assert set(conta.linhas) == {"BBB.US"}
    # sem conseguir ler as decisões, não se apaga nem se muda nada
    conta.decisoes = None
    _correr(tmp_path, 2)
    assert set(conta.linhas) == {"BBB.US"}
    # execução sem tempo: a versão anterior mantém-se
    conta.decisoes = [CONF]
    _correr(tmp_path, 3, minutos=0)
    assert set(conta.linhas) == {"BBB.US"}


def test_alertas_sem_falsos_quando_a_decisao_entra(tmp_path, monkeypatch):
    _universo(tmp_path / "u")
    conta = Conta(monkeypatch, [])
    _correr(tmp_path)
    conta.decisoes = [CONF]  # o último dividendo passa de 0,20 para 0,05 só por causa da decisão
    for dia in (1, 2):
        _correr(tmp_path, dia)
    conta.decisoes = []
    _correr(tmp_path, 3)
    tipos = {a["tipo"] for noite in conta.alertas for a in noite}
    assert not tipos & {"dividendo_corte", "dividendo_aumento", "abaixo_justo", "yield_alto"}


def test_para_alertas_compara_a_minha_com_a_minha():
    novos, antigos = {"A": {"v": "pub1"}, "B": {"v": "b1"}}, {"A": {"v": "pub0"}, "B": {"v": "b0"}}
    d = [{"data": "2026-01-01", "decisao": "confirmar", "valor_extra": 0.1}]
    priv, ant = {"A": {"resumo": {"v": "meu1"}}}, {"A": {"decisoes": d, "resumo": {"v": "meu0"}}}
    f = pessoais.para_alertas
    assert f(novos, antigos, priv, {"A": d}, ant, {"A"}) == (
        {"A": {"v": "meu1"}, "B": {"v": "b1"}}, {"A": {"v": "meu0"}, "B": {"v": "b0"}}, set())
    assert f(novos, antigos, priv, {"A": d}, None, {"A"})[2] == {"A"}  # 1.ª noite: sem termo de comparação
    assert f(novos, antigos, priv, {"A": []}, ant, {"A"})[2] == {"A"}  # a decisão mudou
    n, a, m = f(novos, antigos, {}, None, ant, set())  # não se leu a conta: a última versão, sem novidades
    assert n["A"] == a["A"] == {"v": "meu0"} and m == set()
    assert novos["A"] == {"v": "pub1"}  # os originais não mudam


def test_supabase_em_baixo_ou_sem_a_0006(tmp_path, monkeypatch, caplog):
    _universo(tmp_path / "u")
    conta = Conta(monkeypatch, [CONF])
    conta.falhar = True
    caplog.set_level(logging.WARNING)
    assert _correr(tmp_path)["total_radar"] == 3  # o site publica-se na mesma
    assert "versões pessoais (RuntimeError)" in caplog.text and "BBB" not in caplog.text


def test_lotes_e_manter(monkeypatch):
    pedidos = []
    monkeypatch.setattr(pessoais, "_rpc", lambda n, c, s=None: pedidos.append(c) or 0)
    privados = {f"T{i:02d}": {"resumo": {}, "detalhe": {"historico_dividendos": []}} for i in range(45)}
    assert pessoais.guardar(privados, {t: [] for t in privados}, set(privados), "2026-12-29T03:00:00+00:00", "x")
    assert [len(p["itens"]) for p in pedidos] == [20, 20, 5, 0]
    assert [p["manter"] is None for p in pedidos] == [True, True, True, False]


def test_base_mudou_trava_os_alertas_falsos(tmp_path, monkeypatch):
    _universo(tmp_path / "u")
    conta = Conta(monkeypatch, [])
    _correr(tmp_path)
    ctx = al.ler_contexto()
    a = _radar(tmp_path / "data")["BBB.US"]
    antes = json.loads(json.dumps(a))
    # esta noite há um pagamento novo e, com a decisão, o anterior passou de 0,30 para 0,20
    a["yield"]["liquido"], antes["yield"]["liquido"] = 0.12, 0.08
    a["abaixo_preco_justo"] = a["abaixo_preco_justo_historico"] = True
    antes["abaixo_preco_justo"] = antes["abaixo_preco_justo_historico"] = False
    a["dividendo"].update(ultimo=0.2, anterior=0.2, ultimo_data="2026-11-20")
    antes["dividendo"].update(ultimo=0.3, ultimo_data="2026-07-15")

    def tipos(mudou):
        return {x["tipo"] for x in al.calcular({"BBB.US": a}, {"BBB.US": antes}, ctx, DIA.date(), 0.01, mudou)}
    assert {"dividendo_corte", "abaixo_justo", "yield_alto"} <= tipos(set())  # sem a proteção: três falsos
    assert not {"dividendo_corte", "abaixo_justo", "yield_alto"} & tipos({"BBB.US"})
    assert conta.linhas == {}
