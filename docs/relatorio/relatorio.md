# Comparaí: aplicação Web distribuída com integração de serviços e tolerância a falhas

**Universidade Federal do Sul e Sudeste do Pará – UNIFESSPA**
Faculdade de Sistemas de Informação – Sistemas Distribuídos – Trabalho 2 (2026)
Professor: Gleison de Oliveira Medeiros

Grupo: ______________________________________________

---

## 1. Introdução

No Trabalho 1 fizemos um comparador de preços com sockets TCP e cinco supermercados fictícios. Neste trabalho ele ganhou:

1. **interface Web**: um site para o cliente e um painel de controle;
2. **dados reais**: quatro serviços que consultam as APIs do Atacadão, Carrefour, Mateus e Pão de Açúcar, com toda a comunicação em **REST/JSON**;
3. **tolerância a falhas**: timeout, nova tentativa, circuit breaker, resultado parcial, fallback e registro de eventos.

Os detalhes de projeto estão na documentação técnica.

## 2. Arquitetura

![Arquitetura distribuída do Comparaí](../diagramas/arquitetura.svg)

São **sete processos independentes**: site do cliente, painel de controle, backend e um serviço por supermercado. Cada serviço expõe `GET /api/produtos?nome=arroz`, traduz a busca para a API real do seu supermercado e devolve os produtos num formato comum. Quando a API real falha ou demora mais de 4 s, ele usa um snapshot local (~260 produtos). Cada serviço também permite simular falhas (`PUT /admin/falhas`).

O backend consulta os quatro serviços **em paralelo**, isola a falha de cada um, ordena os produtos (por preço ou por preço por kg/L) e sempre devolve uma resposta, mesmo parcial.

## 3. Protocolo de comunicação

Usamos a **Alternativa A (REST com JSON)**: as APIs reais já são HTTP/JSON, o navegador lê JSON nativamente e o FastAPI publica o contrato em OpenAPI (`/docs`). Os códigos HTTP (503, 500, 502) indicam o tipo de falha ao retry. O frontend chama o backend pela rede (`fetch`), e o backend chama os serviços pela rede (`httpx`).

## 4. Mecanismos de tolerância a falhas

Tabela: Mecanismos de tolerância a falhas e seus parâmetros

| Mecanismo | Configuração | Justificativa |
|---|---|---|
| Timeout serviço → API real | 4 s | As APIs reais levam 0,2–2 s, com picos de ~6 s; depois de 4 s o serviço usa o snapshot. |
| Timeout backend → serviço | 5 s por tentativa | 1 s acima do anterior, para o serviço responder com o snapshot. |
| Prazo total por serviço | 6 s | Limita a soma das tentativas. |
| Retry | até 3 tentativas, espera 0,2 s e 0,4 s | Só para conexão recusada e HTTP 5xx; timeout não é repetido. |
| Circuit breaker | abre com 3 falhas seguidas; testa após 15 s | Para de chamar um serviço que está fora e testa sozinho a volta. |
| Fallback | último resultado bom, até 10 min | O usuário vê o preço salvo, marcado como tal. |
| Registro | toda tentativa, retry, mudança de circuito e fallback | Em memória (painel), `logs/eventos.jsonl` e terminal. |

## 5. Metodologia dos experimentos

- **Ambiente:** Apple M1 (8 núcleos, 8 GB), macOS 26.6, Python 3.12; todos os processos na mesma máquina (`127.0.0.1`).
- **Execução:** `python -m experiments` sobe os serviços e o backend, aplica as falhas pela API REST, encerra e reinicia processos e grava os dados em CSV (`docs/relatorio/dados/`), de onde saem as tabelas e os gráficos.
- **Dados:** APIs reais. Os experimentos 2 a 6 aquecem o cache antes de medir, para que só a latência artificial varie; o experimento 1 mede com e sem cache.
- **Termos:** arroz, feijão, café, leite, açúcar, macarrão, óleo de soja, biscoito, manteiga, sal.

## 6. Resultados

### Experimento 1 – Funcionamento normal

Dez buscas com todos os serviços no ar: primeiro sem cache (API real), depois com cache.

**Como ler:** cada linha é um serviço; "Busca completa" é o tempo que o usuário espera. "Pior caso" é a busca mais lenta das dez.

Tabela: Tempos de resposta com todos os serviços no ar (experimento 1)

