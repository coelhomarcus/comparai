# Checklist: enunciado × projeto

Cada exigência do [enunciado do Trabalho 2](trabalho2.md), se está feita, como fizemos e onde está. Mantenha esta tabela em dia sempre que o projeto mudar.

**Legenda:** ✅ feito · ⚠️ feito em parte ou depende de algo fora do repositório · ⏳ acontece no dia da apresentação · ❌ falta

## Resumo

| Seção | Situação |
|---|---|
| 4. Arquitetura (frontend, backend, serviços) | ✅ |
| 5. Protocolo (REST/JSON) | ✅ |
| 6. Tolerância a falhas | ✅ |
| 7. Simulação de falhas | ✅ |
| 8. Requisitos | ✅ |
| 9. Experimentos e resultados | ✅ |
| 10. Modelagem e documentação | ✅ |
| 11. Entregáveis | ✅ slides em PowerPoint editável · documentação e relatório também em PDF (ABNT) |
| 12. Apresentação | ✅ roteiro pronto e partes divididas · ⏳ demonstração no dia |

---

## 3. Proposta do sistema

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Manter o tema do Trabalho 1 | ✅ | Comparador de preços de supermercados, agora com dados das APIs reais | [README](../../README.md) |
| Interface Web com as operações principais | ✅ | Busca de produto e comparação de preços (melhor oferta, ordenação, preço por kg/L) | [frontend/cliente/](../../frontend/cliente/) |
| Serviços continuam existindo, acessados por APIs | ✅ | Os 4 mercados viraram serviços HTTP | [services/](../../services/) |

## 4. Arquitetura da aplicação

### 4.1 Frontend

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Realizar consultas | ✅ | Campo de busca chama `GET /api/busca` com `fetch` | [cliente/js/main.js](../../frontend/cliente/js/main.js), [cliente/js/api.js](../../frontend/cliente/js/api.js) |
| Apresentar os resultados do backend | ✅ | Melhor oferta, vitrine de produtos, ordenação e filtro por mercado | `desenharMelhor()`, `desenharProdutos()` em [cliente/js/resultados.js](../../frontend/cliente/js/resultados.js) |
| Exibir mensagens de erro e indisponibilidade | ✅ | Aviso com o motivo de cada falha em linguagem simples ("está fora do ar", "demorou demais para responder") e erro geral se o backend cair | `desenharAviso()`, `mostrarErro()` em [resultados.js](../../frontend/cliente/js/resultados.js) |
| Informar quando um serviço não respondeu | ✅ | A aba do mercado fica marcada como "não respondeu" | `desenharAbas()` em [resultados.js](../../frontend/cliente/js/resultados.js) |
| Resultados parciais | ✅ | "Mostrando preços de 3 de 4 supermercados", com a lista dos outros mantida e o selo "preço salvo" quando vem do fallback | `desenharAviso()`, `cartao()` em [resultados.js](../../frontend/cliente/js/resultados.js) |
| (extra) Painel de controle separado | ✅ | Segundo site (:8081) com estado dos serviços, falhas, circuito e registro de chamadas | [frontend/painel/](../../frontend/painel/) |

### 4.2 Backend

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Receber as requisições | ✅ | FastAPI na porta 8000, `GET /api/busca` | [backend/api/busca.py](../../backend/api/busca.py), [backend/app.py](../../backend/app.py) |
| Consultar os serviços independentes | ✅ | Os 4 em paralelo com `asyncio.gather`, via `httpx` | `Aggregator.buscar()` em [backend/aggregator.py](../../backend/aggregator.py) |
| Gerenciar a comunicação | ✅ | Um `ServiceClient` por serviço, com pool de conexões, timeout, retry e circuit breaker | [backend/service_client.py](../../backend/service_client.py) |
| Consolidar os resultados | ✅ | Junta, ordena (preço, preço por kg/L, mercado, nome) e aponta a melhor oferta | [backend/consolidation.py](../../backend/consolidation.py) |
| Tratar erros e timeouts | ✅ | Cada falha vira um `ResultadoServico` com status (`timeout`, `indisponivel`, `erro`, `circuito_aberto`) e não derruba a busca | [service_client.py](../../backend/service_client.py) |
| Estratégias de recuperação | ✅ | Retry, circuit breaker e fallback para o último resultado bom | [backend/resilience/](../../backend/resilience/), [aggregator.py](../../backend/aggregator.py) |
| Retornar os resultados ao frontend | ✅ | JSON com `produtos`, `servicos[]` e `resumo` (inclui `parcial`) | [tecnica/api.md §2](../tecnica/api.md) |

