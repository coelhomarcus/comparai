"""Markdown → HTML no formato ABNT.

Além da conversão comum, aplica as regras do modelo:

* seções numeradas automaticamente (1, 1.1, 1.1.1); a numeração escrita à mão
  ("## 2. Arquitetura") e as referências ao enunciado no fim do título ("(6.1)")
  são removidas. "Referências", "Apêndice", "Anexo" e "Glossário" ficam sem número;
* imagens viram figuras numeradas, com o texto alternativo como legenda
  ("Figura 1 – ...") e a fonte abaixo;
* blocos ```mermaid viram figuras; a legenda vem de uma linha ``%% Figura: ...``
  dentro do bloco ou, se não houver, do título da seção;
* uma linha ``Tabela: título`` logo antes de uma tabela vira a legenda
  "Tabela N – título", e a fonte é posta abaixo da tabela;
* links para arquivos do projeto viram texto (no PDF não há para onde ir).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

import markdown

RE_TITULO = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
RE_CERCA = re.compile(r"^(`{3,}|~{3,})\s*([\w-]*)")
RE_NUMERO_MANUAL = re.compile(r"^\d+(?:\.\d+)*\.?\s+")
RE_REFERENCIA_ENUNCIADO = re.compile(r"\s*\((?:seção\s+)?\d+(?:\.\d+)?(?:\s+e\s+\d+(?:\.\d+)?)*\)$")
RE_IMAGEM = re.compile(r"^!\[(?P<legenda>[^\]]*)\]\((?P<src>[^)\s]+)\)\s*$")
RE_LEGENDA_TABELA = re.compile(r"^Tabela:\s*(.+?)\s*$")
RE_LEGENDA_MERMAID = re.compile(r"^\s*%%\s*Figura:\s*(.+?)\s*$")
RE_LINK_LOCAL = re.compile(r'<a href="(?!https?:|mailto:|#)[^"]*">(.*?)</a>', re.S)
RE_BLOCO = re.compile(r"<p>(XBLOCO\d+X)</p>")

SEM_NUMERO = {"referências", "referencias", "apêndice", "apêndices", "anexo", "anexos", "glossário"}

EXTENSOES = ["tables", "fenced_code", "attr_list", "sane_lists"]


@dataclass
class Secao:
    nivel: int
    numero: str  # vazio nas seções sem número
    titulo: str  # já no formato exibido (maiúsculas nos níveis 1 e 2)
    id: str

    @property
    def texto(self) -> str:
        """Título como aparece no PDF, sem marcação, para achar a página."""
        limpo = re.sub(r"[`*_]", "", self.titulo)
        return f"{self.numero} {limpo}".strip()


@dataclass
class Conversao:
    corpo: str = ""
    secoes: list[Secao] = field(default_factory=list)
    figuras: int = 0
    tabelas: int = 0
    tem_mermaid: bool = False


def _maiusculas(titulo: str) -> str:
    """Passa para maiúsculas, menos o que estiver entre crases (código)."""
    partes = re.split(r"(`[^`]*`)", titulo)
    return "".join(p if p.startswith("`") else p.upper() for p in partes)


def _limpar_titulo(titulo: str) -> str:
    titulo = RE_NUMERO_MANUAL.sub("", titulo)
    return RE_REFERENCIA_ENUNCIADO.sub("", titulo).strip()


class Conversor:
    def __init__(self, fonte_das_figuras: str) -> None:
        self.fonte = fonte_das_figuras
        self.resultado = Conversao()
        self._contadores = [0] * 6
        self._blocos: dict[str, str] = {}

    # ---------- blocos HTML guardados à parte (o Markdown não mexe neles) ----------

    def _bloco(self, conteudo: str) -> str:
        chave = f"XBLOCO{len(self._blocos)}X"
        self._blocos[chave] = conteudo
        return f"\n{chave}\n"

    def _fonte_html(self) -> str:
        return f'<p class="fonte">Fonte: {html.escape(self.fonte)}</p>'

    def _figura(self, legenda: str, conteudo: str) -> str:
        self.resultado.figuras += 1
        n = self.resultado.figuras
        return self._bloco(
            f'<figure>\n<figcaption>Figura {n} – {html.escape(legenda)}</figcaption>\n'
            f"{conteudo}\n{self._fonte_html()}\n</figure>"
        )

    # ---------- títulos ----------

    def _titulo(self, nivel: int, bruto: str) -> tuple[str, str]:
        """Devolve a linha Markdown do título e o título limpo (para legendas)."""
        limpo = _limpar_titulo(bruto)
        sem_numero = limpo.lower().split(" ")[0] in SEM_NUMERO  # "Apêndice A – ..." também
        if sem_numero:
            numero = ""
        else:
            self._contadores[nivel - 1] += 1
            for i in range(nivel, 6):
                self._contadores[i] = 0
            numero = ".".join(str(c) for c in self._contadores[:nivel])
        exibido = _maiusculas(limpo) if nivel <= 2 else limpo
        secao = Secao(nivel, numero, exibido, f"secao-{len(self.resultado.secoes) + 1}")
        self.resultado.secoes.append(secao)
        classe = " .sem-numero" if sem_numero else ""
        prefixo = f"{numero} " if numero else ""
        return f"{'#' * nivel} {prefixo}{exibido} {{#{secao.id}{classe}}}", limpo

    # ---------- um arquivo ----------

    def arquivo(self, caminho: Path, omitir_titulo: bool) -> None:
        linhas = caminho.read_text(encoding="utf-8").splitlines()
        deslocamento = 1 if omitir_titulo else 0
        if omitir_titulo:
            # descarta o título do arquivo e o que vem antes da primeira seção (cabeçalho manual)
            inicio = next((i for i, l in enumerate(linhas) if l.startswith("## ")), len(linhas))
            linhas = linhas[inicio:]

        saida: list[str] = []
        titulo_atual = ""
        cerca: str | None = None
        mermaid: list[str] | None = None
        legenda_tabela: str | None = None
        em_tabela = False
        em_referencias = False

        def fechar_tabela() -> None:
            nonlocal em_tabela, legenda_tabela
            if em_tabela and legenda_tabela is not None:
                saida.append(self._bloco(self._fonte_html()))
            em_tabela = False
            legenda_tabela = None

        for linha in linhas:
            # dentro de um bloco de código
            if cerca is not None:
                if linha.startswith(cerca):
                    if mermaid is not None:
                        saida.append(self._mermaid(mermaid, titulo_atual))
                        mermaid = None
                    else:
                        saida.append(linha)
                    cerca = None
                elif mermaid is not None:
                    mermaid.append(linha)
                else:
                    saida.append(linha)
                continue

            if em_tabela and not linha.lstrip().startswith("|"):
                fechar_tabela()

            m = RE_CERCA.match(linha)
            if m:
                cerca = m.group(1)
                if m.group(2) == "mermaid":
                    mermaid = []
                else:
                    saida.append(linha)
                continue

            m = RE_TITULO.match(linha)
            if m:
                nivel = len(m.group(1)) - deslocamento
                if nivel < 1:
                    continue
                if em_referencias:
                    saida.append(self._bloco("</div>"))
                    em_referencias = False
                linha_md, titulo_atual = self._titulo(min(nivel, 6), m.group(2))
                saida.extend(["", linha_md, ""])
                if titulo_atual.lower() in ("referências", "referencias"):
                    saida.append(self._bloco('<div class="referencias">'))
                    em_referencias = True
                continue

            m = RE_IMAGEM.match(linha)
            if m:
                src = (caminho.parent / m.group("src")).resolve()
                img = f'<img src="{src.as_uri()}" alt="">'
                saida.append(self._figura(m.group("legenda"), img))
                continue

            m = RE_LEGENDA_TABELA.match(linha)
            if m:
                self.resultado.tabelas += 1
                legenda_tabela = m.group(1)
                saida.append(self._bloco(
                    f'<p class="legenda-tabela">Tabela {self.resultado.tabelas} – {html.escape(legenda_tabela)}</p>'
                ))
                continue

            if linha.lstrip().startswith("|"):
                em_tabela = True
            saida.append(linha)

        fechar_tabela()
        if em_referencias:
            saida.append(self._bloco("</div>"))

        corpo = markdown.markdown("\n".join(saida), extensions=EXTENSOES, output_format="html")
        corpo = RE_LINK_LOCAL.sub(r"\1", corpo)
        corpo = RE_BLOCO.sub(lambda m: self._blocos[m.group(1)], corpo)
        self.resultado.corpo += corpo + "\n"

    def _mermaid(self, linhas: list[str], titulo_atual: str) -> str:
        self.resultado.tem_mermaid = True
        legenda = titulo_atual
        for l in linhas:
            m = RE_LEGENDA_MERMAID.match(l)
            if m:
                legenda = m.group(1)
                break
        codigo = "\n".join(l for l in linhas if not RE_LEGENDA_MERMAID.match(l))
        return self._figura(legenda, f'<pre class="mermaid">{html.escape(codigo)}</pre>')


def converter(arquivos: list[Path], omitir_titulos: bool, fonte_das_figuras: str) -> Conversao:
    conversor = Conversor(fonte_das_figuras)
    for arquivo in arquivos:
        conversor.arquivo(arquivo, omitir_titulos)
    return conversor.resultado


def sumario(secoes: list[Secao], niveis: int, paginas: dict[str, int] | None = None) -> str:
    """Linhas do sumário; sem `paginas`, usa um número provisório (primeira passada)."""
    linhas = []
    for s in secoes:
        if s.nivel > niveis:
            continue
        pagina = paginas.get(s.id, 0) if paginas else 0
        titulo = markdown.markdown(s.titulo).removeprefix("<p>").removesuffix("</p>")
        linhas.append(
            f'<p class="sumario-linha nivel-{s.nivel}"><span class="num">{s.numero}</span>'
            f'<span class="titulo">{titulo}</span><span class="pontos"></span>'
            f'<span class="pagina">{pagina or "00"}</span></p>'
        )
    return "\n  ".join(linhas)
