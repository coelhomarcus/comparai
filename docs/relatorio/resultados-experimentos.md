# Resultados dos experimentos

Gerado por `python -m experiments`.

### Experimento 1 – Funcionamento normal

| Fase | Serviço | Tempo médio (ms) | Máximo (ms) | Sucesso | Produtos (média) |
|---|---|---|---|---|---|
| ao_vivo | Atacadão | 835,3 | 1.749,1 | 10/10 | 9,6 |
| ao_vivo | Carrefour | 795,0 | 1.207,7 | 10/10 | 10,0 |
| ao_vivo | Mateus | 68,5 | 173,3 | 10/10 | 10,0 |
| ao_vivo | Pão de Açúcar | 128,9 | 287,0 | 10/10 | 9,5 |
| ao_vivo | **Total da busca** | 983,1 | 1.749,7 |  |  |
| cache | Atacadão | 2,8 | 4,5 | 10/10 | 9,6 |
| cache | Carrefour | 2,8 | 4,5 | 10/10 | 10,0 |
| cache | Mateus | 2,9 | 5,2 | 10/10 | 10,0 |
| cache | Pão de Açúcar | 2,9 | 5,1 | 10/10 | 9,5 |
| cache | **Total da busca** | 4,3 | 7,0 |  |  |

![Experimento 1](figuras/fig-exp1-normal.png)

### Experimento 2 – Latência da rede

| Cenário | Atraso (ms) | Busca total (ms) | Carrefour (ms) | Demais (ms) | Timeouts Carrefour | Serviços que responderam |
|---|---|---|---|---|---|---|
| Todos os 4 | 0 | 4,0 | 2,6 | – | 0/3 | 4,0 |
| Todos os 4 | 250 | 263,0 | 259,6 | – | 0/3 | 4,0 |
| Todos os 4 | 500 | 513,3 | 509,9 | – | 0/3 | 4,0 |
| Todos os 4 | 1000 | 1.013,2 | 1.010,7 | – | 0/3 | 4,0 |
| Todos os 4 | 2000 | 2.011,7 | 2.008,8 | – | 0/3 | 4,0 |
| Só Carrefour | 0 | 2,8 | 1,8 | 1,9 | 0/3 | 4,0 |
| Só Carrefour | 250 | 259,4 | 257,9 | 3,9 | 0/3 | 4,0 |
| Só Carrefour | 500 | 509,9 | 507,9 | 4,5 | 0/3 | 4,0 |
| Só Carrefour | 1000 | 1.010,8 | 1.008,6 | 4,2 | 0/3 | 4,0 |
| Só Carrefour | 2000 | 2.010,8 | 2.008,9 | 4,3 | 0/3 | 4,0 |
| Só Carrefour | 3000 | 3.008,6 | 3.006,9 | 4,2 | 0/3 | 4,0 |
| Só Carrefour | 4000 | 4.009,6 | 4.007,9 | 4,3 | 0/3 | 4,0 |
| Só Carrefour | 4500 | 4.510,6 | 4.508,8 | 3,9 | 0/3 | 4,0 |
| Só Carrefour | 6000 | 5.009,3 | 5.007,5 | 5,5 | 3/3 | 3,0 |
| Só Carrefour | 8000 | 5.006,7 | 5.005,1 | 7,0 | 3/3 | 3,0 |

![Experimento 2](figuras/fig-exp2-latencia.png)

### Experimento 3 – Serviço indisponível

| Fase | Buscas | Tempo médio (ms) | Status do Pão de Açúcar | Demais serviços ok | Produtos por busca | Buscas com fallback | Falhas registradas no log |
|---|---|---|---|---|---|---|---|
| normal | 8 | 2,8 | sucesso (8) | 24/24 | 38,9 | 0 | 0 |
| processo_derrubado | 8 | 251,8 | indisponivel (3), circuito_aberto (5) | 24/24 | 29,5 | 0 | 14 |
| com_fallback | 8 | 226,7 | indisponivel (3), circuito_aberto (5) | 24/24 | 38,9 | 8 | 14 |
| http_503 | 8 | 239,3 | indisponivel (3), circuito_aberto (5) | 24/24 | 29,5 | 0 | 14 |

