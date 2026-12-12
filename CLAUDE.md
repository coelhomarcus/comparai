# Comparaí – Trabalho 2 de Sistemas Distribuídos (UNIFESSPA)

Comparador de preços de supermercados: frontend Web (site do cliente :8080 e painel de controle :8081), backend FastAPI (:8000) e 4 serviços independentes (Atacadão 5001, Carrefour 5002, Mateus 5003, Pão de Açúcar 5004). Toda a comunicação é REST/JSON (Alternativa A do enunciado). Repositório: github.com/coelhomarcus/comparai.

## O enunciado é a referência

- Enunciado oficial: [docs/enunciado/trabalho2.md](docs/enunciado/trabalho2.md). Não edite o texto: ele é a transcrição do original.
- Checklist de atendimento: [docs/enunciado/checklist.md](docs/enunciado/checklist.md), com cada exigência, se está feita, como e onde.

**Sempre confira o enunciado** antes de dar uma tarefa por concluída e quando o usuário perguntar se o trabalho está completo:

- Toda mudança de funcionalidade, documentação, experimento ou roteiro precisa continuar atendendo ao enunciado. Se uma mudança deixar de cobrir um item, avise.
- **Mantenha o checklist em dia:** quando mudar um arquivo, caminho, função ou comportamento citado nele, atualize a linha correspondente (status, "como" e "onde").
- Ao responder "estamos atendendo ao professor?", use o checklist e confira no código; não confie só nele.
- Mínimos que não podem cair: 4 serviços independentes; pelo menos 10 RF e 6 RNF em `docs/tecnica/requisitos.md`; os 6 experimentos da seção 9; pelo menos 3 gráficos; os diagramas da seção 10; os itens 5 a 13 da demonstração (seção 12) cobertos em `docs/apresentacao/roteiro.md`.
- A documentação cita o enunciado pelos números das seções (ex.: "6.6", "seção 7", "itens 5 a 13"). Mantenha essas referências corretas.

## Documentação (`docs/`)

Índice em [docs/README.md](docs/README.md). Ao mover ou renomear um documento, atualize os links no `README.md`, em `docs/README.md`, no checklist, em `docs/modelo/documentos.json`, na árvore de `docs/tecnica/arquitetura.md` e neste arquivo.

| Pasta | Conteúdo | Seção do enunciado |
|---|---|---|
| `docs/enunciado/` | enunciado e checklist | todas |
| `docs/tecnica/` | `introducao.md`, `requisitos.md`, `arquitetura.md` (diagramas de `docs/diagramas/`), `api.md`, `tolerancia-a-falhas.md`, `deploy.md` | 4 a 8 e 10 |
| `docs/relatorio/` | `relatorio.md`, `resultados-experimentos.md`, `dados/` e `figuras/` (os três últimos gerados por `python -m experiments`) | 9 |
| `docs/entregaveis/` | **versão atual de cada entregável**: `documentacao-tecnica.pdf`, `relatorio-experimental.pdf` (gerados, ABNT), `apresentacao.pptx` e `apresentacao.pdf` | 11 |
| `docs/apresentacao/` | `roteiro.md` e `fontes/` (Inter e Archivo Black) | 12 |
| `docs/modelo/` | modelo dos PDFs: `documentos.json` (capa e lista de documentos), `abnt.css`, `documento.html` | — |
| `docs/diagramas/` | diagramas UML em PlantUML (`.puml`, estilo comum em `estilo.iuml`) e os `.svg` gerados | 10 |
| `docs/referencias/apis-reais/` | anotações das rotas das APIs reais | — |

## Entregáveis (`docs/entregaveis/`)

- `docs/entregaveis/` tem **sempre a versão mais atual** de todos os entregáveis da seção 11; o `README.md` da pasta diz o que é cada arquivo e onde estão os entregáveis 1 e 2 (aplicação e código).
- Toda mudança que afete um entregável termina com ele atualizado ali, no mesmo commit: Markdown de `docs/tecnica/` ou `docs/relatorio/` → gere os PDFs de novo (`python -m tools.documentos` já grava ali); slides → edite `apresentacao.pptx` ali e exporte `apresentacao.pdf` de novo, também ali.
- Não guarde cópias de entregáveis em outro lugar do repositório, nem versões antigas na pasta (o histórico fica no git).
- Entregável novo vai para essa pasta e entra no `README.md` dela e no checklist.

## PDFs no formato ABNT

- Os PDFs de `docs/entregaveis/` são gerados por `python -m tools.documentos` a partir dos Markdown listados em `docs/modelo/documentos.json`. **Nunca edite um PDF**: edite o Markdown ou o modelo e gere de novo.
- Depois de mudar um Markdown que entra num PDF (relatório ou documentação técnica), gere os PDFs de novo e inclua-os no mesmo commit, para não ficarem desatualizados.
- Siga as convenções de escrita de [docs/modelo/README.md](docs/modelo/README.md): `Tabela: legenda` antes de cada tabela e `![legenda](figura.png)` sozinho na linha. Arquivo novo que deva entrar num PDF precisa ser acrescentado em `documentos.json`.
- Depois de gerar, confira o PDF olhando as páginas (ex.: `pdftoppm -r 50 -png`), principalmente diagramas e tabelas largas.

## Diagramas

- Os diagramas são **PlantUML** em `docs/diagramas/*.puml`, desenhados em SVG por `python -m tools.documentos` (precisa do `plantuml`: `brew install plantuml`). Os `.md` usam o SVG como imagem. Não use Mermaid para diagramas novos.
- Use a notação UML certa para cada tipo (atores como bonecos nos casos de uso, `<<include>>`/`<<extend>>`, sequência com `par`, estados) e o estilo comum de `estilo.iuml`.
- Ao mudar um diagrama, renderize em PNG (`plantuml -tpng arquivo.puml`), olhe o resultado e itere até ficar limpo: sem setas cruzando, sem rótulos sobrepostos e com até ~800 px de largura, para o texto continuar legível no PDF. Apague os PNG depois; só o `.puml` e o `.svg` vão para o git.
- Commite o `.svg` junto com o `.puml`.

## Comandos

```bash
.venv/bin/python start.py              # sobe tudo (--fonte snapshot sem internet)
.venv/bin/python -m pytest -q          # testes unitários e de integração
.venv/bin/python -m experiments        # roda os 6 experimentos e gera CSV/gráficos
.venv/bin/python -m experiments --analisar   # só refaz tabelas e gráficos a partir dos CSV
.venv/bin/python -m tools.documentos   # redesenha os diagramas que mudaram e gera os PDFs ABNT (Chrome + PlantUML)
```

Texto do projeto (código, docs, commits) em português.
