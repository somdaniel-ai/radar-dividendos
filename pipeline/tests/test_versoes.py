"""Os programas de terceiros têm versões exatas: nada muda sozinho numa tarefa que usa segredos."""
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from ferramentas import atualizar_bibliotecas as ab
from ferramentas import preparar_modelo

RAIZ = Path(__file__).resolve().parents[2]
PIPELINE = RAIZ / "pipeline"
WORKFLOWS = sorted((RAIZ / ".github" / "workflows").glob("*.yml"))


def test_acoes_do_github_presas_a_um_commit():
    usos = [(w.name, u.strip()) for w in WORKFLOWS for u in re.findall(r"uses:\s*(.+)", w.read_text(encoding="utf-8"))]
    assert len(usos) >= 10
    for ficheiro, uso in usos:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+", uso), f"{ficheiro}: {uso}"


def test_os_ficheiros_das_tarefas_sao_validos():
    for w in WORKFLOWS:  # um erro de escrita aqui fazia a tarefa nem arrancar
        for tarefa in yaml.safe_load(w.read_text(encoding="utf-8"))["jobs"].values():
            assert tarefa["steps"] and all("uses" in p or isinstance(p["run"], str) for p in tarefa["steps"]), w.name


def test_as_tarefas_so_instalam_com_impressao_digital():
    for w in WORKFLOWS:
        for linha in re.findall(r".*\bpip install.*", w.read_text(encoding="utf-8")):
            assert "--require-hashes" in linha and "--only-binary :all:" in linha, f"{w.name}: {linha.strip()}"
        assert "npm install" not in w.read_text(encoding="utf-8")  # só "npm ci", que segue o package-lock


@pytest.mark.parametrize("nome", ["requirements", "requirements-modelo"])
def test_listas_completas_e_com_impressao_digital(nome):
    texto = (PIPELINE / f"{nome}.txt").read_text(encoding="utf-8")
    blocos = re.split(r"\n(?=[A-Za-z0-9])", re.sub(r"(?m)^(#|--).*\n", "", texto).strip())
    assert blocos and all(re.match(r"[\w.-]+==\S+", b) and "--hash=sha256:" in b for b in blocos)
    fixas = {n.lower() for n in ab.versoes(texto)}
    pedidas = re.findall(r"(?m)^([A-Za-z][\w.-]*)[=><]", (PIPELINE / f"{nome}.in").read_text(encoding="utf-8"))
    assert pedidas and {p.lower() for p in pedidas} <= fixas
    assert re.search(r"colorama==.*sys_platform == 'win32'", texto)  # a lista serve para o Windows e para o Linux


def test_modelo_de_traducao_com_versao_fixa():
    assert re.fullmatch(r"[0-9a-f]{40}", preparar_modelo.VERSAO_HF)


def test_se_a_versao_nova_falhar_volta_tudo_ao_que_estava(tmp_path, monkeypatch, capsys):
    lista = tmp_path / "requirements.txt"
    lista.write_text("yfinance==1.0\n", encoding="utf-8")
    monkeypatch.setattr(ab, "PASTA", tmp_path)
    monkeypatch.setattr(ab, "compilar", lambda o, destino, b: destino.write_text("yfinance==2.0\n", encoding="utf-8"))
    passos = []

    def correr(*args):
        passos.append(args)
        if "pytest" in args:
            raise subprocess.CalledProcessError(1, "pytest")
    monkeypatch.setattr(ab, "correr", correr)
    assert ab.main(["yfinance"]) == 1
    assert lista.read_text(encoding="utf-8") == "yfinance==1.0\n"
    assert "--require-hashes" in passos[-1]  # voltou a instalar as de antes
    assert "1.0 → 2.0" in capsys.readouterr().out

    monkeypatch.setattr(ab, "correr", lambda *a: None)
    assert ab.main(["yfinance"]) == 0
    assert lista.read_text(encoding="utf-8") == "yfinance==2.0\n"
