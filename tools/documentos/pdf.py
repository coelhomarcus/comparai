"""HTML → PDF com o Chrome (ou Chromium) em modo headless, e leitura das páginas do PDF."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from pypdf import PdfReader

MERMAID_VERSAO = "11.17.2"
MERMAID_URL = f"https://cdn.jsdelivr.net/npm/mermaid@{MERMAID_VERSAO}/dist/mermaid.min.js"
CACHE = Path(__file__).resolve().parent / ".cache"

CANDIDATOS_CHROME = {
    "Darwin": [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ],
    "Windows": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ],
}
NOMES_CHROME = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"]


def achar_chrome() -> str:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for caminho in CANDIDATOS_CHROME.get(platform.system(), []):
        if Path(caminho).exists():
            return caminho
    for nome in NOMES_CHROME:
        if achado := shutil.which(nome):
            return achado
    raise SystemExit(
        "Chrome/Chromium não encontrado. Instale o Google Chrome ou indique o executável na "
        "variável de ambiente CHROME."
    )


def mermaid_js() -> Path | None:
    """Caminho do mermaid.min.js; baixa uma vez para o cache se ainda não existir."""
    arquivo = CACHE / f"mermaid-{MERMAID_VERSAO}.min.js"
    if arquivo.exists():
        return arquivo
    CACHE.mkdir(parents=True, exist_ok=True)
    print(f"Baixando o Mermaid {MERMAID_VERSAO} (só na primeira vez) ...")
    try:
        with urllib.request.urlopen(MERMAID_URL, timeout=60) as resposta:
            arquivo.write_bytes(resposta.read())
    except OSError as erro:
        print(f"  não foi possível baixar ({erro}); os diagramas vão aparecer como código.")
        return None
    return arquivo


def imprimir(html: Path, pdf: Path) -> None:
    pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="chrome-") as perfil:
        comando = [
            achar_chrome(),
            "--headless",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            "--allow-file-access-from-files",
            f"--user-data-dir={perfil}",
            "--virtual-time-budget=30000",
            f"--print-to-pdf={pdf}",
            html.as_uri(),
        ]
        processo = subprocess.run(comando, capture_output=True, text=True, timeout=300)
    if processo.returncode != 0 or not pdf.exists():
        raise SystemExit(f"O Chrome não gerou o PDF:\n{processo.stderr[-2000:]}")


def _normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip().upper()


def textos_das_paginas(pdf: Path) -> list[str]:
    return [_normalizar(p.extract_text() or "") for p in PdfReader(pdf).pages]


def achar_paginas(pdf: Path, titulos: list[tuple[str, str]], primeira: int) -> dict[str, int]:
    """Página (contada a partir de 1) de cada título, procurando em ordem a partir de `primeira`.

    `titulos` é uma lista de (id, texto do título). A busca só anda para a frente, então um
    título repetido no texto não confunde: vale a primeira ocorrência depois do anterior.
    """
    paginas = textos_das_paginas(pdf)
    resultado: dict[str, int] = {}
    atual = primeira - 1
    for id_, texto in titulos:
        alvo = _normalizar(texto)[:48]
        for i in range(atual, len(paginas)):
            if alvo in paginas[i]:
                atual = i
                break
        else:
            print(f"  aviso: não achei a página de '{texto}'")
        resultado[id_] = atual + 1
    return resultado


def numero_de_paginas(pdf: Path) -> int:
    return len(PdfReader(pdf).pages)