| Fase | Serviço | Tempo médio (ms) | Pior caso (ms) | Respondeu | Produtos por busca |
|---|---|---|---|---|---|
| API real | Atacadão | 1.055,2 | 3.170,5 | 10 de 10 | 9,9 |
| API real | Carrefour | 1.202,4 | 2.362,3 | 10 de 10 | 10,0 |
| API real | Mateus | 494,0 | 668,3 | 10 de 10 | 10,0 |
| API real | Pão de Açúcar | 105,1 | 238,8 | 10 de 10 | 9,5 |
| API real | **Busca completa** | **1.460,8** | **3.171,4** | | |
| Com cache | Atacadão | 2,7 | 4,4 | 10 de 10 | 9,9 |
| Com cache | Carrefour | 2,5 | 3,8 | 10 de 10 | 10,0 |
| Com cache | Mateus | 2,8 | 4,4 | 10 de 10 | 10,0 |
| Com cache | Pão de Açúcar | 2,7 | 4,3 | 10 de 10 | 9,5 |
| Com cache | **Busca completa** | **4,0** | **6,3** | | |

![Experimento 1: em paralelo, a busca fica 2× mais rápida](figuras/fig-exp1-normal.png)

**Análise.** Os quatro serviços responderam em todas as buscas. Com a API real, Atacadão e Carrefour levam ~1,1 s, o Mateus ~0,5 s e o Pão de Açúcar ~0,1 s. Como as chamadas são paralelas, cada busca leva o tempo do serviço mais lento naquela busca, que varia (ora o Atacadão, ora o Carrefour); por isso a média, **1.461 ms**, passa da média de cada serviço. Em sequência seriam **2.857 ms** (2,0× mais lento). Com cache, a busca leva **4,0 ms**: o custo da nossa camada distribuída é pequeno, e o gargalo são os sites externos.

### Experimento 2 – Latência da rede

Atraso artificial no Carrefour (0 a 8 s) e depois nos quatro serviços ao mesmo tempo (0 a 2 s); três buscas por valor.

**Como ler:** cada linha é um atraso. A coluna "Carrefour cortado" conta em quantas das 3 buscas o backend desistiu do Carrefour por timeout; nesse caso a resposta veio com 3 mercados.

Tabela: Tempo da busca em função do atraso artificial (experimento 2)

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

![Experimento 2: um mercado lento atrasa a busca no máximo 5 s](figuras/fig-exp2-latencia.png)

**Análise.** O tempo da busca acompanha o serviço mais lento, não a soma: com os quatro atrasando 2 s, a busca leva 2 s. Os outros serviços não são afetados (~4 ms). A partir de 5 s o **timeout** corta a espera: com 6 s ou 8 s de atraso, a busca termina em 5 s e o usuário recebe os produtos dos outros três.

### Experimento 3 – Serviço indisponível

Oito buscas por fase: normal; Pão de Açúcar encerrado; encerrado com o preço salvo (fallback) ligado; de volta, mas respondendo HTTP 503.

**Como ler:** cada linha é uma fase de 8 buscas. A terceira coluna diz o que aconteceu com o Pão de Açúcar nessas buscas; "bloqueado pelo circuito" quer dizer que o backend nem tentou chamá-lo.

Tabela: Comportamento com o Pão de Açúcar indisponível (experimento 3)

| Fase | Tempo médio da busca (ms) | Pão de Açúcar (8 buscas) | Outros 3 responderam | Produtos por busca | Buscas com preço salvo | Falhas registradas |
|---|---|---|---|---|---|---|
| Normal | 2,6 | respondeu em 8 | 24 de 24 | 39,2 | 0 | 0 |
| Processo encerrado | 231,8 | indisponível em 3; bloqueado pelo circuito em 5 | 24 de 24 | 29,9 | 0 | 14 |
| Encerrado, com preço salvo | 219,2 | indisponível em 3; bloqueado pelo circuito em 5 | 24 de 24 | 39,2 | 8 | 14 |
| Respondendo HTTP 503 | 226,7 | indisponível em 3; bloqueado pelo circuito em 5 | 24 de 24 | 29,9 | 0 | 14 |

![Experimento 3: com um mercado fora, o usuário recebe os outros três](figuras/fig-exp3-indisponivel.png)

**Análise.** Com o Pão de Açúcar fora, **os outros três responderam em todas as 24 buscas** (72/72 chamadas), e o usuário recebeu ~30 produtos em vez de ~39, com o aviso da falha. Processo encerrado e HTTP 503 foram identificados como `indisponivel` após 3 tentativas, em ~600 ms (as esperas do retry). A partir da 4ª busca o circuito abriu, e as buscas voltaram a ~4 ms. Com o fallback, as buscas tiveram ~39 produtos, marcados como "preço salvo".

### Experimento 4 – Falhas recorrentes e Circuit Breaker

Uma busca por segundo durante 45 s; o Mateus respondeu 503 de t = 5 s a t = 25 s.

**Como ler:** uma linha a cada vez que o comportamento muda. "Tentativas" é quantas vezes o backend chamou o Mateus naquela busca (0 = circuito aberto); a última coluna soma todas as chamadas desde o início.

Tabela: Linha do tempo do circuit breaker do Mateus (experimento 4)

