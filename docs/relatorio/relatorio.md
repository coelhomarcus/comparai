# Comparaí: aplicação Web distribuída com integração de serviços e tolerância a falhas

**Universidade Federal do Sul e Sudeste do Pará – UNIFESSPA**
Faculdade de Sistemas de Informação – Sistemas Distribuídos – Trabalho 2 (2026)
Professor: Gleison de Oliveira Medeiros

Grupo: ______________________________________________

---

## 1. Introdução

No Trabalho 1 construímos um comparador de preços de supermercados com sockets TCP e multithreading: um agregador consultava cinco supermercados fictícios, cada um com seu banco SQLite. Neste trabalho a aplicação evoluiu em três direções:

1. **Interface Web**: o cliente de terminal virou uma página que mostra os preços, a situação de cada supermercado e o registro das chamadas em tempo real.
2. **Dados reais e protocolo moderno**: os supermercados fictícios foram substituídos por quatro serviços que consultam as **APIs reais** do Atacadão, Carrefour, Mateus e Pão de Açúcar. Toda a comunicação entre frontend, backend e serviços usa **HTTP com JSON (REST)**.
3. **Tolerância a falhas**: timeout em duas camadas, nova tentativa com espera exponencial, circuit breaker por serviço, resultado parcial, fallback para o último resultado bom e registro estruturado de eventos.

Os detalhes de projeto estão na documentação técnica, que acompanha este relatório: [requisitos](../tecnica/requisitos.md), [arquitetura e diagramas](../tecnica/arquitetura.md), [endpoints e mensagens](../tecnica/api.md) e [tolerância a falhas](../tecnica/tolerancia-a-falhas.md).

## 2. Arquitetura

```mermaid
%% Figura: Arquitetura distribuída do Comparaí
flowchart LR
    C[Site do cliente<br/>HTML + JS :8080] -- REST/JSON --> B
    P[Painel de controle<br/>HTML + JS :8081] -- REST/JSON --> B
    B[Backend FastAPI :8000<br/>timeout, retry, circuit breaker,<br/>fallback, consolidação, registro]
    B -- REST/JSON --> S1[Serviço Atacadão :5001]
    B -- REST/JSON --> S2[Serviço Carrefour :5002]
    B -- REST/JSON --> S3[Serviço Mateus :5003]
    B -- REST/JSON --> S4[Serviço Pão de Açúcar :5004]
    S1 -- HTTPS --> A1[(atacadao.com.br)]
    S2 -- HTTPS --> A2[(mercado.carrefour.com.br)]
    S3 -- HTTPS --> A3[(app.mateusmais.com.br)]
    S4 -- HTTPS --> A4[(api.vendas.gpa.digital)]
```

São **sete processos independentes**: o site do cliente e o painel de controle (servidores estáticos), o backend e um processo por supermercado. O site do cliente usa apenas a API pública (`/api/busca`, `/api/mercados`); o painel, usado para testar e demonstrar, usa a API administrativa (`/api/admin/...`) para simular falhas e acompanhar circuitos e o registro de chamadas. Cada serviço:

- expõe a mesma interface REST (`GET /api/produtos?nome=arroz`), no formato sugerido pelo enunciado (`servico`, `produtos`, `preco`, `status`);
- traduz a busca para o formato da API real do seu supermercado (GraphQL, turbo-stream do Remix, consulta de índice, REST) por meio de um *adapter*;
- normaliza a resposta (nome, marca, preço, preço "de", disponibilidade, imagem, link);
- mantém um cache de 5 min das respostas da API real e um **snapshot local** (~260 produtos), usado quando o site real falha ou demora mais de 4 s, ou para rodar sem internet;
- permite simular falhas em tempo de execução (`PUT /admin/falhas`): atraso, indisponibilidade (503), ausência de resposta, falha intermitente e recuperação automática após um tempo.

