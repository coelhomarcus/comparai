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

**Por que 5 s?** Medimos as APIs reais antes de escolher:

Tabela: Tempos observados nas APIs reais

| API real | Tempo observado |
|---|---|
| Pão de Açúcar | 0,2 – 0,3 s |
| Mateus | 0,2 – 0,5 s |
| Atacadão | 0,8 – 1,8 s |
| Carrefour | 0,9 – 2 s, com picos de ~6 s em termos que ele não tem em cache |

O timeout tem duas camadas:

1. **Serviço → API real: 4 s.** Acima disso o serviço desiste do site e responde com o snapshot local (`origem: snapshot`). Assim, mesmo no pico do Carrefour, o serviço responde algo em ~4 s.
2. **Backend → serviço: 5 s por tentativa.** Fica 1 s acima do timeout interno para que o serviço tenha tempo de responder com o snapshot antes de o backend desistir dele. Acima de 5 s o usuário já percebe a página "travada" (a orientação clássica de usabilidade é ~1 s para manter o fluxo de pensamento e ~10 s como limite da atenção); preferimos devolver o resultado parcial.

O timeout é **total por tentativa** (`asyncio.timeout`), não só por leitura de socket, então um serviço que pinga bytes devagar também é cortado. Há ainda um timeout curto de **conexão (1 s)**: serviço fora do ar recusa a conexão na hora, e um host inalcançável não segura a busca.

No exemplo do enunciado (A = 200 ms, B = 500 ms, C = 8 s, D não responde), a busca termina em ~5 s com A e B, e C e D aparecem como "não respondeu a tempo".

## 2. Indisponibilidade e resultado parcial (6.2 e 6.5)

O backend consulta os quatro serviços **em paralelo** (`asyncio.gather`). Cada chamada é isolada: exceções viram um `ResultadoServico` com `status` (`timeout`, `indisponivel`, `erro`, `circuito_aberto`), e nunca derrubam a busca. A resposta traz:

- `resumo.parcial = true` e quantos responderam;
- em `servicos[]`, o status, o tempo, o número de tentativas e a mensagem de erro de cada um;
- os produtos dos serviços que responderam.

O site do cliente mostra o aviso "Mostrando preços de 3 de 4 supermercados", explica em linguagem simples o motivo de cada falha ("O Carrefour está fora do ar") e mantém a lista de produtos. O painel de controle mostra o lado técnico da mesma busca: status, tempo e tentativas de cada serviço, com o traço do timeout.

**Degradação controlada em três níveis:**

1. no serviço: API real lenta ou fora → snapshot local (`origem: snapshot`);
2. no backend: serviço falhou → último resultado bom daquele serviço para o mesmo termo, se tiver menos de 10 min (`fallback.origem = cache_backend`). O status continua sendo de falha, e o site do cliente marca os produtos com "preço salvo" e a hora em que foram obtidos;
3. na busca: sem dados do serviço → resultado parcial com os demais.

## 3. Retry (6.3)

Tabela: Quando o backend repete uma chamada

| Situação | Repete? | Motivo |
|---|---|---|
| Conexão recusada / derrubada | Sim | falha típica de reinício rápido ou instabilidade passageira |
| HTTP 500, 502, 503, 504 | Sim | erro transitório do servidor |
| Timeout | **Não** | o serviço está lento; repetir dobraria a espera do usuário e a carga sobre um serviço já sobrecarregado |
| HTTP 4xx | Não | erro da requisição; repetir daria o mesmo resultado |
| Circuito aberto ou meio-aberto | Não | o disjuntor já decidiu; no meio-aberto existe só uma chamada de teste |

- **Quantas:** no máximo 3 tentativas (1 + 2 repetições).
- **Intervalo:** espera exponencial 0,2 s e 0,4 s (teto de 1 s), com jitter de ±25 % para que vários clientes não repitam no mesmo instante.
- **Sem tentativas infinitas:** além do limite de 3, nenhuma tentativa começa se ultrapassar o prazo total de 6 s do serviço.
- Cada tentativa e cada espera aparecem no registro (`tipo: chamada` com `tentativa`, `tipo: retry` com `espera_ms`).

