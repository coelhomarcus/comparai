# Documentação do Comparaí

```
docs/
├── entregaveis/        versão atual de cada entregável: PDFs e slides
├── enunciado/          o que o professor pede e como estamos atendendo
├── tecnica/            documentação técnica (entregável 3)
├── relatorio/          relatório experimental (entregável 4)
├── apresentacao/       roteiro da demonstração e fontes dos slides (entregável 5)
├── modelo/             modelo dos PDFs: capa, formatação e lista de documentos
├── diagramas/          diagramas UML em PlantUML (.puml) e os SVG gerados
└── referencias/        anotações das APIs reais dos supermercados
```

## Entregáveis

A pasta [entregaveis/](entregaveis/README.md) tem sempre a versão mais atual de cada entregável da seção 11 do enunciado.

## Enunciado

| Documento | Conteúdo |
|---|---|
| [enunciado/trabalho2.md](enunciado/trabalho2.md) | Enunciado oficial do Trabalho 2 (transcrição, não editar) |
| [enunciado/checklist.md](enunciado/checklist.md) | Cada exigência do enunciado: se fizemos, como e onde está |

## Documentação técnica

| Documento | Conteúdo | Seção do enunciado |
|---|---|---|
| [tecnica/introducao.md](tecnica/introducao.md) | Apresentação do sistema e deste conjunto de documentos | — |
| [tecnica/requisitos.md](tecnica/requisitos.md) | Requisitos funcionais e não funcionais | 8 |
| [tecnica/arquitetura.md](tecnica/arquitetura.md) | Componentes; diagramas de arquitetura, casos de uso, sequência e circuit breaker; organização do código | 4 e 10 |
| [tecnica/api.md](tecnica/api.md) | Escolha do protocolo, endpoints REST e formato das mensagens | 5 e 10 |
| [tecnica/tolerancia-a-falhas.md](tecnica/tolerancia-a-falhas.md) | Timeout (e justificativa), retry, circuit breaker, resultado parcial, registro e simulação de falhas | 6 e 7 |
| [tecnica/deploy.md](tecnica/deploy.md) | Deploy com Docker Compose ou Dokploy | — |

## Relatório experimental

| Documento | Conteúdo | Seção do enunciado |
|---|---|---|
| [relatorio/relatorio.md](relatorio/relatorio.md) | Relatório: arquitetura, protocolo, experimentos, resultados, discussão e conclusões | 9 |
| [relatorio/resultados-experimentos.md](relatorio/resultados-experimentos.md) | Tabelas geradas por `python -m experiments` | 9 |
| [relatorio/dados/](relatorio/dados/) | CSV de cada experimento (gerado) | 9 |
| [relatorio/figuras/](relatorio/figuras/) | Gráficos de cada experimento (gerado) | 9.1 |

## PDFs no formato ABNT

Gerados por `python -m tools.documentos` a partir dos Markdown acima, direto em `entregaveis/`. Não edite os PDFs: edite o Markdown e gere de novo.

| Documento | Gerado de | Entregável |
|---|---|---|
| [entregaveis/relatorio-experimental.pdf](entregaveis/relatorio-experimental.pdf) | `relatorio/relatorio.md` | 4 |
| [entregaveis/documentacao-tecnica.pdf](entregaveis/documentacao-tecnica.pdf) | `tecnica/` (introdução, requisitos, arquitetura, API, tolerância a falhas) | 3 |
| [modelo/](modelo/README.md) | Capa, formatação ABNT, lista de documentos e regras de escrita do Markdown | — |
| [diagramas/](diagramas/) | Arquitetura, casos de uso, sequência, fluxo do serviço e circuit breaker, em PlantUML | 10 |

## Apresentação

| Documento | Conteúdo | Seção do enunciado |
|---|---|---|
| [entregaveis/apresentacao.pptx](entregaveis/apresentacao.pptx) | Slides editáveis (PowerPoint, Keynote ou Google Slides), com notas do apresentador; [PDF](entregaveis/apresentacao.pdf) para conferência. Fontes Inter e Archivo Black em [apresentacao/fontes/](apresentacao/fontes/) | 11 e 12 |
| [apresentacao/roteiro.md](apresentacao/roteiro.md) | Passo a passo da demonstração, cobrindo os itens 5 a 13 | 12 |

## Referências

| Documento | Conteúdo |
|---|---|
| [referencias/apis-reais/](referencias/apis-reais/) | Rotas e exemplos de requisição das APIs de cada supermercado, usados para escrever os adapters |