O backend consulta os quatro serviços **em paralelo** (`asyncio.gather`), isola a falha de cada um, consolida os produtos (ordenação por preço ou por preço por kg/L, calculado com a medida informada pela API do supermercado ou, na falta dela, a partir do nome) e devolve sempre uma resposta, mesmo parcial. Os diagramas de casos de uso, sequência e circuit breaker estão na documentação técnica ([arquitetura](../tecnica/arquitetura.md)).

## 3. Protocolo de comunicação

Escolhemos a **Alternativa A (REST com JSON)**. As quatro APIs reais já são HTTP/JSON, o navegador consome JSON nativamente e o FastAPI publica o contrato de cada componente em OpenAPI (`/docs`), o que serve como documentação executável. Os códigos de status HTTP carregam a semântica da falha (503 indisponível, 500 erro, 502 erro na API real), usada pelo retry para decidir se repete. A comunicação é efetiva entre processos: o frontend chama o backend pela rede (`fetch`), e o backend chama cada serviço pela rede (`httpx`). Os endpoints e o formato das mensagens estão na documentação técnica ([endpoints e mensagens](../tecnica/api.md)).

## 4. Mecanismos de tolerância a falhas

Tabela: Mecanismos de tolerância a falhas e seus parâmetros

| Mecanismo | Configuração | Justificativa resumida |
|---|---|---|
| Timeout serviço → API real | 4 s | As APIs reais respondem em 0,2–2 s; o Carrefour tem picos de ~6 s. Acima de 4 s o serviço usa o snapshot. |
| Timeout backend → serviço | 5 s por tentativa, 1 s para conectar | 1 s acima do timeout interno, para o serviço conseguir responder com o snapshot; acima de 5 s é melhor mostrar o resultado parcial do que deixar a página parada. |
| Prazo total por serviço | 6 s | Nenhuma combinação de tentativas segura a busca além disso. |
| Retry | até 3 tentativas, espera 0,2 s e 0,4 s (±25 %) | Só para conexão recusada e HTTP 500/502/503/504. Timeout não é repetido: o serviço está lento e repetir dobraria a espera. |
| Circuit breaker | abre com 3 falhas seguidas; testa após 15 s | Uma chamada de teste no estado meio-aberto; sucesso fecha, falha reabre. |
| Fallback | último resultado bom do serviço, até 10 min | Degradação controlada: o usuário vê o preço salvo, marcado como tal. |
| Registro | cada tentativa, retry, transição de circuito, fallback | Em memória (painel), `logs/eventos.jsonl` e terminal. |

Os detalhes e a justificativa de cada valor estão na documentação técnica ([tolerância a falhas](../tecnica/tolerancia-a-falhas.md)).

## 5. Metodologia dos experimentos

- **Ambiente:** Apple M1 (8 núcleos, 8 GB), macOS 26.6, Python 3.12.16; todos os processos na mesma máquina, comunicando por `127.0.0.1`.
- **Execução:** `python -m experiments` sobe os 4 serviços e o backend como processos separados, aplica as falhas pela própria API REST (`PUT /api/admin/servicos/{id}/falhas`), encerra e reinicia processos quando o experimento pede, e grava os dados brutos em CSV (`docs/relatorio/dados/`). As tabelas e os gráficos abaixo são gerados a partir desses CSV.
- **Dados:** os serviços consultaram as APIs reais (modo `auto`). Para não sobrecarregar os sites reais e para isolar o efeito estudado, os experimentos 2 a 6 aquecem o cache dos serviços antes de medir: a única latência variável passa a ser a artificial. O experimento 1 mede as duas situações.
- **Termos buscados:** arroz, feijão, café, leite, açúcar, macarrão, óleo de soja, biscoito, manteiga, sal.
- Durante a execução o backend registrou 7.090 tentativas de chamada em `logs/eventos.jsonl`.

## 6. Resultados

### Experimento 1 – Funcionamento normal

Dez buscas com todos os serviços no ar, primeiro com o cache dos serviços vazio (cada serviço consulta o site real) e depois com o cache cheio.