No pior caso de serviço fora do ar, o retry custa ~0,6 s; a busca não espera por ele mais do que isso.

## 4. Circuit breaker (6.4)

Um disjuntor por serviço. Uma **busca** que termina em falha (depois das repetições) conta como uma falha.

```mermaid
%% Figura: Transições de estado do circuit breaker
stateDiagram-v2
    [*] --> Fechado
    Fechado --> Aberto: 3 falhas seguidas
    Aberto --> MeioAberto: 15 s depois
    MeioAberto --> Fechado: teste ok
    MeioAberto --> Aberto: teste falhou
```

- **Fechado:** chamadas passam; um sucesso zera o contador.
- **Aberto:** chamadas são recusadas na hora (`status: circuito_aberto`, 0 ms, nenhuma requisição chega ao serviço). O painel de controle mostra a luz vermelha piscando, a contagem para o próximo teste e quantas chamadas foram evitadas.
- **Meio-aberto:** depois de 15 s, a próxima busca vira a **chamada de teste** (uma só, sem retry). Outras buscas simultâneas continuam bloqueadas até o teste terminar. Teste ok → fechado; teste falhou → aberto por mais 15 s.

**Por que 3 falhas e 15 s?** Três buscas seguidas falhando (cada uma já com 3 tentativas) é um sinal forte de que não é uma falha passageira, e o custo de errar é baixo porque o teste acontece logo depois. 15 s é curto o bastante para a demonstração e para o usuário ver o mercado voltar rápido, e longo o bastante para não martelar um serviço que está reiniciando. Em produção usaríamos valores maiores (ex.: 5 falhas, 30–60 s).

Todas as transições viram eventos `tipo: circuito` com o motivo, e o estado aparece em `GET /api/admin/servicos` e no painel de controle. O botão "Fechar o disjuntor manualmente" chama `POST /api/admin/servicos/{id}/circuito/reset`, e "Normalizar tudo" chama `POST /api/admin/servicos/normalizar`.

## 5. Registro de falhas (6.6)

`backend/event_log.py` registra cada tentativa com:

Tabela: Campos do registro de falhas

| Exigência | Campo |
|---|---|
| serviço consultado | `servico` |
| data e horário | `data_hora` (ms) |
| tempo de resposta | `tempo_ms` |
| ocorrência de timeout | `resultado: "timeout"` |
| erros de comunicação | `resultado: "erro_conexao" / "erro_http" / "resposta_invalida"`, `http_status`, `erro` |
| tentativas de recuperação | `tentativa` (1, 2, 3), eventos `retry`, eventos `fallback`, chamadas de teste no meio-aberto |
| situação de disponibilidade | `disponivel`, `circuito`, eventos `circuito` |

Os eventos vão para a memória (registro de chamadas do painel e `GET /api/admin/eventos`), para `logs/eventos.jsonl` (análise) e para o terminal do backend.

## 6. Simulação de falhas (seção 7)

Cada serviço tem um `FaultInjector` (`services/core/faults.py`), controlado em tempo de execução por `PUT /admin/falhas` — pelo painel de controle (botões de cada caixa), pela API administrativa do backend (`PUT /api/admin/servicos/{id}/falhas`) ou pela linha de comando:

Tabela: Simulação de falhas em cada serviço

| Exigência | Como |
|---|---|
| Funcionamento normal | modo `normal` (botão "Normal") |
| Atraso artificial | `atraso_ms` (controle deslizante de 0 a 8 s) |
| Indisponibilidade temporária | modo `indisponivel` (503), `sem_resposta` (pendura a conexão) ou encerrar o processo (Ctrl+C no terminal do serviço) |
| Recuperação | modo `normal`, `duracao_s` (a falha some sozinha; opção "Voltar ao normal após 20 s"), ou subir o processo de novo |
| Falha recorrente aleatória | modo `intermitente` com `taxa_erro` |

Os mesmos modos podem ser ligados já na partida: `python -m services.mateus --modo indisponivel --atraso 2000`.
