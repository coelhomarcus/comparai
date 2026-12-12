"""``python -m tools.documentos`` – gera os PDFs no formato ABNT a partir dos Markdown de docs/.

    python -m tools.documentos              # todos os documentos de docs/modelo/documentos.json
    python -m tools.documentos relatorio    # só um (relatorio, tecnica, ...)
    python -m tools.documentos --html       # guarda também o HTML final ao lado do PDF
    python -m tools.documentos --diagramas  # só redesenha os diagramas (docs/diagramas/*.puml → .svg)

O modelo fica em docs/modelo/: documentos.json (capa e lista de documentos),
abnt.css (formatação) e documento.html (esqueleto). Precisa do Google Chrome
(ou Chromium/Edge) instalado. Os diagramas UML ficam em docs/diagramas/ como
PlantUML (.puml) e são desenhados em SVG antes dos PDFs, se tiverem mudado.

O sumário é paginado em três passadas pelo Chrome: (1) só capa e sumário, para
saber em que página o texto começa; (2) o documento inteiro, para achar a página
de cada seção; (3) o documento final, com os números no sumário.
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import tempfile
import time
from pathlib import Path
from string import Template

from . import diagramas, pdf
from .conversao import converter, sumario

RAIZ = Path(__file__).resolve().parent.parent.parent
DOCS = RAIZ / "docs"
DIAGRAMAS = DOCS / "diagramas"
MODELO = DOCS / "modelo"

MERMAID_CONFIG = """{
  startOnLoad: false,
  theme: "neutral",
  fontFamily: "Arial, Helvetica, sans-serif",
  themeVariables: { fontSize: "16px" },
  flowchart: { useMaxWidth: true, htmlLabels: true, nodeSpacing: 30, rankSpacing: 40 },
  sequence: { useMaxWidth: true, width: 120, actorMargin: 20, boxMargin: 6, messageMargin: 30,
              actorFontSize: 15, messageFontSize: 15, noteFontSize: 14, wrap: true },
  state: { useMaxWidth: true }
}"""


def _scripts(tem_mermaid: bool) -> str:
    if not tem_mermaid:
        return ""
    js = pdf.mermaid_js()
    if js is None:
        return ""
    return (
        f'<script src="{js.as_uri()}"></script>\n'
        f"<script>mermaid.initialize({MERMAID_CONFIG}); mermaid.run();</script>"
    )


def _html(modelo: Template, capa: dict, doc: dict, sumario_html: str, corpo: str, scripts: str) -> str:
    integrantes = "\n    ".join(f"<p>{html.escape(n)}</p>" for n in capa["integrantes"])
    return modelo.safe_substitute(
        css=(MODELO / "abnt.css").as_uri(),
        instituicao=html.escape(capa["instituicao"]),
        faculdade=html.escape(capa["faculdade"]),
        curso=html.escape(capa["curso"]),
        integrantes=integrantes,
        titulo=html.escape(doc["titulo"]),
        subtitulo=html.escape(doc.get("subtitulo", "")),
        natureza=html.escape(doc.get("natureza", "")),
        local=html.escape(capa["local"]),
        ano=html.escape(capa["ano"]),
        sumario=sumario_html,
        corpo=corpo,
        scripts=scripts,
    )


def gerar(nome: str, config: dict, guardar_html: bool) -> Path:
    doc = config["documentos"][nome]
    capa = config["capa"]
    modelo = Template((MODELO / "documento.html").read_text(encoding="utf-8"))
    arquivos = [DOCS / a for a in doc["arquivos"]]
    saida = DOCS / doc["saida"]
    niveis = doc.get("niveis_no_sumario", 2)

    conv = converter(arquivos, doc.get("titulo_dos_arquivos") == "omitir", config["fonte_das_figuras"])
    scripts = _scripts(conv.tem_mermaid)
    no_sumario = [s for s in conv.secoes if s.nivel <= niveis]

    with tempfile.TemporaryDirectory(prefix="documentos-") as tmp:
        tmp = Path(tmp)
        html_tmp = tmp / f"{nome}.html"
        pdf_tmp = tmp / f"{nome}.pdf"

        # 1) capa + sumário + uma linha de texto: a última página é onde o texto começa
        html_tmp.write_text(_html(modelo, capa, doc, sumario(conv.secoes, niveis), "<p>.</p>", ""), encoding="utf-8")
        pdf.imprimir(html_tmp, pdf_tmp)
        primeira_do_texto = pdf.numero_de_paginas(pdf_tmp)

        # 2) documento inteiro com números provisórios: página de cada seção
        html_tmp.write_text(
            _html(modelo, capa, doc, sumario(conv.secoes, niveis), conv.corpo, scripts), encoding="utf-8"
        )
        pdf.imprimir(html_tmp, pdf_tmp)
        paginas = pdf.achar_paginas(pdf_tmp, [(s.id, s.texto) for s in no_sumario], primeira_do_texto)

        # 3) documento final
        final = _html(modelo, capa, doc, sumario(conv.secoes, niveis, paginas), conv.corpo, scripts)
        html_tmp.write_text(final, encoding="utf-8")
        pdf.imprimir(html_tmp, saida)
        if guardar_html:
            shutil.copy(html_tmp, saida.with_suffix(".html"))

    total = pdf.numero_de_paginas(saida)
    print(
        f"  {saida.relative_to(RAIZ)}: {total} páginas, {len(conv.secoes)} seções, "
        f"{conv.figuras} figuras, {conv.tabelas} tabelas"
    )
    return saida


def main() -> None:
    config = json.loads((MODELO / "documentos.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description="Gera os PDFs no formato ABNT a partir dos Markdown de docs/.")
    parser.add_argument("documentos", nargs="*", metavar="documento",
                        help=f"quais gerar ({', '.join(config['documentos'])}); padrão: todos")
    parser.add_argument("--html", action="store_true", help="guarda também o HTML final ao lado do PDF")
    parser.add_argument("--diagramas", action="store_true",
                        help="só redesenha todos os diagramas de docs/diagramas/ (sem gerar PDF)")
    args = parser.parse_args()
    desconhecidos = set(args.documentos) - set(config["documentos"])
    if desconhecidos:
        parser.error(f"documento desconhecido: {', '.join(sorted(desconhecidos))}")

    if args.diagramas:
        diagramas.desenhar(DIAGRAMAS, todos=True)
        return
    diagramas.desenhar(DIAGRAMAS)

    for nome in args.documentos or list(config["documentos"]):
        inicio = time.time()
        print(f"Gerando {nome} ...")
        gerar(nome, config, args.html)
        print(f"  pronto em {time.time() - inicio:.0f} s")


if __name__ == "__main__":
    main()
