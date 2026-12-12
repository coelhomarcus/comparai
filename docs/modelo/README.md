# Modelo dos documentos em PDF (formato ABNT)

Os PDFs em `docs/entregaveis/` são gerados a partir dos Markdown de `docs/`. **Não edite o PDF**: edite o Markdown (ou este modelo) e gere de novo.

```bash
.venv/bin/python -m tools.documentos              # gera todos
.venv/bin/python -m tools.documentos relatorio    # só o relatório experimental
.venv/bin/python -m tools.documentos tecnica      # só a documentação técnica
.venv/bin/python -m tools.documentos --html       # guarda também o HTML, para abrir no navegador
.venv/bin/python -m tools.documentos --diagramas  # só redesenha os diagramas (.puml → .svg)
```

Precisa do **Google Chrome** (ou Chromium ou Edge) instalado; se ele não estiver no lugar padrão, indique o executável na variável de ambiente `CHROME`. Cada documento leva poucos segundos.

Os diagramas UML são desenhados com o **PlantUML** (`brew install plantuml`, que traz Java e Graphviz); veja [Diagramas](#diagramas). Sem o PlantUML, o gerador usa os SVG que já estão no repositório.

| PDF | Gerado de |
|---|---|
| [entregaveis/relatorio-experimental.pdf](../entregaveis/relatorio-experimental.pdf) | `relatorio/relatorio.md` |
| [entregaveis/documentacao-tecnica.pdf](../entregaveis/documentacao-tecnica.pdf) | `tecnica/introducao.md`, `requisitos.md`, `arquitetura.md`, `api.md`, `tolerancia-a-falhas.md` |

## O que fica em cada arquivo

| Arquivo | Para mudar |
|---|---|
| [documentos.json](documentos.json) | Dados da capa (instituição, integrantes, local, ano), a fonte padrão das figuras e a lista de documentos: título, subtítulo, texto de apresentação, quais Markdown entram e em que ordem, quantos níveis vão para o sumário e onde o PDF é salvo |
| [abnt.css](abnt.css) | A formatação: margens, fonte, espaçamento, recuo, estilo de cada nível de título, legendas, tabelas, sumário e capa |
| [documento.html](documento.html) | O esqueleto: ordem e conteúdo da capa, sumário e texto |

Para criar um documento novo, acrescente uma entrada em `documentos.documentos` no JSON; o nome da entrada é o que se passa na linha de comando.

## Como escrever o Markdown

O mesmo arquivo continua legível no GitHub; o gerador aplica as regras abaixo só no PDF.

- **Seções:** a numeração (1, 1.1, 1.1.1) é automática. Número escrito à mão no título (`## 2. Arquitetura`) e referências ao enunciado no fim (`(6.1)`) são removidos no PDF. "Referências", "Apêndice", "Anexo" e "Glossário" ficam sem número.
- **Título de cada arquivo:** com `"titulo_dos_arquivos": "secao"`, o `#` de cada arquivo vira uma seção primária (documentação técnica). Com `"omitir"`, o `#` e tudo antes do primeiro `##` são descartados e cada `##` vira seção primária (relatório, cujo título vai para a capa).
- **Figuras:** `![Legenda da figura](figuras/arquivo.png)` sozinho na linha vira "Figura N – Legenda da figura", com a fonte abaixo.
- **Diagramas:** entram como imagem, igual às figuras: `![Diagrama de casos de uso](../diagramas/casos-de-uso.svg)`. Veja [Diagramas](#diagramas). (Blocos ```` ```mermaid ```` ainda funcionam, com a legenda numa linha `%% Figura: legenda`, mas prefira o PlantUML.)
- **Tabelas:** uma linha `Tabela: legenda` antes da tabela, separada por uma linha em branco, vira "Tabela N – legenda", e a fonte vai abaixo da tabela. Tabela sem essa linha sai sem legenda.
- **Links** para arquivos do projeto viram texto simples; links `http(s)://` continuam.
- **Referências:** a lista da seção "Referências" sai sem marcadores, alinhada à esquerda, em espaçamento simples.

## Formatação usada

Formato ABNT (NBR 14724) sem as partes pré-textuais obrigatórias: só capa (com o texto de apresentação no lugar da folha de rosto), sumário e texto.

- A4, margens de 3 cm (superior e esquerda) e 2 cm (inferior e direita);
- Times New Roman 12, espaçamento 1,5, texto justificado, recuo de 1,25 cm na primeira linha dos parágrafos;
- número da página no canto superior direito, contado desde a capa e mostrado a partir da primeira página do texto;
- seções primárias em **NEGRITO MAIÚSCULO**, cada uma em página nova; secundárias em MAIÚSCULO; terciárias em **negrito**;
- legenda acima das figuras e tabelas, fonte abaixo, em tamanho 10;
- tabelas com bordas em todas as células e cabeçalho sombreado, repetido quando a tabela quebra de página;
- tabelas, código, legendas e citações longas em tamanho menor e espaçamento simples.

Para não começar cada seção primária em página nova, apague `break-before: page;` da regra `h1` em `abnt.css`.

## Diagramas

Os diagramas UML ficam em [docs/diagramas/](../diagramas/), um arquivo PlantUML (`.puml`) por diagrama, e o SVG gerado ao lado (o SVG vai para o git, porque é ele que aparece no GitHub e no PDF):

| Diagrama | Arquivo | Tipo UML |
|---|---|---|
| Arquitetura distribuída | `arquitetura.puml` | componentes e implantação |
| Casos de uso | `casos-de-uso.puml` | casos de uso (atores, `<<include>>`, `<<extend>>`) |
| Sequência da busca | `sequencia-busca.puml` | sequência |
| Fluxo dentro de um serviço | `fluxo-servico.puml` | atividades |
| Circuit breaker | `circuit-breaker.puml` | máquina de estados |

O visual comum (fonte, cores, bordas) fica em `estilo.iuml`, incluído por todos. Para mudar um diagrama, edite o `.puml` e rode `python -m tools.documentos`: ele redesenha só os SVG cujo `.puml` (ou o estilo) mudou e depois gera os PDFs.

Dicas para os diagramas caberem na página (a largura útil é de uns 605 px): mantenha o SVG com até ~800 px de largura, para o texto não ficar menor que ~7 pt impresso; quebre rótulos longos com `\n`; e, depois de mudar, olhe o PDF.

## Como funciona

`tools/documentos/diagramas.py` desenha os `.puml` que mudaram. `tools/documentos/conversao.py` converte o Markdown em HTML aplicando as regras acima. `tools/documentos/__main__.py` monta o HTML com o esqueleto e o CSS, e o Chrome imprime o PDF em três passadas: (1) só capa e sumário, para saber em que página o texto começa; (2) o documento inteiro, para achar a página de cada seção no texto do PDF; (3) o documento final, com as páginas no sumário.
