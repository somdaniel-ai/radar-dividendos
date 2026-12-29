"""Atualiza as versões fixas das bibliotecas do motor, com todas as verificações.

O motor instala sempre as versões exatas de requirements.txt, cada uma com a sua "impressão
digital". Não mudam sozinhas: quando for preciso uma versão nova (o caso típico é a yfinance,
quando o Yahoo muda alguma coisa), corre-se, dentro da pasta `pipeline`:

    .venv\\Scripts\\python ferramentas\\atualizar_bibliotecas.py yfinance   # só a yfinance
    .venv\\Scripts\\python ferramentas\\atualizar_bibliotecas.py            # todas
    .venv\\Scripts\\python ferramentas\\atualizar_bibliotecas.py --modelo   # as da conversão do modelo

O que faz: escreve a lista nova (serve para o Windows e para o Linux do GitHub), instala-a neste PC,
corre os testes e pede dados verdadeiros ao Yahoo. Se algum passo falhar, volta tudo ao que estava.
Não publica nada.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1]
UV = "uv==0.14.0"  # a ferramenta que escreve as listas; só é usada aqui
INSTALAR = ["-m", "pip", "install", "-q", "--disable-pip-version-check", "--only-binary", ":all:", "--require-hashes", "-r"]
CABECALHO = ("# Gerado por ferramentas/atualizar_bibliotecas.py a partir de {origem}: não editar à mão.\n"
             "# Versões exatas e impressões digitais, para o Windows e para o Linux do GitHub.\n")
PROVA_YAHOO = (
    "from radar.fornecedores.yahoo import Yahoo\n"
    "precos, dividendos = Yahoo().obter_historico('KO')\n"
    "assert len(precos) > 200 and len(dividendos) > 20, 'o Yahoo devolveu poucos dados'\n"
    "print(f'   Yahoo: {len(precos)} preços e {len(dividendos)} dividendos da ação de teste (KO)')\n")


def correr(*args: str) -> None:
    subprocess.run([sys.executable, *args], cwd=PASTA, check=True)


def versoes(texto: str) -> dict[str, str]:
    return dict(re.findall(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)", texto, re.M))


def diferencas(antes: str, depois: str) -> list[str]:
    a, d = versoes(antes), versoes(depois)
    return [f"{n}: {a.get(n, '(nova)')} → {d.get(n, '(retirada)')}" for n in sorted(a.keys() | d.keys()) if a.get(n) != d.get(n)]


def compilar(origem: str, destino: Path, bibliotecas: list[str]) -> None:
    extra = [x for b in bibliotecas for x in ("--upgrade-package", b)] or ["--upgrade"]
    if "modelo" in origem:
        extra += ["--emit-index-url", "--index-strategy", "unsafe-best-match"]
    correr("-m", "uv", "pip", "compile", origem, "-o", destino.name, "-q", "--universal", "--generate-hashes",
           "--python-version", "3.12", "--no-header", "--no-annotate", *extra)
    destino.write_text(CABECALHO.format(origem=origem) + destino.read_text(encoding="utf-8"), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Atualiza as versões fixas das bibliotecas do motor.")
    ap.add_argument("bibliotecas", nargs="*", help="ex.: yfinance (sem nada: todas)")
    ap.add_argument("--modelo", action="store_true", help="a lista usada para converter o modelo de tradução")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # terminais antigos do Windows não têm todos os símbolos
    nome = "requirements-modelo" if a.modelo else "requirements"
    destino = PASTA / f"{nome}.txt"
    antes = destino.read_text(encoding="utf-8")
    instalou = False
    try:
        print("1/4 A procurar as versões novas…", flush=True)
        correr("-m", "pip", "install", "-q", "--disable-pip-version-check", UV)
        compilar(f"{nome}.in", destino, a.bibliotecas)
        mudou = diferencas(antes, destino.read_text(encoding="utf-8"))
        if not mudou:
            destino.write_text(antes, encoding="utf-8")
            print("Já tem as versões mais recentes: não há nada a mudar.")
            return 0
        print("   " + "\n   ".join(mudou))
        if a.modelo:
            print("Lista escrita. Falta experimentar a conversão (ferramentas/preparar_modelo.py) num ambiente à parte.")
            return 0
        print("2/4 A instalar neste PC…", flush=True)
        instalou = True
        correr(*INSTALAR, destino.name)
        print("3/4 A correr os testes…", flush=True)
        correr("-m", "pytest", "-q", "-p", "no:cacheprovider")
        print("4/4 A pedir dados ao Yahoo…", flush=True)
        correr("-c", PROVA_YAHOO)
    except (Exception, KeyboardInterrupt) as e:  # noqa: BLE001 — seja o que for, repor o que estava
        print(f"({type(e).__name__})")
        print("\nAlguma coisa falhou: a voltar às versões de antes…", flush=True)
        destino.write_text(antes, encoding="utf-8")
        if instalou:
            correr(*INSTALAR, destino.name)
        print("Ficou tudo como estava. Nada foi publicado.")
        return 1
    print("\nCorreu tudo bem. Falta publicar o ficheiro pipeline/requirements.txt (ver o README).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
