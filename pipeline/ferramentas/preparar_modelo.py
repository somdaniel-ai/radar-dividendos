"""Prepara o modelo de tradução de código aberto (OPUS-MT, inglês → português).

Descarrega o modelo `Helsinki-NLP/opus-mt-tc-big-en-pt` (licença CC-BY-4.0, da Universidade
de Helsínquia) e converte-o para o formato CTranslate2 "int8", que é ~4× mais pequeno e
mais rápido a correr num processador normal (sem placa gráfica).

Só é preciso correr uma vez: no GitHub o resultado fica guardado na cache do Actions.
Precisa (só aqui) de: torch, transformers, sentencepiece, ctranslate2.

    pip install --only-binary :all: --require-hashes -r requirements-modelo.txt
    python -m ferramentas.preparar_modelo [pasta_destino]
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

MODELO_HF = "Helsinki-NLP/opus-mt-tc-big-en-pt"
# versão exata do modelo (de 10/10/2023); as mudanças seguintes foram só de documentação e licença
VERSAO_HF = "9f2863d807ecf91a374bdbecb8d01e402e90622e"
FICHEIROS_HF = ["config.json", "generation_config.json", "model.safetensors", "source.spm", "target.spm",
                "special_tokens_map.json", "tokenizer_config.json", "vocab.json"]
PASTA_PADRAO = Path(__file__).resolve().parents[1] / "modelos" / "opus-mt-en-pt"


def preparar(destino: Path = PASTA_PADRAO) -> Path:
    destino = Path(destino)
    if (destino / "model.bin").exists():
        print(f"Modelo já preparado em {destino}")
        return destino
    from ctranslate2.converters import TransformersConverter
    from huggingface_hub import snapshot_download

    temp = destino.with_name(destino.name + ".tmp")
    shutil.rmtree(temp, ignore_errors=True)
    # descarrega-se primeiro a versão fixa: o conversor iria buscar parte dos ficheiros à mais recente
    origem = snapshot_download(MODELO_HF, revision=VERSAO_HF, allow_patterns=FICHEIROS_HF)
    TransformersConverter(origem, copy_files=["source.spm", "target.spm"]).convert(
        str(temp), quantization="int8", force=True)
    shutil.rmtree(destino, ignore_errors=True)
    temp.rename(destino)
    print(f"Modelo preparado em {destino}")
    return destino


if __name__ == "__main__":
    preparar(Path(sys.argv[1]) if len(sys.argv) > 1 else PASTA_PADRAO)
