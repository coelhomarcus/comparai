# Requisitos

## Requisitos funcionais

Tabela: Requisitos funcionais

| Código | Requisito | Onde é atendido |
|---|---|---|
| RF01 | Disponibilizar um site para o cliente buscar e comparar preços, sem os controles de teste. | `frontend/cliente/` |
| RF02 | Receber as buscas pelo site e enviá-las ao backend via REST/JSON. | `frontend/cliente/js/api.js`, `GET /api/busca` |
| RF03 | Consultar quatro serviços independentes de supermercado. | `backend/aggregator.py`, `services/*` |
| RF04 | Cada serviço obtém os produtos da API real do seu supermercado e os devolve num JSON comum. | `services/*/adapter.py`, `services/core/models.py` |
| RF05 | Consolidar as respostas numa lista ordenável (preço, preço por kg/L, mercado, nome) e indicar a melhor oferta. | `backend/consolidation.py` |
| RF06 | Calcular o preço por kg ou L, com a medida informada pela API ou, na falta dela, lida do nome do produto. | `services/*/adapter.py`, `backend/consolidation.py` |
| RF07 | Identificar serviços indisponíveis (conexão recusada, 503, timeout) e informar o motivo ao usuário. | `backend/service_client.py`, aviso no site do cliente |
| RF08 | Apresentar resultados parciais quando um serviço falhar, usando o último resultado salvo dele, se houver. | `backend/aggregator.py` |
| RF09 | Cada serviço permite simular, em tempo de execução, atraso, indisponibilidade (503), ausência de resposta, falha intermitente e recuperação. | `services/core/faults.py`, `PUT /admin/falhas`, painel |
| RF10 | Repetir chamadas com falha transitória, com limite de tentativas e intervalo crescente. | `backend/resilience/retry.py` |
| RF11 | Suspender as chamadas a um serviço com falhas recorrentes (circuit breaker) e testar sua volta depois de um intervalo. | `backend/resilience/circuit_breaker.py` |
| RF12 | Registrar cada chamada: serviço, data/hora, tempo, resultado, tentativa, erro e estado do circuito. | `backend/event_log.py`, `logs/eventos.jsonl`, `GET /api/admin/eventos` |
| RF13 | Oferecer um painel, separado do site, com a situação de cada serviço, as métricas e o registro de chamadas ao vivo. | `frontend/painel/`, `/api/admin/...` |
| RF14 | Executar os experimentos e gerar tabelas e gráficos. | `python -m experiments` |

## Requisitos não funcionais

Tabela: Requisitos não funcionais

| Código | Requisito | Como é atendido |
|---|---|---|
| RNF01 | Frontend e backend independentes; site do cliente separado do painel. | Processos e portas diferentes (8080, 8081, 8000); o site só usa `/api/busca` e `/api/mercados`. |
| RNF02 | Serviços executam de forma independente. | Um processo por serviço (5001–5004), com endereço configurável. |
| RNF03 | Toda comunicação usa REST com JSON. | HTTP/JSON em todas as chamadas; contrato OpenAPI em `/docs`. |
| RNF04 | O backend não espera um serviço mais de 5 s por tentativa nem 6 s no total. | Timeout por tentativa e prazo total no `ServiceClient`. |
| RNF05 | A falha de um serviço não interrompe a aplicação. | Consulta paralela com erros isolados, resultado parcial e fallback. |
| RNF06 | Com cache, 95 % das buscas em menos de 100 ms com até 5 usuários simultâneos. | Backend assíncrono (medido no experimento 5). |
| RNF07 | Funciona sem internet, com os snapshots locais. | `--fonte snapshot` e reserva automática no modo `auto`. |
| RNF08 | Experimentos reprodutíveis. | `python -m experiments` sobe o sistema e grava CSV e gráficos. |
| RNF09 | Serviço que volta ao ar é consultado de novo sem reiniciar o backend. | Estado meio-aberto do circuit breaker (experimento 6). |
| RNF10 | As interfaces funcionam no celular e pelo teclado. | Layout responsivo e foco visível. |