![Experimento 3](figuras/fig-exp3-indisponivel.png)

### Experimento 4 – Falhas recorrentes e Circuit Breaker

Mudanças de estado observadas (uma linha a cada mudança):

| t (s) | Status do Mateus | Circuito | Tentativas | Tempo (ms) | Req. que chegaram ao serviço |
|---|---|---|---|---|---|
| 0,0 | sucesso | fechado | 1 | 3 | 1 |
| 5,7 | indisponivel | fechado | 3 | 678 | 8 |
| 7,6 | indisponivel | aberto | 3 | 549 | 14 |
| 8,0 | circuito_aberto | aberto | 0 | 0 | 14 |
| 23,0 | indisponivel | aberto | 1 | 7 | 15 |
| 24,0 | circuito_aberto | aberto | 0 | 0 | 15 |
| 39,0 | sucesso | fechado | 1 | 9 | 16 |

![Experimento 4](figuras/fig-exp4-circuit-breaker.png)

### Experimento 5 – Múltiplas requisições simultâneas

| Cenário | Clientes | Buscas | Média (ms) | Mediana (ms) | p95 (ms) | Buscas/s | Com os 4 mercados | Erros |
|---|---|---|---|---|---|---|---|---|
| Normal | 1 | 4 | 10,1 | 4,7 | 26,7 | 83,3 | 4/4 | 0 |
| Normal | 5 | 20 | 26,4 | 26,5 | 45,1 | 155,0 | 20/20 | 0 |
| Normal | 10 | 40 | 60,3 | 60,9 | 95,3 | 136,1 | 40/40 | 0 |
| Normal | 25 | 100 | 182,2 | 153,8 | 434,7 | 107,6 | 100/100 | 0 |
| Normal | 50 | 200 | 295,1 | 170,5 | 838,0 | 138,7 | 200/200 | 0 |
| Normal | 100 | 400 | 1.040,2 | 938,3 | 2.702,7 | 80,3 | 400/400 | 0 |
| Atacadão +1 s | 1 | 4 | 1.031,9 | 1.026,6 | 1.054,7 | 1,0 | 4/4 | 0 |
| Atacadão +1 s | 5 | 20 | 1.025,0 | 1.020,3 | 1.050,5 | 4,8 | 20/20 | 0 |
| Atacadão +1 s | 10 | 40 | 1.034,4 | 1.020,9 | 1.087,5 | 9,5 | 40/40 | 0 |
| Atacadão +1 s | 25 | 100 | 1.073,6 | 1.045,4 | 1.213,8 | 22,7 | 100/100 | 0 |
| Atacadão +1 s | 50 | 200 | 1.165,4 | 1.089,8 | 1.584,6 | 39,9 | 200/200 | 0 |
| Atacadão +1 s | 100 | 400 | 2.063,8 | 1.591,8 | 4.553,5 | 45,5 | 400/400 | 0 |

![Experimento 5](figuras/fig-exp5-concorrencia.png)

### Experimento 6 – Recuperação do serviço

| Medida | Valor |
|---|---|
| Processo encerrado em | 5 s |
| Primeira falha detectada em | 5,7 s |
| Circuito aberto em | 7,7 s |
| Processo reiniciado em | 20 s |
| Primeira resposta com sucesso após o restart | 23,7 s |
| Tempo entre restart e recuperação | 3,7 s |
| Buscas sem o Atacadão | 18 de 45 |
| Buscas em que os outros 3 responderam | 45 de 45 |

Mudanças de estado:

| t (s) | Status do Atacadão | Circuito | Tentativas | Tempo (ms) | Req. que chegaram ao serviço |
|---|---|---|---|---|---|
| 0,0 | sucesso | fechado | 1 | 5 | 1 |
| 5,7 | indisponivel | fechado | 3 | 677 | 5 |
| 7,7 | indisponivel | aberto | 3 | 697 | 5 |
| 8,0 | circuito_aberto | aberto | 0 | 0 | 5 |
| 23,7 | sucesso | fechado | 1 | 693 | 6 |

![Experimento 6](figuras/fig-exp6-recuperacao.png)
