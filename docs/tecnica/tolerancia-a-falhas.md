# Mecanismos de tolerância a falhas

Todos os valores ficam em `common/settings.py` e podem ser trocados por variáveis de ambiente.

Tabela: Mecanismos de tolerância a falhas e seus valores

| Mecanismo | Onde | Valor |
|---|---|---|
| Timeout serviço → API real | `services/core/app.py` | 4 s |
| Timeout backend → serviço (por tentativa) | `backend/service_client.py` | 5 s (conexão: 1 s) |
| Prazo total por serviço (todas as tentativas) | `backend/service_client.py` | 6 s |
| Retry | `backend/resilience/retry.py` | até 3 tentativas, espera 0,2 s → 0,4 s (±25 %) |
| Circuit breaker | `backend/resilience/circuit_breaker.py` | abre com 3 falhas seguidas, testa após 15 s |
| Fallback do backend | `backend/aggregator.py` | último resultado bom, até 10 min |
| Cache da API real | `services/core/app.py` | 5 min |
| Snapshot local | `services/core/snapshot.py` | ~260 produtos por mercado |

## 1. Timeout (6.1)

Os valores vêm do tempo medido nas APIs reais:

Tabela: Tempos observados nas APIs reais

| API real | Tempo observado |
|---|---|
| Pão de Açúcar | 0,2 – 0,3 s |
| Mateus | 0,2 – 0,5 s |
| Atacadão | 0,8 – 1,8 s |
| Carrefour | 0,9 – 2 s, com picos de ~6 s |

- **Serviço → API real: 4 s.** Passado esse tempo, o serviço responde com o snapshot local.
- **Backend → serviço: 5 s por tentativa** (1 s para conectar). Fica 1 s acima do anterior, para o serviço ainda conseguir responder com o snapshot. Esperar mais deixaria a página parada; é melhor mostrar o resultado parcial.

O timeout vale para a tentativa inteira (`asyncio.timeout`), então um serviço que envia dados devagar também é cortado. No exemplo do enunciado (A = 200 ms, B = 500 ms, C = 8 s, D não responde), a busca termina em ~5 s com A e B.

## 2. Indisponibilidade e resultado parcial (6.2 e 6.5)

O backend consulta os quatro serviços em paralelo (`asyncio.gather`), e a falha de um não afeta os outros. A resposta traz `resumo.parcial = true`, o status de cada serviço (`timeout`, `indisponivel`, `erro`, `circuito_aberto`) e os produtos de quem respondeu. O site mostra "Mostrando preços de 3 de 4 supermercados" e o motivo da falha.

A degradação acontece em três níveis:

1. no serviço: API real lenta ou fora → snapshot local;
2. no backend: serviço falhou → último resultado bom dele para o mesmo termo, se tiver até 10 min (marcado como "preço salvo" no site);
3. na busca: sem dados do serviço → resultado parcial com os demais.

## 3. Retry (6.3)

Tabela: Quando o backend repete uma chamada

| Situação | Repete? | Motivo |
|---|---|---|
| Conexão recusada ou derrubada | Sim | falha passageira, como um reinício |
| HTTP 500, 502, 503, 504 | Sim | erro transitório do servidor |
| Timeout | Não | o serviço está lento; repetir dobraria a espera |
| HTTP 4xx | Não | o erro se repetiria |
| Circuito aberto ou meio-aberto | Não | o disjuntor já decidiu |

- **Tentativas:** no máximo 3 (1 + 2 repetições).
- **Intervalo:** 0,2 s e depois 0,4 s, com variação aleatória de ±25 % para os clientes não repetirem juntos.
- **Limite:** nenhuma tentativa começa depois do prazo total de 6 s; não há tentativas infinitas.

Com o serviço fora do ar, o retry acrescenta ~0,6 s à busca.

## 4. Circuit breaker (6.4)

Há um disjuntor por serviço. Cada busca que falha, já depois das repetições, conta uma falha.

![Estados do circuit breaker](../diagramas/circuit-breaker.svg)

- **Fechado:** as chamadas passam; um sucesso zera a contagem.
- **Aberto:** as chamadas são recusadas na hora, sem tocar a rede (`status: circuito_aberto`).
- **Meio-aberto:** depois de 15 s, uma única chamada de teste. Se der certo, fecha; se falhar, abre por mais 15 s.

**Por que 3 falhas e 15 s?** Três buscas seguidas falhando, cada uma com 3 tentativas, indicam uma falha que não é passageira. 15 s é curto o bastante para o mercado voltar logo e longo o bastante para não sobrecarregar um serviço que está reiniciando.

O painel mostra o estado de cada circuito e permite fechá-lo manualmente.

## 5. Registro de falhas (6.6)

`backend/event_log.py` registra cada tentativa:

Tabela: Campos do registro de falhas

| Exigência | Campo |
|---|---|
| serviço consultado | `servico` |
| data e horário | `data_hora` |
| tempo de resposta | `tempo_ms` |
| ocorrência de timeout | `resultado: "timeout"` |
| erros de comunicação | `resultado` (`erro_conexao`, `erro_http`, `resposta_invalida`), `http_status`, `erro` |
| tentativas de recuperação | `tentativa`, eventos `retry`, `fallback` e chamadas de teste |
| situação de disponibilidade | `disponivel`, `circuito`, eventos `circuito` |

Os eventos ficam em memória (painel e `GET /api/admin/eventos`), em `logs/eventos.jsonl` e no terminal.

## 6. Simulação de falhas (seção 7)

Cada serviço tem um `FaultInjector` (`services/core/faults.py`), ligado e desligado em tempo de execução por `PUT /admin/falhas`: pelos botões do painel, pela API do backend ou na partida (`python -m services.mateus --modo indisponivel --atraso 2000`).

Tabela: Simulação de falhas em cada serviço

| Exigência | Como |
|---|---|
| Funcionamento normal | modo `normal` |
| Atraso artificial | `atraso_ms` (0 a 8 s no painel) |
| Indisponibilidade temporária | modo `indisponivel` (503), `sem_resposta` ou encerrar o processo |
| Recuperação | modo `normal`, `duracao_s` (a falha some sozinha) ou subir o processo de novo |
| Falha aleatória | modo `intermitente` com `taxa_erro` |
