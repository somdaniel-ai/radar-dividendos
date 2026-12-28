"""Limpeza da cache e das cópias/registos antigos do GitHub (sem internet)."""
import datetime as dt
import io
import json
import re
import urllib.error
from pathlib import Path

from ferramentas import limpar_cache as lc
from ferramentas import limpar_github as lg

HOJE = dt.date(2026, 12, 29)
WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def _json(f, d):
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d), encoding="utf-8")


def _ler(f):
    return json.loads(f.read_text(encoding="utf-8"))


def _copia_antiga(base):
    """Cópia feita quando a carteira ia à frente: AAA e BBB são de outra execução."""
    cache, data = base / "cache", base / "data"
    _json(cache / "decisoes_assinaturas.json", {"AAA.US": "x"})
    _json(cache / "triagem.json", {"versao": 1, "instrumentos": {}})
    for t in ("AAA", "BBB", "CCC", "DDD"):
        pessoal = t in ("AAA", "BBB")
        _json(cache / t / "meta.json", {"ultima_recarga_total": "2026-11-28" if pessoal else "2026-12-02",
                                        "ultima_atualizacao": "2026-12-28"})
        _json(cache / t / "composicao.json", {"ter": 0.1, "obtida_em": "2026-11-28T10:00:00+00:00"})
        quando = "2026-12-28T10:00:00+00:00" if pessoal else "2026-12-27T03:00:00+00:00"
        _json(data / "acoes" / f"{t}.US.json", {"ticker": f"{t}.US", "atualizado_em": quando,
                                                "composicao": {"ter": 0.1, "obtida_em": quando}})
    _json(data / "radar.json", {"acoes": [_ler(data / "acoes" / f"{t}.US.json") for t in ("AAA", "BBB", "CCC", "DDD")]})
    _json(data / "meta.json", {"decisoes_conta": {"total": 1, "assinaturas": {"AAA.US": "x"}}})
    return cache, data


def test_limpar_cache_tira_os_vestigios(tmp_path):
    cache, data = _copia_antiga(tmp_path)
    r = lc.limpar(cache, data, HOJE)
    assert r["apagados"] == 1 and not (cache / "decisoes_assinaturas.json").exists()
    assert "assinaturas" not in (data / "meta.json").read_text(encoding="utf-8")
    # radar: todas com a data mais antiga → a primeira ordem neutra não mostra quem ia à frente
    assert {a["atualizado_em"] for a in _ler(data / "radar.json")["acoes"]} == {"2026-12-27T03:00:00+00:00"}
    for t in ("AAA", "BBB", "CCC", "DDD"):
        d = _ler(data / "acoes" / f"{t}.US.json")
        assert d["atualizado_em"] == "2026-12-27T03:00:00+00:00" and d["composicao"] == {"ter": 0.1}
        # as datas de renovação só dependem do nome, não de quem foi tratado primeiro
        dia = lc._dia(t, HOJE)
        assert 0 <= (HOJE - dia).days < 30
        assert _ler(cache / t / "meta.json") == {"ultima_recarga_total": dia.isoformat(), "ultima_atualizacao": "2026-12-28"}
        assert _ler(cache / t / "composicao.json")["obtida_em"].startswith(dia.isoformat())
    assert len({f.stat().st_mtime for p in (cache, data) for f in p.rglob("*")}) == 1


def test_limpar_cache_so_uniformiza_uma_vez(tmp_path):
    cache, data = _copia_antiga(tmp_path)
    lc.limpar(cache, data, HOJE)
    # noite nova, cortada a meio (já com a ordem neutra): as datas verdadeiras têm de ficar
    radar = _ler(data / "radar.json")
    radar["acoes"][2]["atualizado_em"] = "2026-12-30T03:00:00+00:00"
    _json(data / "radar.json", radar)
    r = lc.limpar(cache, data, HOJE + dt.timedelta(days=1))
    assert r["vestigios"] == 0 and _ler(data / "radar.json") == radar


def test_limpar_cache_numa_copia_vazia(tmp_path):
    assert lc.limpar(tmp_path / "cache", tmp_path / "data", HOJE)["apagados"] == 0