Tabela: Tempos de resposta com todos os serviços no ar (experimento 1)

| Fase | Serviço | Tempo médio (ms) | Máximo (ms) | Sucesso | Produtos (média) |
|---|---|---|---|---|---|
| API real | Atacadão | 835,3 | 1.749,1 | 10/10 | 9,6 |
| API real | Carrefour | 795,0 | 1.207,7 | 10/10 | 10,0 |
| API real | Mateus | 68,5 | 173,3 | 10/10 | 10,0 |
| API real | Pão de Açúcar | 128,9 | 287,0 | 10/10 | 9,5 |
| API real | **Busca completa** | **983,1** | **1.749,7** | | ~39 |
| Cache | Atacadão | 2,8 | 4,5 | 10/10 | 9,6 |
| Cache | Carrefour | 2,8 | 4,5 | 10/10 | 10,0 |
| Cache | Mateus | 2,9 | 5,2 | 10/10 | 10,0 |
| Cache | Pão de Açúcar | 2,9 | 5,1 | 10/10 | 9,5 |
| Cache | **Busca completa** | **4,3** | **7,0** | | ~39 |

![Experimento 1: tempo por serviço e efeito do paralelismo](figuras/fig-exp1-normal.png)

**Análise.** Os quatro serviços responderam em todas as buscas, entregando ~39 produtos por busca. Com a API real, Atacadão e Carrefour dominam o tempo (~0,8 s cada), enquanto Mateus e Pão de Açúcar respondem em 70–130 ms. Como as chamadas são paralelas, a busca completa levou em média **983 ms**, próximo do serviço mais lento, contra **1.828 ms** se os serviços fossem consultados um após o outro (soma dos tempos) — ganho de 1,9×, o mesmo efeito observado no Trabalho 1 com threads. Com o cache, a busca inteira leva **4,3 ms**: esse é o custo da nossa própria camada distribuída (frontend → backend → 4 serviços → backend), duas ordens de grandeza abaixo da latência dos sites reais. Ou seja, o gargalo do sistema é externo, o que justifica o cache e o snapshot nos serviços.

### Experimento 2 – Latência da rede

Atraso artificial configurado em um serviço (Carrefour, de 0 a 8 s) e, depois, nos quatro ao mesmo tempo (0 a 2 s). Três buscas por valor.

Tabela: Tempo da busca em função do atraso artificial (experimento 2)

| Cenário | Atraso (ms) | Busca total (ms) | Carrefour (ms) | Demais (ms) | Timeouts do Carrefour | Serviços que responderam |
|---|---|---|---|---|---|---|
| Só Carrefour | 0 | 2,8 | 1,8 | 1,9 | 0/3 | 4 |
| Só Carrefour | 500 | 509,9 | 507,9 | 4,5 | 0/3 | 4 |
| Só Carrefour | 1000 | 1.010,8 | 1.008,6 | 4,2 | 0/3 | 4 |
| Só Carrefour | 2000 | 2.010,8 | 2.008,9 | 4,3 | 0/3 | 4 |
| Só Carrefour | 3000 | 3.008,6 | 3.006,9 | 4,2 | 0/3 | 4 |
| Só Carrefour | 4000 | 4.009,6 | 4.007,9 | 4,3 | 0/3 | 4 |
| Só Carrefour | 4500 | 4.510,6 | 4.508,8 | 3,9 | 0/3 | 4 |
| Só Carrefour | 6000 | 5.009,3 | 5.007,5 | 5,5 | 3/3 | 3 |
| Só Carrefour | 8000 | 5.006,7 | 5.005,1 | 7,0 | 3/3 | 3 |
| Todos os 4 | 500 | 513,3 | 509,9 | – | 0/3 | 4 |
| Todos os 4 | 1000 | 1.013,2 | 1.010,7 | – | 0/3 | 4 |
| Todos os 4 | 2000 | 2.011,7 | 2.008,8 | – | 0/3 | 4 |

