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

Índice em [docs/README.md](docs/README.md). Ao mover ou renomear um documento, atualize os links no `README.md`, em `docs/README.md`, no checklist, na árvore de `docs/tecnica/arquitetura.md` e neste arquivo.

| Pasta | Conteúdo | Seção do enunciado |
|---|---|---|
| `docs/enunciado/` | enunciado e checklist | todas |
| `docs/tecnica/` | `requisitos.md`, `arquitetura.md` (diagramas Mermaid), `api.md`, `tolerancia-a-falhas.md`, `deploy.md` | 4 a 8 e 10 |
| `docs/relatorio/` | `relatorio.md`, `resultados-experimentos.md`, `dados/` e `figuras/` (os três últimos gerados por `python -m experiments`) | 9 |
| `docs/apresentacao/` | `roteiro.md` | 12 |
| `docs/referencias/apis-reais/` | anotações das rotas das APIs reais | — |

## Comandos

```bash
.venv/bin/python start.py              # sobe tudo (--fonte snapshot sem internet)
.venv/bin/python -m pytest -q          # testes unitários e de integração
.venv/bin/python -m experiments        # roda os 6 experimentos e gera CSV/gráficos
.venv/bin/python -m experiments --analisar   # só refaz tabelas e gráficos a partir dos CSV
```

Texto do projeto (código, docs, commits) em português.
