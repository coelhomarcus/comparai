"""PlantUML → SVG: desenha os diagramas de docs/diagramas/.

Cada ``nome.puml`` gera ``nome.svg`` ao lado. Só redesenha o que mudou (o .puml
ou o estilo comum ``estilo.iuml`` mais novo que o .svg). Os SVG ficam no git,
então quem não tem o PlantUML instalado continua gerando os PDFs com os SVG
que já existem.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ESTILO = "estilo.iuml"


def achar_plantuml() -> list[str] | None:
    if os.environ.get("PLANTUML"):
        return [os.environ["PLANTUML"]]
    if achado := shutil.which("plantuml"):
        return [achado]
    jar = os.environ.get("PLANTUML_JAR")
    if jar and shutil.which("java"):
        return ["java", "-jar", jar]
    return None


def desatualizados(pasta: Path, todos: bool = False) -> list[Path]:
    estilo = pasta / ESTILO
    referencia = estilo.stat().st_mtime if estilo.exists() else 0
    lista = []
    for puml in sorted(pasta.glob("*.puml")):
        svg = puml.with_suffix(".svg")
        if todos or not svg.exists() or svg.stat().st_mtime < max(puml.stat().st_mtime, referencia):
            lista.append(puml)
    return lista


def desenhar(pasta: Path, todos: bool = False) -> None:
    if not pasta.exists():
        return
    pendentes = desatualizados(pasta, todos)
    if not pendentes:
        return
    comando = achar_plantuml()
    if comando is None:
        nomes = ", ".join(p.name for p in pendentes)
        print(f"Aviso: PlantUML não encontrado; usando os SVG que já existem para {nomes}.")
        print("  Instale com `brew install plantuml` (macOS) ou indique o executável em PLANTUML.")
        return
    print(f"Desenhando {len(pendentes)} diagrama(s) com o PlantUML ...")
    processo = subprocess.run(
        [*comando, "-tsvg", "-charset", "UTF-8", *[p.name for p in pendentes]],
        cwd=pasta,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if processo.returncode != 0:
        raise SystemExit(f"O PlantUML falhou:\n{processo.stdout}{processo.stderr}")
    for puml in pendentes:
        print(f"  {puml.with_suffix('.svg').name}")
