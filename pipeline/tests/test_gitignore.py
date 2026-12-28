"""O .gitignore bloqueia os ficheiros pessoais e não esconde os do projeto."""
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(not shutil.which("git") or not (RAIZ / ".git").exists(), reason="sem Git")


def _ignorados(nomes):
    r = subprocess.run(["git", "check-ignore", "--no-index", "--stdin"], cwd=RAIZ, input="\n".join(nomes).encode(),
                       capture_output=True)
    return set(r.stdout.decode().split("\n")) - {""}


def test_ficheiros_pessoais_ficam_de_fora():
    pessoais = ["radar-dividendos-copia-2026-12-28.json", "radar-dividendos-copia-2026-12-28 (1).json",
                "app/radar-dividendos-copia-2026-12-28.json", "decisoes_extraordinarios.txt", "extrato.csv",
                "EXTRATO.CSV", "pipeline/universo/extrato.csv", "docs/extrato.pdf", "extrato.xlsx", "privado/x.txt",
                "pipeline/universo/descobertos.csv"]
    assert _ignorados(pessoais) == set(pessoais)


def test_ficheiros_do_projeto_nao_sao_ignorados():
    nomes = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True).stdout.decode().split("\n")
    assert "pipeline/universo/universo_xtb.csv" in nomes
    assert _ignorados([n for n in nomes if n]) == set()