class Falso:
    """API do GitHub de mentira: guarda os pedidos DELETE."""

    def __init__(self, caches, execucoes, erros=None):
        self.caches, self.execucoes, self.erros, self.apagados = caches, execucoes, erros or {}, []

    def __call__(self, pedido, timeout=None):
        caminho = pedido.full_url.split("/repos/x/y")[1]
        if pedido.get_method() == "DELETE":
            if caminho in self.erros:
                raise urllib.error.HTTPError(pedido.full_url, self.erros[caminho], "x", {}, io.BytesIO(b""))
            self.apagados.append(caminho)
            return io.BytesIO(b"")
        assert pedido.get_method() == "GET"
        pagina = int(re.search(r"&page=(\d+)", caminho)[1])
        campo, lista = (("actions_caches", self.caches) if "/caches" in caminho else ("workflow_runs", self.execucoes))
        return io.BytesIO(json.dumps({campo: lista[(pagina - 1) * 100:pagina * 100]}).encode())


def _cache(i, chave, ref="refs/heads/main"):
    return {"id": i, "key": chave, "ref": ref, "created_at": "2026-12-28T10:00:00Z", "size_in_bytes": 158_000_000}


def _exec(i, conclusao="success", estado="completed"):
    return {"id": i, "status": estado, "conclusion": conclusao, "event": "schedule", "created_at": "2026-12-28T10:00:00Z"}


CACHES = [_cache(1, "dados-100"), _cache(2, "dados-101"), _cache(3, "dados2-200"), _cache(4, "modelo-x"),
          _cache(5, "node-cache-1"), _cache(6, "dados-100", "refs/pull/1/merge"), _cache(7, "dados2-201")]
EXECUCOES = [_exec(i) for i in (201, 200)] + [_exec(101, "failure"), _exec(100), _exec(99, None, "in_progress")]


def _correr(gh, apagar):
    linhas = []
    return lg.executar(lg.GitHub("x/y", "t", gh), apagar, linhas.append), "\n".join(linhas)


def test_mostrar_nao_apaga_nada():
    gh = Falso(CACHES, EXECUCOES)
    codigo, texto = _correr(gh, False)
    assert codigo == 0 and gh.apagados == [] and "nada foi apagado" in texto
    assert "dados-100" in texto and "Registos antigos a apagar (2)" in texto


def test_apagar_so_o_antigo_e_depois_de_mostrar():
    gh = Falso(CACHES, EXECUCOES)
    codigo, texto = _correr(gh, True)
    assert codigo == 0
    assert gh.apagados == ["/actions/caches/1", "/actions/caches/2", "/actions/runs/100/logs", "/actions/runs/101/logs"]
    assert texto.index("dados-101") < texto.index("A apagar…")


def test_sem_copia_limpa_publicada_nao_apaga_nada():
    for caches, execs in ((CACHES[:2], EXECUCOES), (CACHES, [_exec(201, "failure"), _exec(200, "failure"), _exec(100)])):
        gh = Falso(caches, execs)
        codigo, texto = _correr(gh, True)
        assert codigo == 1 and gh.apagados == [] and "não se apaga nada" in texto


def test_paginas_e_falhas():
    muitas = [_exec(200)] + [_exec(i) for i in range(1, 151)]
    gh = Falso(CACHES[:3], muitas, {"/actions/runs/7/logs": 404, "/actions/runs/8/logs": 403})
    codigo, texto = _correr(gh, True)
    assert codigo == 1 and "Registos antigos a apagar (150)" in texto and "(HTTP 403)" in texto
    assert "/actions/runs/9/logs" in gh.apagados


def test_tarefas_do_github():
    limpar = (WORKFLOWS / "limpar.yml").read_text(encoding="utf-8")
    gatilhos = limpar.split("\non:\n")[1].split("\npermissions:")[0]
    assert re.findall(r"^  (\w+):", gatilhos, re.M) == ["workflow_dispatch"]  # só à mão
    assert "permissions: {}" in limpar and limpar.count("actions: write") == 1 and "contents: write" not in limpar
    assert "default: mostrar" in limpar and "github.actor == github.repository_owner" in limpar
    publicar = (WORKFLOWS / "publicar.yml").read_text(encoding="utf-8")
    # limpa-se logo depois de recuperar e antes de guardar; sem limpeza não se guarda
    i, j = (m.start() for m in re.finditer("ferramentas.limpar_cache", publicar))
    assert publicar.index("cache/restore@v4") < i < publicar.index("python -m radar.gerar")
    assert publicar.index("python -m radar.gerar") < j < publicar.index("steps.limpeza.outcome == 'success'")
    assert "key: dados-" not in publicar