### 4.3 Serviços distribuídos

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Pelo menos 4 serviços | ✅ | Atacadão (5001), Carrefour (5002), Mateus (5003) e Pão de Açúcar (5004) | [services/](../../services/) |
| Executar independentemente | ✅ | Um processo por serviço (`python -m services.<mercado>`), que pode subir e cair sozinho | [services/core/runner.py](../../services/core/runner.py), [start.py](../../start.py) |
| Interface de comunicação | ✅ | API REST com contrato OpenAPI em `/docs` | [services/core/app.py](../../services/core/app.py) |
| Receber requisições do backend | ✅ | `GET /api/produtos?nome=` | `produtos()` em [core/app.py](../../services/core/app.py) |
| Respostas estruturadas | ✅ | Modelos pydantic com `servico`, `status`, `produtos[]` e `preco` | [services/core/models.py](../../services/core/models.py) |
| Configurar atraso artificial | ✅ | `atraso_ms` via `PUT /admin/falhas`, pelo painel ou por `--atraso` | [services/core/faults.py](../../services/core/faults.py) |
| Simular indisponibilidade | ✅ | Modos `indisponivel` (503) e `sem_resposta`, ou encerrar o processo | [faults.py](../../services/core/faults.py) |

## 5. Protocolo de comunicação

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Escolher REST/JSON ou SOAP/XML | ✅ | Alternativa A: REST com JSON em todas as ligações | [tecnica/api.md](../tecnica/api.md) |
| `GET /api/produtos?nome=arroz` no formato do exemplo | ✅ | Mesmo endpoint, resposta com `servico`, `produtos[].preco` e `status` | [tecnica/api.md §1](../tecnica/api.md) |
| Documentar a escolha do protocolo | ✅ | Justificativa no início do api.md e no relatório | [tecnica/api.md](../tecnica/api.md), [relatório §3](../relatorio/relatorio.md) |
| Comunicação efetiva entre componentes independentes | ✅ | Frontend → backend → serviços por HTTP entre processos diferentes, testado em integração | [tests/test_integracao.py](../../tests/test_integracao.py) |

## 6. Tolerância a falhas e disponibilidade

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| **6.1** Timeout por serviço | ✅ | 5 s por tentativa, 1 s para conectar e 6 s no total por serviço | `SERVICE_TIMEOUT_S`, `SERVICE_DEADLINE_S` em [common/settings.py](../../common/settings.py), [service_client.py](../../backend/service_client.py) |
| **6.1** Definir e justificar o tempo | ✅ | Medimos as APIs reais (0,2 a 2 s, picos de 6 s); serviço → site real 4 s e backend → serviço 5 s | [tecnica/tolerancia-a-falhas.md §1](../tecnica/tolerancia-a-falhas.md) |
| **6.2** Identificar serviço fora do ar | ✅ | Conexão recusada, 503 e timeout viram status próprios | [service_client.py](../../backend/service_client.py) |
| **6.2** Os outros continuam sendo consultados | ✅ | Chamadas paralelas e isoladas | [aggregator.py](../../backend/aggregator.py) |
| **6.2** Frontend informa a falha do fornecedor | ✅ | Ver 4.1 | [resultados.js](../../frontend/cliente/js/resultados.js) |
| **6.3** Retry em falha temporária | ✅ | Repete em conexão recusada e HTTP 500/502/503/504; não repete timeout, 4xx nem circuito aberto | `RetryPolicy.deve_repetir()` em [resilience/retry.py](../../backend/resilience/retry.py) |
| **6.3** Quantas tentativas e intervalo | ✅ | No máximo 3 tentativas, espera exponencial de 0,2 s e 0,4 s (teto de 1 s) com jitter | `RETRY_*` em [settings.py](../../common/settings.py), [tolerancia-a-falhas.md §3](../tecnica/tolerancia-a-falhas.md) |
| **6.3** Sem tentativas infinitas | ✅ | Limite de 3 tentativas e prazo total de 6 s | [service_client.py](../../backend/service_client.py) |
| **6.4** Circuit breaker | ✅ | Abre após 3 falhas seguidas e bloqueia as chamadas na hora | [resilience/circuit_breaker.py](../../backend/resilience/circuit_breaker.py) |
| **6.4** Nova tentativa após o intervalo | ✅ | Depois de 15 s fica meio-aberto e faz uma chamada de teste: se ela passa, fecha; se falha, reabre | `CB_*` em [settings.py](../../common/settings.py), [tolerancia-a-falhas.md §4](../tecnica/tolerancia-a-falhas.md) |
| **6.4** Demonstrar na apresentação | ✅ roteiro · ⏳ | Passo 5 do roteiro; a luz do circuito e a contagem aparecem no painel | [apresentacao/roteiro.md §5](../apresentacao/roteiro.md) |
| **6.5** Resultados parciais | ✅ | `resumo.parcial` e a indicação de quem não respondeu | [aggregator.py](../../backend/aggregator.py), [resultados.js](../../frontend/cliente/js/resultados.js) |
| **6.5** Degradação controlada | ✅ | Três níveis: snapshot no serviço, último resultado bom no backend e resultado parcial na busca | [tolerancia-a-falhas.md §2](../tecnica/tolerancia-a-falhas.md) |
| **6.6** Registro: serviço, data/hora, tempo de resposta | ✅ | Campos `servico`, `data_hora` e `tempo_ms` | [backend/event_log.py](../../backend/event_log.py) |
| **6.6** Registro: timeout e erros de comunicação | ✅ | `resultado` (`timeout`, `erro_conexao`, `erro_http`, `resposta_invalida`), `http_status` e `erro` | [event_log.py](../../backend/event_log.py), `_registrar()` em [service_client.py](../../backend/service_client.py) |
| **6.6** Registro: tentativas de recuperação e disponibilidade | ✅ | `tentativa`, eventos `retry`, `fallback` e `circuito`, além de `disponivel` e `circuito` | [tolerancia-a-falhas.md §5](../tecnica/tolerancia-a-falhas.md) |
| **6.6** Registros permitem analisar os experimentos | ✅ | Memória (painel e `GET /api/admin/eventos`) e arquivo `logs/eventos.jsonl` | [event_log.py](../../backend/event_log.py), [backend/api/eventos.py](../../backend/api/eventos.py) |

