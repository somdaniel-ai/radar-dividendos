"""Deixa a cópia local dos dados (cache do GitHub Actions) sem nada que revele as ações pessoais.

A cache de um repositório público pode ser lida por um pull request. Corre em publicar.yml logo
depois de recuperar a cache e outra vez antes de a guardar; se falhar, a cache não é guardada.

    python3 -m ferramentas.limpar_cache

1. Apaga o ficheiro antigo com as decisões da conta.
2. Só na primeira vez (cópias feitas quando a carteira ia à frente): apaga os vestígios dessa
   ordem. As datas por ação que mostravam que grupo foi tratado em cada noite são uniformizadas
   (radar) ou espalhadas por um cálculo que só depende do nome (históricos e composições).
3. Põe a mesma hora em todos os ficheiros. A ordem das atualizações NÃO usa estas horas: usa o
   campo "atualizado_em" dentro do radar.json, que é público e neutro.
Só usa a biblioteca padrão do Python e só escreve contagens.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
MARCA = "ordem_neutra.json"
PESSOAIS = ("decisoes_assinaturas.json",)
DIAS = 28  # as recargas e as composições são renovadas de 30 em 30 dias
HORA = 946684800  # 01/01/2000


def _ler(f: Path):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _escrever(f: Path, d) -> None:
    f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _dia(nome: str, hoje: dt.date) -> dt.date:
    """Um dia dos últimos DIAS, que só depende do nome (reparte as renovações pelas noites)."""
    return hoje - dt.timedelta(days=int(hashlib.sha256(nome.encode()).hexdigest(), 16) % DIAS)


def _apagar_vestigios(cache: Path, data: Path, hoje: dt.date) -> int:
    n = 0
    for pasta in sorted(p for p in cache.iterdir() if p.is_dir()):
        dia = _dia(pasta.name, hoje).isoformat()
        for nome, campo, valor in (("meta.json", "ultima_recarga_total", dia),
                                   ("composicao.json", "obtida_em", f"{dia}T03:00:00+00:00")):
            d = _ler(pasta / nome)
            if isinstance(d, dict) and d.get(campo):
                _escrever(pasta / nome, {**d, campo: valor})
                n += 1
    radar = _ler(data / "radar.json")
    if radar:
        datas = {a.get("atualizado_em") or "" for a in radar["acoes"]}
        comum = min(datas) if len(datas) > 1 else None  # a mais antiga: nunca promete dados mais novos
        if comum is not None:
            for a in radar["acoes"]:
                a["atualizado_em"] = comum
            _escrever(data / "radar.json", radar)
        for f in sorted((data / "acoes").glob("*.json")):
            d = _ler(f)
            if not d:
                continue
            muda = bool((d.get("composicao") or {}).pop("obtida_em", None))
            if comum is not None:
                d["atualizado_em"], muda = comum, True
            if muda:
                _escrever(f, d)
                n += 1
    meta = _ler(data / "meta.json")
    if meta and (meta.get("decisoes_conta") or {}).pop("assinaturas", None) is not None:
        _escrever(data / "meta.json", meta)
    return n


def limpar(cache: Path, data: Path, hoje: dt.date | None = None) -> dict:
    hoje = hoje or dt.date.today()
    cache.mkdir(parents=True, exist_ok=True)
    apagados = 0
    for nome in PESSOAIS:
        for f in list(cache.rglob(nome)):
            f.unlink()
            apagados += 1
    vestigios = 0
    if not (cache / MARCA).exists():
        vestigios = _apagar_vestigios(cache, data, hoje)
        _escrever(cache / MARCA, {"versao": 1})
    ficheiros = 0
    for raiz in (cache, data):
        for f in ([raiz, *raiz.rglob("*")] if raiz.exists() else []):
            os.utime(f, (HORA, HORA))
            ficheiros += f.is_file()
    return {"apagados": apagados, "vestigios": vestigios, "ficheiros": ficheiros}


if __name__ == "__main__":
    r = limpar(RAIZ / "pipeline" / "cache", RAIZ / "data")
    print(f"Cache limpa: {r['apagados']} ficheiro(s) pessoal(is) apagado(s), {r['vestigios']} data(s) "
          f"antiga(s) uniformizada(s), {r['ficheiros']} ficheiros com a mesma hora")
