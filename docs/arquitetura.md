# Arquitetura

O Market Sync é um agregador de preços de supermercados. O usuário digita um produto na interface Web, o backend consulta **quatro serviços independentes** ao mesmo tempo, e cada serviço consulta a **API real** de um supermercado: Atacadão, Carrefour, Mateus e Pão de Açúcar. O resultado volta consolidado, ordenado por preço e com o preço por kg/L calculado.

Toda a comunicação entre os componentes usa **HTTP com mensagens JSON (REST)** — Alternativa A do enunciado.

## Componentes e processos

| Componente | Processo | Porta | Tecnologia | Responsabilidade |
|---|---|---|---|---|
| Frontend | `python -m frontend` | 8080 | HTML, CSS, JavaScript (módulos ES) | Busca, resultados, aviso de resultado parcial, painel dos serviços, simulação de falhas, registro de chamadas |
| Backend | `python -m backend` | 8000 | Python, FastAPI, httpx (assíncrono) | Recebe a busca, consulta os serviços em paralelo, timeout, retry, circuit breaker, fallback, consolidação, registro de eventos |
| Serviço Atacadão | `python -m services.atacadao` | 5001 | FastAPI | Traduz a busca para o GraphQL do Atacadão (VTEX) |
| Serviço Carrefour | `python -m services.carrefour` | 5002 | FastAPI | Traduz a busca para o *turbo-stream* do site do Carrefour (Remix) |
| Serviço Mateus | `python -m services.mateus` | 5003 | FastAPI | Traduz a busca para o índice de catálogo do Mateus Mais |
| Serviço Pão de Açúcar | `python -m services.paodeacucar` | 5004 | FastAPI | Traduz a busca para a API REST de busca do GPA |

Cada peça é um processo do sistema operacional. Os endereços vêm de `common/settings.py` e podem ser trocados por variáveis de ambiente (`CARREFOUR_URL=http://10.0.0.7:5002`, `BACKEND_PORT=9000`...), então os serviços podem rodar em máquinas diferentes.

## Diagrama de arquitetura distribuída

```mermaid
flowchart LR
    U([Usuário]) --> F

    subgraph Navegador
      F[Frontend<br/>HTML + JS<br/>:8080]
    end

    F -- "REST/JSON<br/>GET /api/busca<br/>GET /api/servicos<br/>PUT /api/servicos/{id}/falhas" --> B

    subgraph Backend[:8000 Backend FastAPI]
      direction TB
      R[Rotas REST] --> AG[Agregador<br/>asyncio.gather]
      AG --> SC1[ServiceClient<br/>timeout + retry + circuit breaker]
      AG --> CO[Consolidação<br/>ordena, preço por kg/L]
      AG --> FB[(Cache do último<br/>resultado bom)]
      SC1 --> EV[(Registro de eventos<br/>memória + logs/eventos.jsonl)]
    end

    SC1 -- "REST/JSON<br/>GET /api/produtos?nome=" --> S1[Serviço Atacadão :5001]
    SC1 -- "REST/JSON" --> S2[Serviço Carrefour :5002]
    SC1 -- "REST/JSON" --> S3[Serviço Mateus :5003]
    SC1 -- "REST/JSON" --> S4[Serviço Pão de Açúcar :5004]

    S1 -- "GraphQL (HTTPS)" --> A1[(atacadao.com.br)]
    S2 -- "turbo-stream (HTTPS)" --> A2[(mercado.carrefour.com.br)]
    S3 -- "POST JSON (HTTPS)" --> A3[(app.mateusmais.com.br)]
    S4 -- "POST JSON (HTTPS)" --> A4[(api.vendas.gpa.digital)]
```

Dentro de cada serviço:

```mermaid
flowchart LR
    REQ[GET /api/produtos] --> FI{Falha simulada?<br/>atraso / 503 /<br/>sem resposta / instável}
    FI -- sim --> ERR[atraso ou erro HTTP]
    FI -- não --> CA{Cache local<br/>5 min?}
    CA -- sim --> OK[200 + produtos<br/>origem=cache]
    CA -- não --> AD[Adapter do mercado<br/>API real, timeout 4 s]
    AD -- ok --> OK2[200 + produtos<br/>origem=ao_vivo]
    AD -- falhou --> SN{Snapshot local?}
    SN -- sim --> OK3[200 + produtos<br/>origem=snapshot]
    SN -- não --> E502[502 erro]
```

## Diagrama de casos de uso

```mermaid
flowchart LR
    Usuario([Usuário])
    Avaliador([Responsável pelos testes])

    subgraph Market Sync
      UC1((Buscar produto))
      UC2((Comparar preços<br/>e preço por kg/L))
      UC3((Ordenar resultados))
      UC4((Ver situação<br/>dos mercados))
      UC5((Ver resultados parciais<br/>e avisos de falha))
      UC6((Simular falha<br/>em um serviço))
      UC7((Fechar disjuntor<br/>manualmente))
      UC8((Acompanhar registro<br/>de chamadas))
      UC9((Executar experimentos))
    end

    Usuario --- UC1
    Usuario --- UC3
    Usuario --- UC4
    UC1 -. inclui .-> UC2
    UC1 -. estende .-> UC5
    Avaliador --- UC6
    Avaliador --- UC7
    Avaliador --- UC8
    Avaliador --- UC9
```

