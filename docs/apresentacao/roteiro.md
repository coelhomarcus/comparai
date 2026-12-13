# Roteiro da apresentação

Cobre todos os itens obrigatórios da seção 12 do enunciado. Tempo estimado: 10–12 min.

O sistema tem duas interfaces: o **site do cliente** (o que o comprador vê) e o **painel de controle** (onde ligamos as falhas e acompanhamos timeout, retry e circuit breaker). Na apresentação as duas ficam lado a lado: as ações de busca acontecem no site do cliente, e as falhas são ligadas e observadas no painel.

## Divisão da apresentação

O enunciado (seção 12) exige que todos os integrantes participem. Quem apresenta cada parte também está nas notas de cada slide de [apresentacao.pptx](../entregaveis/apresentacao.pptx).

Tabela: Quem apresenta cada parte

| Parte | Slides | Quem apresenta |
|---|---|---|
| Introdução: o grupo, o roteiro e a proposta do Comparaí | 1 a 3 | Vitória Leda Nogueira |
| Arquitetura, comunicação REST/JSON, tolerância a falhas, circuit breaker e simulação de falhas | 4 a 8 | Igor Santos Souza Correa |
| Visão dos experimentos e experimentos 1 a 3 | 9 a 12 | Lucas Barros Mota |
| Experimentos 4 a 6 | 13 a 15 | Luis Otavio de Siqueira Pimentel |
| Demonstração ao vivo: seções 1 a 7 deste roteiro (itens 5 a 13) | 16 | Marcus Vinicius Rangel Coelho |
| Conclusão e perguntas | 17 e 18 | Marcus Vinicius Rangel Coelho |

## Antes de começar

Toda a demonstração é feita no navegador: as falhas são ligadas no painel, sem comandos no terminal.

1. Terminal: `.venv/bin/python start.py` (sem internet na sala: `start.py --fonte snapshot`).
2. Navegador com duas janelas lado a lado:
   - esquerda: **site do cliente** em http://127.0.0.1:8080;
   - direita: **painel de controle** em http://127.0.0.1:8081.
3. Deixar abertas em abas, para os itens 6 e 7: http://127.0.0.1:8000/docs (backend) e http://127.0.0.1:5003/docs (serviço do Mateus).
4. No painel, clicar em **Normalizar tudo** e em **Limpar** no registro de chamadas.
5. No site do cliente, buscar `arroz` (aquecimento). Essa busca também guarda o resultado que vai aparecer como "preço salvo" na seção 4.

## 1. Interfaces e arquitetura (itens 5, 6 e 7)

- Site do cliente: busca, faixa com os quatro supermercados (filtro), melhor oferta e vitrine de produtos. Não há nenhum controle de falha aqui: o cliente só pesquisa e compara.
- Painel: as quatro caixas (uma por serviço, cada uma um processo separado), "Última busca", "Parâmetros em uso" e o registro de chamadas.
- Aba **:8000/docs**: a API do cliente (`/api/busca`, `/api/mercados`) separada da administrativa (`/api/admin/...`), que é a que o painel usa.
- Aba **:5003/docs**: o contrato de um serviço. Em `GET /api/produtos`, clicar em **Try it out**, preencher `nome` = `arroz` e `limite` = `2` e executar: a resposta JSON do serviço aparece na tela.

## 2. Consulta com todos os serviços (item 8)

- Cliente: buscar `arroz 5kg`. Mostrar a melhor oferta, a lista por preço e o preço por kg; trocar para **Menor preço por kg/L**.
- Painel: as 4 luzes verdes; em "Última busca", as barras de tempo de cada serviço. No registro, uma tentativa por mercado, todas com sucesso: a busca levou o tempo do mais lento (consulta paralela).

## 3. Latência artificial (item 9)

- Painel: no Carrefour, arrastar o **Atraso** para **2 s**. Cliente: buscar `café 500g`.
  A busca leva ~2 s, o tempo do mais lento. No painel, a barra do Carrefour é a mais longa; os outros continuam rápidos.