| Tempo (s) | O que aconteceu com o Mateus | Tentativas | Duração da chamada (ms) | Chamadas ao Mateus até aqui |
|---|---|---|---|---|
| 0,0 | responde normalmente | 1 | 4 | 1 |
| 5,6 | primeira falha (retry tenta 3 vezes) | 3 | 621 | 8 |
| 7,7 | nova falha: circuito abre | 3 | 658 | 14 |
| 8,0 | buscas seguintes nem chamam o serviço | 0 | 0 | 14 |
| 23,0 | teste falhou: circuito continua aberto | 1 | 9 | 15 |
| 24,0 | buscas seguintes nem chamam o serviço | 0 | 0 | 15 |
| 39,0 | teste passou: circuito fecha | 1 | 8 | 16 |

![Experimento 4: o circuit breaker cortou 83 % das chamadas ao serviço com falha](figuras/fig-exp4-circuit-breaker.png)

**Análise.** A tabela mostra o ciclo do disjuntor:

1. as três primeiras buscas após a falha fizeram 3 tentativas cada;
2. na 3ª falha seguida o circuito abriu (t = 7,7 s);
3. de t = 8 s a 22 s, **nenhuma requisição chegou ao Mateus**;
4. em t = 23 s a chamada de teste falhou, e o circuito reabriu;
5. em t = 39 s o teste passou, e o circuito fechou.

Durante a falha, o Mateus recebeu 10 requisições em vez de 60 (−83 %); as 60 são estimadas: 20 buscas × 3 tentativas, o que aconteceria sem o circuit breaker. O custo: o serviço voltou em t = 25 s, mas só foi consultado de novo em t = 39 s.

### Experimento 5 – Múltiplas requisições simultâneas

De 1 a 100 usuários buscando ao mesmo tempo, 4 buscas cada, com os serviços no cache e depois com o Atacadão atrasando 1 s.

**Como ler:** "Metade das buscas abaixo de" é a mediana; "95 % das buscas abaixo de" é o tempo que quase todos os usuários esperam (percentil 95). "Buscas por segundo" é quantas buscas o backend completou por segundo naquela rodada.

Tabela: Tempo de resposta e vazão com usuários simultâneos (experimento 5)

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

![Experimento 5: até 5 usuários simultâneos, as buscas ficam dentro da meta](figuras/fig-exp5-concorrencia.png)

**Análise.** As **1.528 buscas** foram atendidas sem erro e com os quatro mercados. No cenário normal, 95 % das buscas ficam abaixo de 41 ms com 5 usuários, dentro da meta do RNF06 (100 ms), e de 106 ms com 10; a vazão chega a ~154 buscas/s. Acima de 25 usuários o tempo sobe, porque backend e serviços rodam num único processo cada. Com o Atacadão lento, o tempo fica em ~1 s e a vazão **cresce com o número de usuários** (1 → 43 buscas/s), porque as buscas em espera não bloqueiam as outras.

### Experimento 6 – Recuperação do serviço

Uma busca por segundo durante 45 s; o processo do Atacadão foi encerrado em t = 5 s e reiniciado em t = 20 s, sem reiniciar o backend.

Tabela: Resumo da queda e da recuperação do Atacadão (experimento 6)

| Medida | Valor |
|---|---|
| Processo encerrado em | 5 s |
| Primeira falha detectada em | 5,6 s |
| Circuito aberto em | 7,5 s |
| Processo reiniciado em | 20 s |
| Primeira resposta com sucesso após o restart | 23,8 s |
| Tempo entre o restart e a recuperação | 3,8 s |
| Buscas sem o Atacadão | 18 de 45 |
| Buscas em que os outros 3 responderam | 45 de 45 |

**Como ler:** a mesma linha do tempo do experimento 4, agora com o processo encerrado e reiniciado.

Tabela: Linha do tempo da recuperação do Atacadão (experimento 6)

| Tempo (s) | O que aconteceu com o Atacadão | Tentativas | Duração da chamada (ms) |
|---|---|---|---|
| 0,0 | responde normalmente | 1 | 4 |
| 5,6 | primeira falha (retry tenta 3 vezes) | 3 | 590 |
| 7,5 | nova falha: circuito abre | 3 | 496 |
| 8,0 | buscas seguintes nem chamam o serviço | 0 | 0 |
| 23,8 | teste passou: circuito fecha | 1 | 819 |

![Experimento 6: o Atacadão voltou sozinho, sem reiniciar o backend](figuras/fig-exp6-recuperacao.png)

**Análise.** A queda foi detectada 0,6 s depois do encerramento, e o circuito abriu em 2,5 s. O processo voltou em t = 20 s; em t = 23,8 s, ao fim da espera do circuito, a chamada de teste passou e o Atacadão voltou às buscas **sem reiniciar o backend**. Os outros três responderam em todas as 45 buscas.

## 7. Discussão dos mecanismos de recuperação

