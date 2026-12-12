# Comparaí – agregador de preços de supermercados

Trabalho 2 de Sistemas Distribuídos (UNIFESSPA): evolução do comparador de preços do Trabalho 1 para uma **aplicação Web distribuída com tolerância a falhas**.

O cliente pesquisa um produto no site; o backend consulta **ao mesmo tempo** quatro serviços independentes, e cada serviço busca os preços na **API real** de um supermercado:

| Serviço | Porta | API real consultada |
|---|---|---|
| Atacadão | 5001 | GraphQL `ProductsQuery` da loja VTEX |
| Carrefour | 5002 | página de busca do Mercado Carrefour (formato *turbo-stream* do Remix) |
| Mateus | 5003 | índice de catálogo do Mateus Mais (`priority/queries`) |
| Pão de Açúcar | 5004 | API de busca do GPA (`/pa/search/search`) |

Protocolo: **Alternativa A – REST com JSON** em todas as ligações.

O frontend é dividido em dois sites independentes:

| Site | Porta | Para quem | O que tem |
|---|---|---|---|
| **Site do cliente** | 8080 | quem compra | busca, comparação de preços, aviso quando algum mercado não respondeu |
| **Painel de controle** | 8081 | quem testa e apresenta | simulação de falhas, estado do circuit breaker, métricas, tempo de cada serviço e registro de chamadas |

O site do cliente só usa a API pública do backend (`/api/busca`, `/api/mercados`); o painel usa a API administrativa (`/api/admin/...`).

```
 navegador                    backend :8000                         serviços             sites reais
┌──────────────┐  /api/busca ┌────────────────────────────┐  REST  ┌──────────────┐ HTTPS ┌────────────┐
│ cliente      │────────────▶│ busca em paralelo          │───────▶│ Atacadão     │──────▶│ atacadao   │
│ :8080        │             │ timeout · retry · circuit  │───────▶│ Carrefour    │──────▶│ carrefour  │
└──────────────┘             │ breaker · fallback ·       │───────▶│ Mateus       │──────▶│ mateusmais │
┌──────────────┐ /api/admin  │ consolidação · registro    │───────▶│ Pão de Açúcar│──────▶│ gpa        │
│ painel       │────────────▶│                            │        └──────────────┘       └────────────┘
│ :8081        │             └────────────────────────────┘        cada um: falhas simuladas,
└──────────────┘                                                   cache e snapshot offline
```

## Instalação

Requer **Python 3.12+**.

