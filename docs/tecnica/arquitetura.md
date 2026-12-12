# Arquitetura

O sistema tem sete processos independentes que se comunicam por **HTTP com JSON (REST)**, a Alternativa A do enunciado.

## Componentes e processos

Tabela: Componentes e processos do sistema

| Componente | Processo | Porta | Função |
|---|---|---|---|
| Site do cliente | `python -m frontend cliente` | 8080 | Busca e comparação de preços (API pública) |
| Painel de controle | `python -m frontend painel` | 8081 | Falhas simuladas, circuitos, métricas e registro (API `/api/admin`) |
| Backend | `python -m backend` | 8000 | Consulta paralela, tolerância a falhas, consolidação e registro (FastAPI, httpx) |
| Serviço Atacadão | `python -m services.atacadao` | 5001 | API GraphQL do Atacadão |
| Serviço Carrefour | `python -m services.carrefour` | 5002 | *turbo-stream* do site do Carrefour |
| Serviço Mateus | `python -m services.mateus` | 5003 | Índice de catálogo do Mateus Mais |
| Serviço Pão de Açúcar | `python -m services.paodeacucar` | 5004 | API REST de busca do GPA |

Os endereços ficam em `common/settings.py` e podem ser trocados por variáveis de ambiente (ex.: `CARREFOUR_URL=http://10.0.0.7:5002`), para rodar cada processo em uma máquina.

## Diagrama de arquitetura distribuída

![Arquitetura distribuída do Comparaí](../diagramas/arquitetura.svg)

Dentro de cada serviço, a busca segue este fluxo:

![Fluxo de uma busca dentro de um serviço de supermercado](../diagramas/fluxo-servico.svg)

## Diagrama de casos de uso

![Diagrama de casos de uso](../diagramas/casos-de-uso.svg)

## Diagrama de sequência: buscar produto

Busca com o Carrefour fora do ar e o circuito ainda fechado.

![Diagrama de sequência da busca de um produto, com o Carrefour fora do ar](../diagramas/sequencia-busca.svg)

## Circuit breaker

Há um disjuntor por serviço no backend (`backend/resilience/circuit_breaker.py`). O diagrama de estados está em [Mecanismos de tolerância a falhas](tolerancia-a-falhas.md).

## Organização do código

```
comparai/
├── start.py                 sobe todos os processos; Ctrl+C encerra
├── common/settings.py       portas, endereços e parâmetros de tolerância a falhas
├── services/                os 4 serviços
│   ├── core/                código comum: API REST, falhas simuladas, cache, snapshot
│   └── atacadao/, carrefour/, mateus/, paodeacucar/   adapter + snapshot.json
├── backend/
│   ├── api/                 rotas do cliente (busca) e administrativas (/api/admin)
│   ├── aggregator.py        consulta paralela, resultado parcial, fallback
│   ├── service_client.py    timeout + retry + circuit breaker
│   ├── resilience/          circuit_breaker.py, retry.py
│   ├── consolidation.py     ordena e calcula o preço por kg/L
│   └── event_log.py         registro de eventos (memória + JSONL)
├── frontend/                site do cliente (cliente/), painel (painel/) e arquivos comuns
├── experiments/             os 6 experimentos (CSV + gráficos)
├── tests/                   testes (pytest)
├── tools/                   gravação dos snapshots; geração dos PDFs e diagramas
├── deploy/, Dockerfile, docker-compose*.yml   deploy com Docker
└── docs/                    índice em docs/README.md
    ├── enunciado/           enunciado e checklist
    ├── tecnica/             requisitos, arquitetura, API, tolerância a falhas, deploy
    ├── relatorio/           relatório, dados/ (CSV) e figuras/
    ├── entregaveis/         versão atual de cada entregável (PDFs e slides)
    ├── apresentacao/        roteiro da demonstração
    ├── diagramas/           diagramas PlantUML e SVG
    ├── modelo/              modelo dos PDFs ABNT
    └── referencias/         anotações das APIs reais
```
