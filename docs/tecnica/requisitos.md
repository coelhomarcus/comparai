# Requisitos

## Requisitos funcionais

Tabela: Requisitos funcionais

| Código | Requisito | Onde é atendido |
|---|---|---|
| RF01 | O sistema deve disponibilizar um site para o cliente buscar produtos e comparar preços, sem acesso aos controles de teste. | `frontend/cliente/` |
| RF02 | O sistema deve receber as buscas do cliente por meio do site e encaminhá-las ao backend via REST/JSON. | `frontend/cliente/js/api.js`, `GET /api/busca` |
| RF03 | O backend deve consultar quatro serviços independentes de supermercado (Atacadão, Carrefour, Mateus, Pão de Açúcar). | `backend/aggregator.py`, `services/*` |
| RF04 | Cada serviço deve obter os produtos da API real do seu supermercado e devolvê-los em um formato JSON comum. | `services/*/adapter.py`, `services/core/models.py` |
| RF05 | O backend deve consolidar as respostas em uma única lista, ordenável por preço, preço por kg/L, mercado ou nome, e indicar a melhor oferta. | `backend/consolidation.py` |
| RF06 | O sistema deve calcular o preço por quilo ou por litro, para comparar embalagens diferentes: primeiro com a medida informada pela API do supermercado (peso, volume ou preço por kg dos produtos a granel) e, quando ela não vem, a partir do nome do produto. | `services/*/adapter.py`, `_preco_unitario()` e `extrair_medida()` em `backend/consolidation.py` |
| RF07 | O sistema deve identificar serviços indisponíveis (conexão recusada, HTTP 503, timeout) e informar o motivo ao usuário. | `backend/service_client.py`, aviso no site do cliente |
| RF08 | O sistema deve apresentar resultados parciais quando algum serviço falhar, e usar o último resultado salvo daquele serviço quando houver. | `backend/aggregator.py` |
| RF09 | Cada serviço deve permitir simular atraso artificial, indisponibilidade (503), ausência de resposta, falhas intermitentes e recuperação, ativáveis em tempo de execução. | `services/core/faults.py`, `PUT /admin/falhas`, botões das caixas no painel de controle |
| RF10 | O backend deve repetir automaticamente chamadas que falharem por motivo transitório, com limite de tentativas e intervalo crescente. | `backend/resilience/retry.py` |
| RF11 | O backend deve interromper temporariamente as chamadas a um serviço com falhas recorrentes (circuit breaker) e testar sua recuperação depois de um intervalo. | `backend/resilience/circuit_breaker.py` |
| RF12 | O sistema deve registrar, para cada chamada, serviço, data/hora, tempo de resposta, resultado, tentativa, erro e estado do circuito. | `backend/event_log.py`, `logs/eventos.jsonl`, `GET /api/admin/eventos` |
| RF13 | Um painel de controle separado do site do cliente deve mostrar a situação de cada serviço (no ar, falha simulada, estado do circuito, métricas) e o registro de chamadas em tempo real, e permitir normalizar todos os serviços. | `frontend/painel/`, `/api/admin/...` |
| RF14 | O sistema deve permitir executar os experimentos de desempenho e tolerância a falhas e gerar tabelas e gráficos. | `python -m experiments` |

## Requisitos não funcionais

Tabela: Requisitos não funcionais

| Código | Requisito | Como é atendido |
|---|---|---|
| RNF01 | Frontend e backend devem ser independentes, e a interface do cliente separada da administrativa. | Processos e portas diferentes (cliente 8080, painel 8081, backend 8000); comunicação só por HTTP com CORS; o site do cliente usa só `/api/busca` e `/api/mercados`. |
| RNF02 | Os serviços devem executar de forma independente. | Um processo por serviço (5001–5004), endereços configuráveis por variável de ambiente; cada um pode subir e cair sozinho. |
| RNF03 | Toda comunicação entre componentes deve usar REST com JSON. | Frontend ↔ backend ↔ serviços em HTTP/JSON; contratos OpenAPI em `/docs`. |
| RNF04 | O backend não deve esperar um serviço por mais de 5 s por tentativa nem 6 s no total. | Timeout por tentativa + prazo total no `ServiceClient`. |
| RNF05 | A falha de um serviço não deve interromper a aplicação. | Consulta paralela com isolamento de erros; resultado parcial; fallback. |
| RNF06 | Com os serviços respondendo do cache, 95 % das buscas devem levar menos de 100 ms com até 10 usuários simultâneos. | Backend assíncrono com pool de conexões (medido no experimento 5). |
| RNF07 | O sistema deve continuar funcionando sem internet, usando os snapshots locais. | `--fonte snapshot` e reserva automática no modo `auto`. |
| RNF08 | O sistema deve permitir a realização de experimentos reprodutíveis. | `python -m experiments` sobe o próprio sistema e grava CSV/gráficos. |
| RNF09 | Um serviço que volta ao ar deve ser consultado de novo sem reiniciar o backend. | Circuit breaker meio-aberto; conexões novas a cada falha (experimento 6). |
| RNF10 | As duas interfaces devem funcionar em telas de celular e ser utilizáveis por teclado. | Layout responsivo, foco visível, `prefers-reduced-motion`. |