![Experimento 2: tempo da busca em função do atraso](figuras/fig-exp2-latencia.png)

**Análise.** O tempo da busca cresce linearmente com o atraso do serviço mais lento (inclinação 1) e **não** com a soma dos atrasos: com os quatro serviços atrasando 2 s, a busca leva 2,0 s, não 8 s. Os demais serviços não são afetados pelo Carrefour lento (≈4 ms em todos os casos), porque as chamadas são independentes e assíncronas. A partir de 5 s o **timeout** limita a espera: com 6 s ou 8 s de atraso a busca termina em 5,0 s, o Carrefour aparece como "não respondeu a tempo" e o usuário recebe os produtos dos outros três. Sem o timeout, um serviço travado (modo "sem resposta") seguraria a busca indefinidamente. O experimento também mostra o custo do timeout: entre 0 e 5 s, um único serviço lento atrasa a página inteira, o que motivou deixar o limite em 5 s e não em valores maiores.

### Experimento 3 – Serviço indisponível

Oito buscas em cada fase: normal; processo do Pão de Açúcar encerrado; processo encerrado com fallback ligado; processo de volta, mas respondendo HTTP 503.

Tabela: Comportamento com o Pão de Açúcar indisponível (experimento 3)

| Fase | Buscas | Tempo médio (ms) | Status do Pão de Açúcar | Demais serviços ok | Produtos por busca | Buscas com fallback | Falhas no log |
|---|---|---|---|---|---|---|---|
| Normal | 8 | 2,8 | sucesso (8) | 24/24 | 38,9 | 0 | 0 |
| Processo encerrado | 8 | 251,8 | indisponível (3), circuito aberto (5) | 24/24 | 29,5 | 0 | 14 |
| Processo encerrado + fallback | 8 | 226,7 | indisponível (3), circuito aberto (5) | 24/24 | 38,9 | 8 | 14 |
| HTTP 503 | 8 | 239,3 | indisponível (3), circuito aberto (5) | 24/24 | 29,5 | 0 | 14 |

![Experimento 3: produtos devolvidos por busca](figuras/fig-exp3-indisponivel.png)

**Análise.** Em todas as 24 buscas com o Pão de Açúcar fora do ar, **os outros três serviços responderam normalmente** (72/72 chamadas com sucesso) e o usuário recebeu ~30 produtos em vez de ~39 — resultado parcial, com o aviso de qual mercado falhou e por quê. As duas formas de indisponibilidade foram identificadas corretamente: conexão recusada (processo encerrado) e HTTP 503 (processo no ar, mas sem atender) resultam em `indisponivel` após 3 tentativas. Cada uma dessas buscas levou ~650 ms (663 ms e 630 ms em média), que é o custo das duas esperas do retry (0,2 s + 0,4 s). A partir da 4ª busca o circuito abriu e as buscas voltaram a levar ~5 ms, porque o backend deixou de chamar o serviço. Com o fallback ligado, o backend completou a resposta com o último resultado bom do Pão de Açúcar: as 8 buscas tiveram ~39 produtos, como no funcionamento normal, marcados no site do cliente como "preço salvo". Todas as falhas ficaram no registro: 9 tentativas com erro (3 buscas × 3 tentativas) e 5 chamadas bloqueadas pelo circuito por fase.

### Experimento 4 – Falhas recorrentes e Circuit Breaker

Uma busca por segundo durante 45 s; o Mateus respondeu HTTP 503 de t = 5 s a t = 25 s.

Tabela: Linha do tempo do circuit breaker do Mateus (experimento 4)