- **Timeout:** o mais importante; sem ele, um serviço travado trava a busca inteira (experimento 2).
- **Retry:** resolve falhas passageiras, mas custa ~0,6 s quando o serviço está mesmo fora (experimento 3); por isso tem limite e não repete timeouts.
- **Circuit breaker:** quando a falha persiste, para de chamar o serviço (de 60 para 10 requisições) e testa a volta sozinho (experimentos 4 e 6). O custo é até 15 s de atraso para reincorporar o serviço.
- **Resultado parcial e fallback:** a falha de um serviço reduz a resposta, mas não derruba a aplicação.
- **Registro de eventos:** permitiu analisar os experimentos e mostra tudo ao vivo no painel.

## 8. Conclusões

Os experimentos mostraram que:

1. a consulta paralela faz a busca levar o tempo do serviço mais lento, não a soma;
2. o timeout limita a espera a 5 s;
3. a falha de um serviço não afeta os demais e gera resultado parcial sinalizado;
4. o circuit breaker reduziu em 83 % as requisições ao serviço com falha;
5. um serviço que volta é reincorporado em segundos, sem reiniciar o backend;
6. o backend atende dezenas de clientes simultâneos sem erro.

Em sistemas distribuídos, falha parcial é o caso comum: as APIs reais variaram de 0,2 s a 6 s durante o desenvolvimento. Por isso cada decisão (quanto esperar, quando repetir, quando desistir) precisa ser medida.

## Referências

- NYGARD, M. T. *Release It!: Design and Deploy Production-Ready Software*. 2. ed. Pragmatic Bookshelf, 2018. (padrões Timeout, Circuit Breaker e Bulkhead)
- FOWLER, M. *CircuitBreaker*. 2014. Disponível em: https://martinfowler.com/bliki/CircuitBreaker.html.
- TANENBAUM, A. S.; VAN STEEN, M. *Distributed Systems*. 4. ed. 2023.
- FastAPI. Documentação oficial. https://fastapi.tiangolo.com. HTTPX. Documentação oficial. https://www.python-httpx.org.

## Apêndice A – Gráficos detalhados dos experimentos

Os gráficos da seção 6 mostram só a conclusão de cada experimento. Os gráficos abaixo mostram os mesmos dados com mais detalhe: cada busca, cada estado do circuito e cada tentativa.

**Experimento 1.** À esquerda, cada linha é uma busca; a barra é o tempo da busca e os pontos são os quatro serviços. A barra sempre termina no ponto roxo, o serviço mais lento daquela busca. À direita, a média das buscas em paralelo comparada com a soma dos quatro tempos.

![Experimento 1, detalhe: cada busca leva o tempo do serviço mais lento](figuras/fig-exp1-detalhe.png)

**Experimento 2.** A linha roxa sobe junto com o atraso do Carrefour até encostar na linha vermelha do timeout (5 s) e para ali; os X marcam as buscas em que o Carrefour foi cortado. A linha cinza, quase no zero, são os outros três serviços.

![Experimento 2, detalhe: o tempo da busca para de crescer no timeout](figuras/fig-exp2-detalhe.png)

**Experimento 3.** À esquerda, quantos produtos o usuário recebe em cada fase; a parte cinza vem dos outros três mercados e a roxa do Pão de Açúcar (hachurada quando é o preço salvo). À direita, o tempo de cada busca com o processo encerrado: as três primeiras esperam o retry; depois o circuito abre e a busca volta a levar poucos milissegundos.

![Experimento 3, detalhe: o usuário continua recebendo os outros três mercados](figuras/fig-exp3-detalhe.png)

**Experimento 4.** A faixa de cima é o estado do circuito (verde fechado, vermelho aberto) e os triângulos são as chamadas de teste. Embaixo, cada barra é uma busca e sua altura é o número de tentativas; o X marca as buscas em que o circuito estava aberto e o Mateus não foi chamado. O fundo lilás é o período em que o Mateus estava com falha.

![Experimento 4, detalhe: com o circuito aberto, o backend para de chamar o Mateus](figuras/fig-exp4-detalhe.png)

**Experimento 5.** À esquerda, o tempo que 95 % das buscas não ultrapassam, em escala logarítmica (cada linha de grade é 10 vezes a anterior); a linha tracejada é a meta do RNF06. À direita, as buscas atendidas por segundo.

![Experimento 5, detalhe: mais usuários aumentam o tempo, sem erros](figuras/fig-exp5-detalhe.png)

**Experimento 6.** Igual ao detalhe do experimento 4. O fundo lilás é o período com o processo encerrado; depois que ele volta (t = 20 s), o circuito continua aberto até a chamada de teste, que passa e fecha o circuito.

![Experimento 6, detalhe: o Atacadão volta às buscas sem reiniciar o backend](figuras/fig-exp6-detalhe.png)