```bash
python3.12 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

No Windows, use `py -3.12 -m venv .venv` e `.venv\Scripts\pip install -r requirements.txt`, e troque `.venv/bin/python` por `.venv\Scripts\python` nos comandos abaixo. Todos os comandos são rodados da raiz do projeto.

## Executar

```bash
.venv/bin/python start.py
```

Sobe os 4 serviços, o backend, o site do cliente e o painel, cada um no seu processo, e mostra a saída de todos com prefixo colorido. Abra o **site do cliente em http://127.0.0.1:8080** e o **painel de controle em http://127.0.0.1:8081**. Ctrl+C encerra tudo.

| Opção | Efeito |
|---|---|
| `--fonte auto` (padrão) | API real; se ela falhar ou demorar mais de 4 s, usa o snapshot local |
| `--fonte ao_vivo` | só API real (falha de verdade se o site cair) |
| `--fonte snapshot` | tudo offline, a partir de `services/*/snapshot.json` (para apresentar sem internet) |
| `--sem-frontend` | não sobe o site do cliente nem o painel |

### Peças separadas (um terminal para cada)

```bash
.venv/bin/python -m services.atacadao
```

```bash
.venv/bin/python -m services.carrefour --atraso 2000
```

```bash
.venv/bin/python -m services.mateus --modo indisponivel
```

```bash
.venv/bin/python -m services.paodeacucar --fonte snapshot
```

```bash
.venv/bin/python -m backend
```

```bash
.venv/bin/python -m frontend cliente
```

```bash
.venv/bin/python -m frontend painel
```

Opções dos serviços: `--porta`, `--fonte auto|ao_vivo|snapshot`, `--atraso <ms>`, `--modo normal|indisponivel|sem_resposta|intermitente`. Para rodar em máquinas diferentes, aponte o backend para os serviços com `ATACADAO_URL`, `CARREFOUR_URL`, `MATEUS_URL`, `PAODEACUCAR_URL` (ex.: `CARREFOUR_URL=http://192.168.0.12:5002`), suba os serviços com `--host 0.0.0.0` e abra o site do cliente e o painel com `?backend=http://<ip>:8000`.

### Na VPS, com Docker Compose

```bash
cp .env.example .env   # preencha DOMINIO e a senha do painel
docker compose up -d --build
```

Cada componente roda no seu contêiner e um proxy (Caddy) atende tudo num domínio só, com HTTPS: o site em `/` e o painel, com senha, em `/painel/`. No Dokploy, use o `docker-compose.dokploy.yml` (o HTTPS fica com o Traefik do Dokploy). Passo a passo dos dois em [docs/tecnica/deploy.md](docs/tecnica/deploy.md).

## Usando as interfaces

### Site do cliente (http://127.0.0.1:8080)

- **Busca:** digite o produto (`arroz 5kg`, `café 500g`) e clique em **Comparar preços**. A lista vem ordenada por preço; troque para **Menor preço por kg/L** para comparar embalagens diferentes.
- **Supermercados:** a faixa abaixo da busca mostra, para cada supermercado, quantos produtos trouxe e o menor preço, ou "não respondeu". Clicar em um deles filtra a vitrine.
- **Vitrine:** a melhor oferta aparece em destaque; cada produto mostra o supermercado, o desconto quando há preço "de/por", o preço por kg/L e o botão para abrir o produto no site do supermercado.
- **Resultado parcial:** quando algum mercado falha, o cliente vê "Mostrando preços de 3 de 4 supermercados" e o motivo em linguagem simples; a lista continua com os outros mercados. Produtos vindos do fallback aparecem como "preço salvo".

### Painel de controle (http://127.0.0.1:8081)

- **Caixas (um por serviço):** a luz mostra o circuit breaker — verde fechado, amarela meio-aberto (testando), vermelha piscando aberto (bloqueando), cinza processo fora do ar. Abaixo: situação, última busca e métricas (tentativas, sucesso, tempo médio, p95, novas tentativas, chamadas bloqueadas).
- **Simular falha:** em cada caixa, **Normal**, **Fora do ar** (503), **Sem resposta**, **Instável** (50 % de erro) e o **Atraso** de 0 a 8 s. Marque *Voltar ao normal após 20 s* para uma indisponibilidade temporária. **Fechar o disjuntor manualmente** reinicia o circuito.
- **Normalizar tudo:** remove todas as falhas simuladas e fecha todos os circuitos.
- **Última busca:** tempo de resposta de cada serviço na busca mais recente feita por qualquer cliente, com o traço do limite de 5 s.
- **Parâmetros em uso:** timeout, prazo total, tentativas, circuit breaker e validade do fallback.
- **Registro de chamadas:** cada tentativa, nova tentativa, mudança de circuito, uso de preço salvo e falha simulada, em tempo real, com filtro por serviço.

Roteiro da demonstração: [docs/apresentacao/roteiro.md](docs/apresentacao/roteiro.md).

## Experimentos

Com o `start.py` **parado** (o script sobe o próprio sistema para poder derrubar processos):

```bash
.venv/bin/python -m experiments
```

Roda os 6 experimentos do enunciado (~5 min) e grava os CSV em `docs/relatorio/dados/`, os gráficos em `docs/relatorio/figuras/` e as tabelas em `docs/relatorio/resultados-experimentos.md`. Opções: `--only 2 4`, `--analisar` (só refaz tabelas e gráficos), `--rapido`, `--fonte snapshot`.

## Documentos em PDF (formato ABNT)

```bash
.venv/bin/python -m tools.documentos
```

Gera o [relatório experimental](docs/pdf/relatorio-experimental.pdf) e a [documentação técnica](docs/pdf/documentacao-tecnica.pdf) a partir dos Markdown de `docs/`, com capa, sumário paginado, seções numeradas e legendas de figuras e tabelas. Precisa do Google Chrome; os diagramas UML (PlantUML, em [docs/diagramas/](docs/diagramas/)) são redesenhados se tiverem mudado, o que precisa do `plantuml` (`brew install plantuml`). O modelo (capa, formatação e lista de documentos) fica em [docs/modelo/](docs/modelo/README.md).

## Testes

```bash
.venv/bin/python -m pytest
```

51 testes: circuit breaker, retry, falhas simuladas, adapters das APIs reais, consolidação e integração backend ↔ 4 serviços por HTTP (sem internet).

## Outros comandos

| Comando | Efeito |
|---|---|
| `.venv/bin/python -m tools.record_snapshots` | Regrava os snapshots offline a partir das APIs reais |
| `http://127.0.0.1:8000/docs` | Documentação interativa (OpenAPI) do backend |
| `http://127.0.0.1:5002/docs` | Documentação interativa de um serviço |
| `tail -f logs/eventos.jsonl` | Registro de falhas em JSON, uma linha por evento |
| `curl -X PUT 127.0.0.1:8000/api/admin/servicos/mateus/falhas -H 'content-type: application/json' -d '{"modo":"indisponivel"}'` | Liga uma falha pela linha de comando |

## Documentação

Índice completo em [docs/README.md](docs/README.md).

| Documento | Conteúdo |
|---|---|
| [docs/enunciado/trabalho2.md](docs/enunciado/trabalho2.md) | Enunciado do Trabalho 2 |
| [docs/enunciado/checklist.md](docs/enunciado/checklist.md) | Cada exigência do enunciado: se fizemos, como e onde está |
| [docs/pdf/](docs/pdf/) | Relatório experimental e documentação técnica em PDF, no formato ABNT (gerados) |
| [docs/tecnica/requisitos.md](docs/tecnica/requisitos.md) | Requisitos funcionais e não funcionais |
| [docs/tecnica/arquitetura.md](docs/tecnica/arquitetura.md) | Componentes, diagramas de arquitetura, casos de uso, sequência e circuit breaker, organização do código |
| [docs/tecnica/api.md](docs/tecnica/api.md) | Escolha do protocolo, endpoints REST e formato de todas as mensagens |
| [docs/tecnica/tolerancia-a-falhas.md](docs/tecnica/tolerancia-a-falhas.md) | Timeout (e justificativa), retry, circuit breaker, fallback, registro e simulação de falhas |
| [docs/tecnica/deploy.md](docs/tecnica/deploy.md) | Deploy na VPS com Docker Compose ou no Dokploy (um contêiner por componente, um domínio só) |
| [docs/relatorio/relatorio.md](docs/relatorio/relatorio.md) | Relatório experimental: tabelas, gráficos e análise |
| [docs/apresentacao/apresentacao.pptx](docs/apresentacao/apresentacao.pptx) | Slides da apresentação (editáveis) |
| [docs/apresentacao/roteiro.md](docs/apresentacao/roteiro.md) | Passo a passo da demonstração |
| [docs/referencias/apis-reais/](docs/referencias/apis-reais/) | Anotações originais das rotas das APIs dos supermercados |
| [docs/modelo/](docs/modelo/README.md) | Modelo dos PDFs: capa, formatação ABNT e lista de documentos |
