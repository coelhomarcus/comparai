"""Snapshot local de produtos: permite que o serviço funcione sem internet.

O snapshot é gravado a partir das APIs reais por ``python -m tools.record_snapshots``
e fica em ``services/<id>/snapshot.json``. A busca offline filtra os produtos cujo
nome contém todas as palavras do termo (ignorando acentos e maiúsculas).
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from .models import Produto

SERVICES_DIR = Path(__file__).resolve().parent.parent


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


def caminho_snapshot(servico_id: str) -> Path:
    return SERVICES_DIR / servico_id / "snapshot.json"


class Snapshot:
    def __init__(self, produtos: list[Produto]) -> None:
        self.produtos = produtos
        self._indice = [(normalizar(f"{p.nome} {p.marca or ''}"), p) for p in produtos]

    @classmethod
    def carregar(cls, servico_id: str) -> "Snapshot | None":
        caminho = caminho_snapshot(servico_id)
        if not caminho.exists():
            return None
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return cls([Produto.model_validate(p) for p in dados["produtos"]])

    @staticmethod
    def salvar(servico_id: str, produtos: list[Produto]) -> Path:
        caminho = caminho_snapshot(servico_id)
        unicos = {p.id: p for p in produtos}
        corpo = {"servico_id": servico_id, "produtos": [p.model_dump() for p in unicos.values()]}
        caminho.write_text(json.dumps(corpo, ensure_ascii=False, indent=1), encoding="utf-8")
        return caminho

    def buscar(self, termo: str, limite: int) -> list[Produto]:
        palavras = normalizar(termo).split()
        achados = [p for texto, p in self._indice if all(w in texto for w in palavras)]
        return achados[:limite]
