# Resultados dos experimentos

Gerado por `python -m experiments`.

### Experimento 1 – Funcionamento normal

| Fase | Serviço | Tempo médio (ms) | Pior caso (ms) | Respondeu | Produtos por busca |
|---|---|---|---|---|---|
| API real | Atacadão | 1.055,2 | 3.170,5 | 10 de 10 | 9,9 |
| API real | Carrefour | 1.202,4 | 2.362,3 | 10 de 10 | 10,0 |
| API real | Mateus | 494,0 | 668,3 | 10 de 10 | 10,0 |
| API real | Pão de Açúcar | 105,1 | 238,8 | 10 de 10 | 9,5 |
| API real | **Busca completa** | 1.460,8 | 3.171,4 |  |  |
| Com cache | Atacadão | 2,7 | 4,4 | 10 de 10 | 9,9 |
| Com cache | Carrefour | 2,5 | 3,8 | 10 de 10 | 10,0 |
| Com cache | Mateus | 2,8 | 4,4 | 10 de 10 | 10,0 |
| Com cache | Pão de Açúcar | 2,7 | 4,3 | 10 de 10 | 9,5 |
| Com cache | **Busca completa** | 4,0 | 6,3 |  |  |

![Experimento 1](figuras/fig-exp1-normal.png)

Detalhe:

![Experimento 1, detalhe](figuras/fig-exp1-detalhe.png)

### Experimento 2 – Latência da rede

| Atraso (ms) | Só o Carrefour atrasa: tempo da busca (ms) | Tempo dos outros 3 (ms) | Carrefour cortado pelo timeout | Mercados na resposta | Os 4 atrasam: tempo da busca (ms) |
|---|---|---|---|---|---|
| 0 | 2,7 | 1,8 | 0 de 3 | 4 | 4,3 |
| 250 | 259,1 | 3,5 | 0 de 3 | 4 | 261,5 |
| 500 | 508,4 | 3,9 | 0 de 3 | 4 | 513,2 |
| 1000 | 1.009,5 | 4,1 | 0 de 3 | 4 | 1.012,1 |
| 2000 | 2.009,3 | 4,3 | 0 de 3 | 4 | 2.012,6 |
| 3000 | 3.009,7 | 4,4 | 0 de 3 | 4 | – |
| 4000 | 4.007,9 | 3,8 | 0 de 3 | 4 | – |
| 4500 | 4.510,3 | 4,6 | 0 de 3 | 4 | – |
| 6000 | 5.005,8 | 5,1 | 3 de 3 | 3 | – |
| 8000 | 5.006,1 | 5,8 | 3 de 3 | 3 | – |

![Experimento 2](figuras/fig-exp2-latencia.png)

Detalhe:

![Experimento 2, detalhe](figuras/fig-exp2-detalhe.png)

### Experimento 3 – Serviço indisponível

| Fase | Tempo médio da busca (ms) | Pão de Açúcar (8 buscas) | Outros 3 responderam | Produtos por busca | Buscas com preço salvo | Falhas registradas |
|---|---|---|---|---|---|---|
| Normal | 2,6 | respondeu em 8 | 24 de 24 | 39,2 | 0 | 0 |
| Processo encerrado | 231,8 | indisponível em 3; bloqueado pelo circuito em 5 | 24 de 24 | 29,9 | 0 | 14 |
| Encerrado, com preço salvo | 219,2 | indisponível em 3; bloqueado pelo circuito em 5 | 24 de 24 | 39,2 | 8 | 14 |
| Respondendo HTTP 503 | 226,7 | indisponível em 3; bloqueado pelo circuito em 5 | 24 de 24 | 29,9 | 0 | 14 |

![Experimento 3](figuras/fig-exp3-indisponivel.png)

Detalhe:

![Experimento 3, detalhe](figuras/fig-exp3-detalhe.png)

### Experimento 4 – Falhas recorrentes e Circuit Breaker

| Tempo (s) | O que aconteceu com o Mateus | Tentativas | Duração da chamada (ms) | Chamadas ao Mateus até aqui |
|---|---|---|---|---|
| 0,0 | responde normalmente | 1 | 4 | 1 |
| 5,6 | primeira falha (retry tenta 3 vezes) | 3 | 621 | 8 |
| 7,7 | nova falha: circuito abre | 3 | 658 | 14 |
| 8,0 | buscas seguintes nem chamam o serviço | 0 | 0 | 14 |
| 23,0 | teste falhou: circuito continua aberto | 1 | 9 | 15 |
| 24,0 | buscas seguintes nem chamam o serviço | 0 | 0 | 15 |
| 39,0 | teste passou: circuito fecha | 1 | 8 | 16 |

![Experimento 4](figuras/fig-exp4-circuit-breaker.png)

Detalhe:

![Experimento 4, detalhe](figuras/fig-exp4-detalhe.png)

### Experimento 5 – Múltiplas requisições simultâneas

| Cenário | Usuários simultâneos | Buscas | Metade das buscas abaixo de (ms) | 95 % das buscas abaixo de (ms) | Buscas por segundo | Erros |
|---|---|---|---|---|---|---|
| Normal | 1 | 4 | 4,7 | 23,9 | 93,0 | 0 |
| Normal | 5 | 20 | 28,7 | 40,7 | 143,9 | 0 |
| Normal | 10 | 40 | 59,9 | 106,3 | 137,5 | 0 |
| Normal | 25 | 100 | 149,3 | 426,3 | 99,9 | 0 |
| Normal | 50 | 200 | 181,8 | 723,7 | 154,0 | 0 |
| Normal | 100 | 400 | 1.368,1 | 3.088,2 | 60,1 | 0 |
| Atacadão +1 s | 1 | 4 | 1.026,0 | 1.041,0 | 1,0 | 0 |
| Atacadão +1 s | 5 | 20 | 1.019,9 | 1.052,2 | 4,8 | 0 |
| Atacadão +1 s | 10 | 40 | 1.025,6 | 1.085,9 | 9,5 | 0 |
| Atacadão +1 s | 25 | 100 | 1.016,4 | 1.235,9 | 22,5 | 0 |
| Atacadão +1 s | 50 | 200 | 1.090,4 | 1.385,6 | 41,6 | 0 |
| Atacadão +1 s | 100 | 400 | 1.111,8 | 3.529,6 | 43,3 | 0 |

![Experimento 5](figuras/fig-exp5-concorrencia.png)

Detalhe:

![Experimento 5, detalhe](figuras/fig-exp5-detalhe.png)

### Experimento 6 – Recuperação do serviço

| Medida | Valor |
|---|---|
| Processo encerrado em | 5 s |
| Primeira falha detectada em | 5,6 s |
| Circuito aberto em | 7,5 s |
| Processo reiniciado em | 20 s |
| Primeira resposta com sucesso após o restart | 23,8 s |
| Tempo entre restart e recuperação | 3,8 s |
| Buscas sem o Atacadão | 18 de 45 |
| Buscas em que os outros 3 responderam | 45 de 45 |

| Tempo (s) | O que aconteceu com o Atacadão | Tentativas | Duração da chamada (ms) |
|---|---|---|---|
| 0,0 | responde normalmente | 1 | 4 |
| 5,6 | primeira falha (retry tenta 3 vezes) | 3 | 590 |
| 7,5 | nova falha: circuito abre | 3 | 496 |
| 8,0 | buscas seguintes nem chamam o serviço | 0 | 0 |
| 23,8 | teste passou: circuito fecha | 1 | 819 |

![Experimento 6](figuras/fig-exp6-recuperacao.png)

Detalhe:

![Experimento 6, detalhe](figuras/fig-exp6-detalhe.png)