- Painel: subir o atraso para **7 s**. Cliente: buscar de novo. A busca termina em **5 s** e o cliente vê o aviso "Mostrando preços de 3 de 4 supermercados", com o motivo "O Carrefour demorou demais para responder". No painel, a barra do Carrefour para no traço do timeout e o registro mostra "timeout".
- Painel: Carrefour → **Normal** e atraso de volta a **0**.

## 4. Interrupção de um serviço e resultados parciais (itens 10 e 11)

- Painel: no Pão de Açúcar, clicar em **Fora do ar**. A caixa mostra "No ar, com falha simulada: Fora do ar": o serviço passa a responder HTTP 503 a toda consulta.
- Cliente: buscar `leite`. Na faixa de supermercados, o Pão de Açúcar mostra "não respondeu" e o aviso diz "Mostrando preços de 3 de 4 supermercados", com o motivo "O Pão de Açúcar está fora do ar". Os produtos dos outros três continuam na lista.
- Painel, registro: tentativa 1, nova tentativa, tentativa 2, nova tentativa, tentativa 3 (HTTP 503). A caixa mostra "1/3 falhas seguidas".
- Cliente: buscar `arroz` (pesquisado no aquecimento). O Pão de Açúcar aparece com o selo "preço salvo": o backend usou o último resultado bom (fallback). A caixa passa a "2/3 falhas seguidas".

## 5. Circuit breaker (item 12)

- Cliente: buscar `leite`. É a 3ª falha seguida: no painel a luz do Pão de Açúcar fica **vermelha piscando**, "Circuito aberto: chamadas bloqueadas", com o "teste de recuperação em 15 s".
- Cliente: buscar de novo. A resposta chega na hora; no painel, "Bloqueadas" sobe para 1 e o registro mostra "chamada bloqueada (circuito aberto)": o backend nem tentou a rede.
- Esperar o contador do painel zerar. Cliente: buscar. O circuito vai para **meio-aberto**, a chamada de teste falha (o serviço continua fora do ar) e o circuito **reabre** (registro: "circuito meio-aberto → aberto").

## 6. Recuperação (item 13)

- Painel: Pão de Açúcar → **Normal**. A falha sai, mas o circuito continua aberto até o próximo teste.
- Quando o contador zerar, buscar no cliente: a chamada de teste passa, o circuito **fecha** (registro: "meio-aberto → fechado") e o cliente volta a ver os 4 mercados, sem reiniciar o backend.
- Recuperação automática (se houver tempo): no Mateus, marcar **Voltar ao normal após 20 s** e clicar em **Fora do ar**. A caixa mostra "volta em N s"; quando chegar a zero, o Mateus volta sozinho para o modo normal.
- No fim, **Normalizar tudo**.

## 7. Registro de falhas e experimentos

- Painel: filtrar o registro por um serviço; mostrar as métricas da caixa (sucesso %, tempo médio, p95, novas tentativas, bloqueadas). O mesmo registro também é gravado em `logs/eventos.jsonl`.
- Mostrar o relatório (`docs/relatorio/relatorio.md`) com as tabelas e os gráficos dos 6 experimentos.

## Extra opcional: encerrar o processo de verdade

O **Fora do ar** do painel é uma falha simulada: o processo continua rodando e responde HTTP 503. Se o professor pedir para ver um processo realmente encerrado, use um terminal na raiz do projeto:

```bash
pkill -f "services.paodeacucar"
```

A caixa do Pão de Açúcar fica cinza, "Processo fora do ar", e o registro mostra "conexão recusada"; as buscas continuam com os outros três mercados. Para subir de novo:

```bash
.venv/bin/python -m services.paodeacucar
```

Para mostrar que são processos independentes, cada um na sua porta:

```bash
lsof -nP -iTCP:5001-5004 -iTCP:8000 -iTCP:8080-8081 -sTCP:LISTEN
```