| t (s) | Status do Mateus | Circuito | Tentativas | Tempo (ms) | Requisições que chegaram ao serviço |
|---|---|---|---|---|---|
| 0,0 | sucesso | fechado | 1 | 3 | 1 |
| 5,7 | indisponível | fechado (1/3) | 3 | 678 | 8 |
| 7,6 | indisponível | **aberto** (3/3) | 3 | 549 | 14 |
| 8,0 | circuito aberto | aberto | 0 | 0 | 14 |
| 23,0 | indisponível (teste) | meio-aberto → **aberto** | 1 | 7 | 15 |
| 24,0 | circuito aberto | aberto | 0 | 0 | 15 |
| 39,0 | sucesso (teste) | meio-aberto → **fechado** | 1 | 9 | 16 |

![Experimento 4: estado do circuito e requisições que chegaram ao Mateus](figuras/fig-exp4-circuit-breaker.png)

**Análise.** O experimento mostra o ciclo completo do disjuntor:

1. **Identificação das falhas:** as três primeiras buscas após a falha (t = 5,7 s a 7,6 s) fizeram 3 tentativas cada (9 requisições ao Mateus).
2. **Abertura:** na 3ª falha seguida o circuito abriu (t = 7,6 s).
3. **Bloqueio temporário:** de t = 8 s a 22 s, 15 buscas encontraram o circuito aberto e **nenhuma requisição chegou ao Mateus** (a linha vermelha do gráfico fica plana enquanto a cinza continua subindo). Essas buscas levaram 0 ms para o Mateus — o usuário não espera por um serviço que sabidamente está fora.
4. **Tentativa de recuperação:** em t = 23 s (15 s depois da abertura) a busca virou a chamada de teste (meio-aberto). O Mateus ainda estava fora, o teste falhou com uma única requisição e o circuito reabriu por mais 15 s.
5. **Retorno ao normal:** o Mateus voltou em t = 25 s; em t = 39 s o novo teste teve sucesso e o circuito fechou. Daí em diante, uma requisição por busca.

Nos 20 s em que o Mateus ficou fora do ar, ele recebeu só 10 requisições (9 das buscas que abriram o circuito e 1 teste), contra 60 que receberia sem o disjuntor (20 buscas × 3 tentativas): redução de 83 %. O custo é a recuperação mais lenta: o serviço voltou em t = 25 s, mas só foi consultado de novo em t = 39 s. O tempo de 15 s equilibra esse atraso com a proteção ao serviço.

### Experimento 5 – Múltiplas requisições simultâneas

N clientes (sessões HTTP independentes) disparando buscas ao mesmo tempo, 4 buscas cada. Cenário "normal" com os serviços respondendo do cache, e cenário com o Atacadão atrasando 1 s.

Tabela: Latência e vazão com clientes simultâneos (experimento 5)

| Cenário | Clientes | Buscas | Média (ms) | Mediana (ms) | p95 (ms) | Buscas/s | Com os 4 mercados | Erros |
|---|---|---|---|---|---|---|---|---|
| Normal | 1 | 4 | 10,1 | 4,7 | 26,7 | 83,3 | 4/4 | 0 |
| Normal | 5 | 20 | 26,4 | 26,5 | 45,1 | 155,0 | 20/20 | 0 |
| Normal | 10 | 40 | 60,3 | 60,9 | 95,3 | 136,1 | 40/40 | 0 |
| Normal | 25 | 100 | 182,2 | 153,8 | 434,7 | 107,6 | 100/100 | 0 |
| Normal | 50 | 200 | 295,1 | 170,5 | 838,0 | 138,7 | 200/200 | 0 |
| Normal | 100 | 400 | 1.040,2 | 938,3 | 2.702,7 | 80,3 | 400/400 | 0 |
| Atacadão +1 s | 1 | 4 | 1.031,9 | 1.026,6 | 1.054,7 | 1,0 | 4/4 | 0 |
| Atacadão +1 s | 10 | 40 | 1.034,4 | 1.020,9 | 1.087,5 | 9,5 | 40/40 | 0 |
| Atacadão +1 s | 25 | 100 | 1.073,6 | 1.045,4 | 1.213,8 | 22,7 | 100/100 | 0 |
| Atacadão +1 s | 50 | 200 | 1.165,4 | 1.089,8 | 1.584,6 | 39,9 | 200/200 | 0 |
| Atacadão +1 s | 100 | 400 | 2.063,8 | 1.591,8 | 4.553,5 | 45,5 | 400/400 | 0 |

