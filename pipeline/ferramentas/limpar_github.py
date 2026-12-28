"""Apaga do GitHub as caches de dados e os registos feitos antes da ordem neutra (só uma vez).

Corre só à mão, em .github/workflows/limpar.yml. Sem --apagar, só mostra o que seria apagado.
Se ainda não houver uma cópia limpa ("dados2-…"), não apaga nada.

    python3 -m ferramentas.limpar_github [--apagar]

Só toca em: caches do ramo main cujo nome começa por "dados-" e registos (não as execuções) do
"Publicar app" anteriores à primeira cópia limpa. Só usa a biblioteca padrão do Python.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

ANTIGA = re.compile(r"^dados-(\d+)$")
LIMPA = re.compile(r"^dados2-(\d+)$")
WORKFLOW = "publicar.yml"
MAIN = "refs/heads/main"


class GitHub:
    def __init__(self, repo: str, token: str, abrir=urllib.request.urlopen):
        self.base, self.token, self.abrir = f"https://api.github.com/repos/{repo}", token, abrir

    def pedir(self, metodo: str, caminho: str):
        p = urllib.request.Request(self.base + caminho, method=metodo, headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "radar-dividendos"})
        with self.abrir(p, timeout=30) as r:
            return json.loads(r.read() or b"null")

    def listar(self, caminho: str, campo: str) -> list[dict]:
        out: list[dict] = []
        for pagina in range(1, 100):
            d = self.pedir("GET", f"{caminho}?per_page=100&page={pagina}")[campo]
            out += d
            if len(d) < 100:
                break
        return out


def planear(caches: list[dict], execucoes: list[dict], publicadas: set[int]) -> dict:
    """O que se pode apagar. `publicadas` = execuções do "Publicar app" que acabaram bem."""
    principais = [c for c in caches if c.get("ref") == MAIN]
    limpas = sorted(int(m[1]) for c in principais if (m := LIMPA.match(c["key"])))
    boas = [i for i in limpas if i in publicadas]
    if not boas:
        return {"limpa": None, "caches": [], "registos": []}
    # tudo o que é anterior à PRIMEIRA cópia limpa (os números das execuções são crescentes)
    return {"limpa": boas[-1],
            "caches": [c for c in principais if ANTIGA.match(c["key"])],
            "registos": sorted((e for e in execucoes if e["id"] < limpas[0] and e["status"] == "completed"),
                               key=lambda e: e["id"])}


def executar(gh: GitHub, apagar: bool, escrever=print) -> int:
    caches = gh.listar("/actions/caches", "actions_caches")
    execucoes = gh.listar(f"/actions/workflows/{WORKFLOW}/runs", "workflow_runs")
    p = planear(caches, execucoes, {e["id"] for e in execucoes if e.get("conclusion") == "success"})
    if p["limpa"] is None:
        escrever("Ainda não há uma cópia limpa (dados2-…) de uma execução publicada: não se apaga nada.")
        return 1
    escrever(f"Cópia limpa confirmada: dados2-{p['limpa']}")
    escrever(f"\nCaches antigas a apagar ({len(p['caches'])}):")
    for c in p["caches"]:
        escrever(f"  {c['key']}  {c['created_at'][:16]}  {c['size_in_bytes'] // 1_000_000} MB")
    escrever(f"\nRegistos antigos a apagar ({len(p['registos'])}); as execuções continuam na lista:")
    for e in p["registos"]:
        escrever(f"  {e['id']}  {e['created_at'][:16]}  {e['event']}  {e['conclusion']}")
    if not apagar:
        escrever("\nSó mostrei: nada foi apagado.")
        return 0
    escrever("\nA apagar…")
    falhas = 0
    alvos = [f"/actions/caches/{c['id']}" for c in p["caches"]] + [f"/actions/runs/{e['id']}/logs" for e in p["registos"]]
    for a in alvos:
        try:
            gh.pedir("DELETE", a)
        except urllib.error.HTTPError as e:
            if e.code not in (404, 410):  # já não existia (ex.: registo já apagado)
                falhas += 1
                escrever(f"  falhou: {a} (HTTP {e.code})")
        except urllib.error.URLError:
            falhas += 1
            escrever(f"  falhou: {a} (sem ligação)")
    escrever(f"Terminado: {len(alvos) - falhas} de {len(alvos)} apagados.")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(executar(GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"]), "--apagar" in sys.argv[1:]))