## 7. Simulação de falhas

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Funcionamento normal | ✅ | Modo `normal` (botão "Normal" e "Normalizar tudo") | [services/core/faults.py](../../services/core/faults.py) |
| Atraso artificial | ✅ | `atraso_ms`, controle deslizante de 0 a 8 s no painel | [faults.py](../../services/core/faults.py), [painel/js/caixas.js](../../frontend/painel/js/caixas.js) |
| Indisponibilidade temporária | ✅ | `indisponivel` (503), `sem_resposta`, `intermitente` (`taxa_erro`) ou encerrar o processo | [faults.py](../../services/core/faults.py) |
| Recuperação após indisponibilidade | ✅ | Voltar ao `normal`, `duracao_s` (volta sozinho) ou subir o processo de novo | [faults.py](../../services/core/faults.py) |
| Ativar e desativar durante os testes | ✅ | `PUT`/`DELETE /admin/falhas` no serviço, proxy `/api/admin/servicos/{id}/falhas` no backend, botões do painel e flags `--modo`/`--atraso` | [tecnica/api.md](../tecnica/api.md), [tolerancia-a-falhas.md §6](../tecnica/tolerancia-a-falhas.md) |

## 8. Requisitos

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Pelo menos 10 requisitos funcionais | ✅ | 14 RF, cada um com onde é atendido | [tecnica/requisitos.md](../tecnica/requisitos.md) |
| Pelo menos 6 requisitos não funcionais | ✅ | 10 RNF, cada um com como é atendido | [tecnica/requisitos.md](../tecnica/requisitos.md) |

## 9. Experimentos obrigatórios