![Experimento 5: latência e vazão com clientes simultâneos](figuras/fig-exp5-concorrencia.png)

**Análise.** O backend atendeu **todas as 1.528 buscas sem erro e com os quatro mercados** em todos os níveis de concorrência. No cenário normal, a latência fica abaixo de 100 ms (p95) até 10 clientes simultâneos e a vazão atinge ~155 buscas/s — cada busca gera 4 chamadas, então são ~620 chamadas HTTP por segundo entre backend e serviços. A partir de 25 clientes a latência cresce e a vazão cai: backend e serviços rodam, cada um, em um único processo com um único laço de eventos, que passa a disputar a CPU com 4 × N conexões e com a gravação do registro de eventos (uma linha por tentativa no arquivo e no terminal). Com 100 clientes a mediana chega a 0,9 s e o p95 a 2,7 s, ainda sem nenhuma falha.

O cenário com o Atacadão lento mostra a vantagem do modelo assíncrono: a latência fica presa em ~1 s (o atraso do serviço) e a vazão **cresce quase linearmente** com o número de clientes (1 → 9,5 → 22,7 → 39,9 buscas/s), porque as buscas que esperam o Atacadão não ocupam threads nem bloqueiam as outras. Para escalar além de ~50 clientes, os próximos passos seriam rodar várias instâncias do backend (ex.: `uvicorn --workers`) atrás de um balanceador e registrar eventos de forma assíncrona.

### Experimento 6 – Recuperação do serviço

Uma busca por segundo durante 45 s. O processo do Atacadão foi encerrado em t = 5 s e iniciado novamente em t = 20 s; o backend ficou rodando o tempo todo.

Tabela: Resumo da queda e da recuperação do Atacadão (experimento 6)

| Medida | Valor |
|---|---|
| Processo encerrado em | 5 s |
| Primeira falha detectada em | 5,7 s |
| Circuito aberto em | 7,7 s |
| Processo reiniciado em | 20 s |
| Primeira resposta com sucesso após o restart | 23,7 s |
| Tempo entre o restart e a recuperação | 3,7 s |
| Buscas sem o Atacadão | 18 de 45 |
| Buscas em que os outros 3 responderam | 45 de 45 |

Tabela: Linha do tempo da recuperação do Atacadão (experimento 6)

| t (s) | Status do Atacadão | Circuito | Tentativas | Tempo (ms) | Requisições que chegaram ao serviço |
|---|---|---|---|---|---|
| 0,0 | sucesso | fechado | 1 | 5 | 1 |
| 5,7 | indisponível | fechado | 3 | 677 | 5 |
| 7,7 | indisponível | aberto | 3 | 697 | 5 |
| 8,0 | circuito aberto | aberto | 0 | 0 | 5 |
| 23,7 | sucesso (teste) | meio-aberto → fechado | 1 | 693 | 6 |

![Experimento 6: queda e recuperação do Atacadão](figuras/fig-exp6-recuperacao.png)

**Análise.** A queda foi detectada na primeira busca após o encerramento (0,7 s depois) e o circuito abriu em 2,7 s. O processo voltou em t = 20 s, e em t = 23,7 s — assim que o tempo de espera do circuito terminou — a chamada de teste teve sucesso e o Atacadão voltou a participar das buscas, **sem reiniciar o backend**. Isso funciona porque o backend não guarda conexões fixas com os serviços: o pool do `httpx` descarta conexões que falharam e abre novas na próxima tentativa, e o circuit breaker faz a verificação periódica. A chamada de teste levou 693 ms porque o serviço recém-iniciado estava com o cache vazio e consultou o site real do Atacadão. Em nenhuma das 45 buscas os outros três mercados deixaram de responder.