## Diagrama de sequência: buscar produto

Cenário com o Carrefour fora do ar e o circuito ainda fechado.

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant F as Frontend
    participant B as Backend
    participant CB as Circuit breaker<br/>(por serviço)
    participant A as Serviço Atacadão
    participant C as Serviço Carrefour
    participant M as Serviço Mateus
    participant P as Serviço Pão de Açúcar
    participant API as APIs reais

    U->>F: digita "arroz 5kg" e clica em Comparar preços
    F->>B: GET /api/busca?termo=arroz 5kg
    par consulta paralela (asyncio.gather)
        B->>CB: Atacadão permite chamada?
        CB-->>B: sim (fechado)
        B->>A: GET /api/produtos?nome=arroz 5kg (timeout 5 s)
        A->>API: GraphQL ProductsQuery
        API-->>A: produtos
        A-->>B: 200 {status: sucesso, produtos}
    and
        B->>C: GET /api/produtos (tentativa 1)
        C--xB: conexão recusada
        Note over B: espera 0,2 s (backoff)
        B->>C: tentativa 2
        C--xB: conexão recusada
        Note over B: espera 0,4 s
        B->>C: tentativa 3
        C--xB: conexão recusada
        B->>CB: registrar falha (1/3)
    and
        B->>M: GET /api/produtos
        M-->>B: 200 {produtos}
    and
        B->>P: GET /api/produtos
        P-->>B: 200 {produtos}
    end
    B->>B: registra eventos, consolida, ordena,<br/>usa cache do Carrefour se houver
    B-->>F: 200 {resumo: parcial, servicos[], produtos[], melhor_oferta}
    F-->>U: produtos de 3 mercados + aviso<br/>"Carrefour fora do ar depois de 3 tentativas"
```

## Circuit breaker

Um disjuntor por serviço, dentro do backend (`backend/resilience/circuit_breaker.py`).

```mermaid
stateDiagram-v2
    [*] --> Fechado
    Fechado --> Fechado: sucesso (zera falhas)
    Fechado --> Aberto: 3 falhas seguidas
    Aberto --> Aberto: chamada bloqueada na hora<br/>(nem toca na rede)
    Aberto --> MeioAberto: passaram 15 s
    MeioAberto --> Fechado: chamada de teste ok
    MeioAberto --> Aberto: chamada de teste falhou<br/>(novo período de 15 s)
    MeioAberto --> MeioAberto: outras chamadas bloqueadas<br/>enquanto o teste não termina
```

Detalhes em [tolerancia-a-falhas.md](tolerancia-a-falhas.md).

## Organização do código

```
market-sync/
├── start.py                 sobe tudo (4 serviços + backend + frontend); Ctrl+C encerra
├── common/settings.py       portas, endereços, timeouts, retry, circuit breaker (com justificativas)
├── services/                os 4 serviços independentes
│   ├── core/                o que todo serviço tem em comum
│   │   ├── app.py           API REST do serviço (/api/produtos, /health, /admin/falhas)
│   │   ├── adapter.py       contrato MarketAdapter (cada mercado implementa buscar())
│   │   ├── faults.py        simulação de falhas (atraso, 503, sem resposta, instável)
│   │   ├── models.py        formato das mensagens JSON (pydantic)
│   │   ├── snapshot.py      modo offline / reserva quando a API real falha
│   │   ├── ttl_cache.py     cache das respostas da API real
│   │   └── runner.py        linha de comando comum (--porta, --fonte, --atraso, --modo)
│   ├── atacadao/            adapter GraphQL + snapshot.json
│   ├── carrefour/           adapter + decodificador turbo-stream + snapshot.json
│   ├── mateus/              adapter + snapshot.json
│   └── paodeacucar/         adapter + snapshot.json
├── backend/
│   ├── app.py               fábrica do app, configuração, CORS
│   ├── api/                 rotas: busca.py, servicos.py, eventos.py
│   ├── aggregator.py        consulta paralela, resultado parcial, fallback
│   ├── service_client.py    chamada a um serviço: timeout + retry + circuit breaker
│   ├── resilience/          circuit_breaker.py, retry.py
│   ├── consolidation.py     junta, ordena, calcula preço por kg/L
│   └── event_log.py         registro de falhas e tempos (memória + JSONL)
├── frontend/
│   ├── __main__.py          servidor estático
│   └── public/              index.html, styles.css, js/ (api, caixas, resultados, eventos)
├── experiments/             os 6 experimentos obrigatórios (CSV + gráficos)
├── tests/                   testes unitários e de integração (pytest)
├── tools/record_snapshots.py  grava os snapshots a partir das APIs reais
└── docs/                    documentação, relatório e anotações das APIs reais
```