Todos rodam com `python -m experiments`, que sobe o sistema, executa e grava CSV, gráficos e tabelas.

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Exp. 1: Funcionamento normal | ✅ | Tempo total, tempo por serviço e quantidade de produtos, ao vivo e em cache | [experiments/exp1_normal.py](../../experiments/exp1_normal.py), [dados/exp1-normal.csv](../relatorio/dados/exp1-normal.csv) |
| Exp. 2: Latência da rede | ✅ | Atraso de 0 a 6 s em um serviço e em todos | [exp2_latencia.py](../../experiments/exp2_latencia.py), [dados/exp2-latencia.csv](../relatorio/dados/exp2-latencia.csv) |
| Exp. 3: Serviço indisponível | ✅ | Processo derrubado e HTTP 503, com e sem fallback; confere parcial e registro | [exp3_indisponivel.py](../../experiments/exp3_indisponivel.py), [dados/exp3-indisponivel.csv](../relatorio/dados/exp3-indisponivel.csv) |
| Exp. 4: Falhas recorrentes e circuit breaker | ✅ | Linha do tempo de 45 s: abre, bloqueia, testa e fecha | [exp4_circuit_breaker.py](../../experiments/exp4_circuit_breaker.py), [dados/exp4-circuit-breaker.csv](../relatorio/dados/exp4-circuit-breaker.csv) |
| Exp. 5: Requisições simultâneas | ✅ | N sessões HTTP independentes; mediana, p95 e vazão, com e sem serviço lento | [exp5_concorrencia.py](../../experiments/exp5_concorrencia.py), [dados/exp5-concorrencia.csv](../relatorio/dados/exp5-concorrencia.csv) |
| Exp. 6: Recuperação do serviço | ✅ | Processo derrubado e reiniciado com o backend no ar; mede detecção e retorno | [exp6_recuperacao.py](../../experiments/exp6_recuperacao.py), [dados/exp6-recuperacao.csv](../relatorio/dados/exp6-recuperacao.csv) |

### 9.1 Resultados esperados

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Tabelas com os resultados | ✅ | Uma ou mais tabelas por experimento | [relatório §6](../relatorio/relatorio.md), [resultados-experimentos.md](../relatorio/resultados-experimentos.md) |
| Pelo menos 3 gráficos | ✅ | 6 gráficos simples, um por experimento (título com a conclusão, comparação com a referência: sem o mecanismo ou a meta), gerados por `experiments/graficos.py`; mais 6 gráficos detalhados no apêndice do relatório | [relatorio/figuras/](../relatorio/figuras/) |
| Comparação dos tempos de resposta | ✅ | Paralelo × soma sequencial, ao vivo × cache, efeito do atraso e do timeout | [relatório §6](../relatorio/relatorio.md) (exp. 1, 2 e 5) |
| Análise das situações de falha | ✅ | Exp. 3, 4 e 6 analisados | [relatório §6](../relatorio/relatorio.md) |
| Discussão dos mecanismos de recuperação | ✅ | Seção própria | [relatório §7](../relatorio/relatorio.md) |
| Conclusões sobre tolerância a falhas | ✅ | Seção própria | [relatório §8](../relatorio/relatorio.md) |

## 10. Modelagem e documentação

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| Diagrama de casos de uso atualizado | ✅ | UML (PlantUML): atores Cliente, Responsável pelos testes e APIs dos supermercados; `<<include>>` e `<<extend>>` | [tecnica/arquitetura.md](../tecnica/arquitetura.md), [diagramas/casos-de-uso.puml](../diagramas/casos-de-uso.puml) |
| Diagrama de arquitetura distribuída | ✅ | Componentes e implantação (PlantUML): navegador, backend e seus componentes, 4 serviços e as APIs reais; mais o diagrama de atividades do fluxo dentro de um serviço | [tecnica/arquitetura.md](../tecnica/arquitetura.md), [diagramas/arquitetura.puml](../diagramas/arquitetura.puml), [diagramas/fluxo-servico.puml](../diagramas/fluxo-servico.puml) |
| Diagrama de sequência de uma operação principal | ✅ | "Buscar produto" com o Carrefour fora do ar: consulta paralela (`par`), retry e circuit breaker (PlantUML) | [tecnica/arquitetura.md](../tecnica/arquitetura.md), [diagramas/sequencia-busca.puml](../diagramas/sequencia-busca.puml) |
| Descrição dos endpoints REST | ✅ | Serviços, API do cliente e API administrativa | [tecnica/api.md](../tecnica/api.md) |
| Formatos de mensagens | ✅ | Exemplos de requisição e resposta, incluindo os erros | [tecnica/api.md](../tecnica/api.md) |
| Mecanismos de tolerância a falhas | ✅ | Timeout, retry, circuit breaker, fallback, registro e simulação | [tecnica/tolerancia-a-falhas.md](../tecnica/tolerancia-a-falhas.md) |
| Diagrama do circuit breaker | ✅ | Máquina de estados UML: fechado, aberto e meio-aberto, com as transições (PlantUML) | [tolerancia-a-falhas.md §4](../tecnica/tolerancia-a-falhas.md), [diagramas/circuit-breaker.puml](../diagramas/circuit-breaker.puml) |