## 7. Discussão dos mecanismos de recuperação

- **Timeout** é o mecanismo mais básico e o mais importante: sem ele, um único serviço travado faz a busca inteira travar (experimento 2). O valor é um compromisso — curto demais descarta respostas lentas mas válidas (o Carrefour real chega a 6 s), longo demais deixa a página parada. As duas camadas (4 s no serviço, 5 s no backend) resolvem parte desse conflito: o serviço lento ainda devolve o snapshot antes de o backend desistir.
- **Retry** resolve falhas passageiras (um serviço reiniciando, uma conexão derrubada), mas tem custo: ~0,6 s por busca enquanto o serviço está realmente fora (experimento 3). Por isso ele é restrito a erros transitórios, nunca repete timeouts, tem limite de 3 tentativas e de prazo total, e usa jitter para não sincronizar vários clientes.
- **Circuit breaker** complementa o retry: quando a falha deixa de ser passageira, ele para de gastar tempo do usuário e requisições do serviço doente (de 60 para 10 requisições no experimento 4) e testa a recuperação sozinho (experimentos 4 e 6). O preço é uma janela em que o serviço já voltou mas ainda não é consultado (até 15 s).
- **Resultado parcial e fallback** garantem que a falha de um serviço reduz a qualidade da resposta, e não a disponibilidade da aplicação: em todos os experimentos o usuário recebeu os produtos dos serviços que responderam, e com o fallback chegou a receber o resultado completo (com preços salvos, sinalizados).
- **Registro de eventos** foi o que tornou os experimentos analisáveis: cada tentativa, espera, transição de circuito e fallback ficou registrada com horário, tempo e motivo, e o painel de controle mostra a mesma informação ao vivo durante a demonstração.

## 8. Conclusões

A aplicação cumpre o objetivo do trabalho: uma interface Web, um backend e quatro serviços independentes que integram APIs reais de supermercados por REST/JSON, e que **continua funcionando quando parte da infraestrutura falha**. Os experimentos mostraram que:

1. a consulta paralela torna o tempo da busca igual ao do serviço mais lento, não à soma (983 ms contra 1.828 ms com as APIs reais);
2. o timeout limita a espera do usuário a 5 s, qualquer que seja o atraso ou travamento de um serviço;
3. a falha de um serviço — processo encerrado ou HTTP 503 — não afeta os demais (100 % das chamadas aos outros serviços com sucesso) e gera resultado parcial devidamente sinalizado;
4. o circuit breaker reduziu em 83 % as requisições a um serviço com falha recorrente e detectou sozinho a recuperação;
5. um serviço que volta ao ar é reincorporado em segundos, sem reiniciar o backend;
6. o backend assíncrono atende dezenas de clientes simultâneos sem erros, e um serviço lento não reduz a capacidade de atendimento.

A principal lição é que, em sistemas distribuídos, falhas parciais são o caso normal e não a exceção: os sites reais que consultamos variaram de 0,2 s a 6 s durante o próprio desenvolvimento. Projetar para esse cenário exige decisões explícitas — quanto esperar, quando repetir, quando desistir e o que mostrar ao usuário quando algo falha —, e cada uma dessas decisões tem um custo que só aparece medindo.

## Referências

- NYGARD, M. T. *Release It!: Design and Deploy Production-Ready Software*. 2. ed. Pragmatic Bookshelf, 2018. (padrões Timeout, Circuit Breaker e Bulkhead)
- FOWLER, M. *CircuitBreaker*. 2014. Disponível em: https://martinfowler.com/bliki/CircuitBreaker.html.
- NIELSEN, J. *Response Times: The 3 Important Limits*. Nielsen Norman Group, 1993.
- TANENBAUM, A. S.; VAN STEEN, M. *Distributed Systems*. 4. ed. 2023.
- FastAPI. Documentação oficial. https://fastapi.tiangolo.com. HTTPX. Documentação oficial. https://www.python-httpx.org.