> Os diagramas são PlantUML em [docs/diagramas/](../diagramas/), desenhados em SVG: aparecem no GitHub e nos PDFs ([entregaveis/documentacao-tecnica.pdf](../entregaveis/documentacao-tecnica.pdf)) como figuras numeradas.

## 11. Entregáveis

| Exigência | Status | Como fizemos | Onde |
|---|---|---|---|
| 1. Aplicação Web funcional | ✅ | `start.py` sobe os 4 serviços, o backend, o site e o painel; também há deploy com Docker | [start.py](../../start.py), [tecnica/deploy.md](../tecnica/deploy.md) |
| 2. Código-fonte com instruções de instalação e execução | ✅ | Código organizado por componente; instalação e execução no README | [README](../../README.md), [arquitetura.md, organização do código](../tecnica/arquitetura.md) |
| 3. Documentação técnica | ✅ | Arquitetura, requisitos, protocolo, recuperação e modelagem; também em PDF no formato ABNT, com capa, sumário e diagramas | [docs/tecnica/](../tecnica/), [entregaveis/documentacao-tecnica.pdf](../entregaveis/documentacao-tecnica.pdf) |
| 4. Relatório experimental | ✅ | Experimentos, tabelas, gráficos e análise; também em PDF no formato ABNT | [relatorio/relatorio.md](../relatorio/relatorio.md), [entregaveis/relatorio-experimental.pdf](../entregaveis/relatorio-experimental.pdf) |
| 5. Apresentação e demonstração prática | ✅ · ⏳ | Slides editáveis (18, no estilo do template, com os mesmos 6 gráficos simples dos experimentos, editáveis e notas do apresentador) e roteiro da demonstração; a demonstração acontece no dia | [entregaveis/apresentacao.pptx](../entregaveis/apresentacao.pptx), [apresentacao.pdf](../entregaveis/apresentacao.pdf), [roteiro.md](../apresentacao/roteiro.md) |

## 12. Apresentação

| Item obrigatório | Status | Como vamos mostrar | Onde no roteiro |
|---|---|---|---|
| Todos os integrantes participam | ✅ dividido · ⏳ | Cada um tem sua parte: Vitória (introdução, slides 1 a 3), Igor (arquitetura e tolerância a falhas, 4 a 8), Lucas (experimentos 1 a 3, 9 a 12), Luis (experimentos 4 a 6, 13 a 15) e Marcus (demonstração ao vivo e conclusão, slides 16 a 18 e roteiro §1 a §7) | [roteiro, divisão da apresentação](../apresentacao/roteiro.md#divisão-da-apresentação) |
| 5. Interface Web em funcionamento | ✅ | Site do cliente e painel lado a lado | [roteiro §1](../apresentacao/roteiro.md) |
| 6. Comunicação frontend ↔ backend | ✅ | `/api/busca` e `/docs` do backend | [roteiro §1](../apresentacao/roteiro.md) |
| 7. Comunicação backend ↔ serviços | ✅ | Caixas do painel (um processo por serviço) e "Try it out" no `/docs` do serviço (`:5003/docs`); `lsof` nas portas como extra opcional | [roteiro §1](../apresentacao/roteiro.md) |
| 8. Consulta com todos os serviços | ✅ | Busca "arroz 5kg", 4 luzes verdes | [roteiro §2](../apresentacao/roteiro.md) |
| 9. Latência artificial | ✅ | Atraso de 2 s e de 7 s no Carrefour (com timeout) | [roteiro §3](../apresentacao/roteiro.md) |
| 10. Interrupção de um serviço | ✅ | Pão de Açúcar em **Fora do ar** no painel (HTTP 503); encerrar o processo com `pkill` fica como extra opcional | [roteiro §4](../apresentacao/roteiro.md) |
| 11. Resultados parciais | ✅ | "3 de 4 supermercados" e selo "preço salvo" | [roteiro §4](../apresentacao/roteiro.md) |
| 12. Circuit breaker | ✅ | Abre, bloqueia, meio-aberto e reabre | [roteiro §5](../apresentacao/roteiro.md) |
| 13. Recuperação de um serviço | ✅ | Pão de Açúcar volta para **Normal** no painel e o circuito fecha no teste, sem reiniciar o backend; também a volta automática após 20 s | [roteiro §6](../apresentacao/roteiro.md) |

## O que falta

Só a apresentação em si, no dia: cada integrante ensaia a sua parte ([roteiro, divisão da apresentação](../apresentacao/roteiro.md#divisão-da-apresentação)).
