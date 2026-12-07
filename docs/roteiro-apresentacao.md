# Roteiro da apresentação

Cobre todos os itens obrigatórios da seção 12 do enunciado. Tempo estimado: 10–12 min.

## Antes de começar

1. Terminal 1: `.venv/bin/python start.py` (sem internet na sala: `start.py --fonte snapshot`).
2. Navegador em **http://127.0.0.1:8080**, tela inteira.
3. Terminal 2 aberto na raiz do projeto, para mostrar processos e logs.
4. Fazer uma busca de aquecimento (`arroz`) para os serviços guardarem a resposta da API real.

## 1. Interface e arquitetura (itens 5, 6 e 7)

- Mostrar a interface: busca, as quatro caixas, o registro de chamadas.
- Terminal 2 — provar que são processos independentes, cada um na sua porta:

  ```bash
  lsof -nP -iTCP:5001-5004 -iTCP:8000 -iTCP:8080 -sTCP:LISTEN
  ```

- Abrir **http://127.0.0.1:8000/docs** (contrato REST do backend) e **http://127.0.0.1:5002/docs** (contrato de um serviço).
- Chamar um serviço direto para mostrar a resposta JSON:

  ```bash
  curl -s "127.0.0.1:5003/api/produtos?nome=arroz&limite=2" | python3 -m json.tool
  ```

## 2. Consulta com todos os serviços (item 8)

- Buscar `arroz 5kg`. Mostrar: 4 caixas verdes, barras de tempo, melhor oferta, preço por kg.
- Trocar para **Menor preço por kg/L**.
- No registro: uma tentativa por mercado, todas com sucesso; a busca levou o tempo do mais lento (consulta paralela).

## 3. Latência artificial (item 9)

- Carrefour → **Simular falha** → Atraso **2 s** (soltar o controle). Buscar `café 500g`.
  A busca leva ~2 s: o tempo do mais lento. Os outros continuam rápidos (barras).
- Subir o atraso para **7 s**. Buscar de novo: a busca termina em **5 s** (traço do limite) e o Carrefour aparece como "não respondeu a tempo"; os outros três aparecem normalmente.
- Voltar o Carrefour para **Normal**.

## 4. Interrupção de um serviço e resultados parciais (itens 10 e 11)

- Terminal 1: não dá para matar só um processo pelo `start.py`; use o Terminal 2:

  ```bash
  pkill -f "services.paodeacucar"
  ```

  (ou, se os serviços foram abertos em terminais separados, Ctrl+C no do Pão de Açúcar).
- A caixa do Pão de Açúcar fica cinza: "Processo fora do ar".
- Buscar `leite`: aviso amarelo "Resultado parcial: 3 de 4 mercados responderam — Pão de Açúcar fora do ar depois de 3 tentativas". No registro: tentativa 1, nova tentativa, tentativa 2, nova tentativa, tentativa 3.
- Buscar `arroz` (já pesquisado antes): o Pão de Açúcar aparece com o selo "preço salvo" — o backend usou o último resultado bom.

## 5. Circuit breaker (item 12)

- Continuar buscando `leite` mais duas vezes. Na 3ª falha seguida, a luz do Pão de Açúcar fica **vermelha piscando**: "Bloqueado pelo disjuntor — novo teste em 15 s".
- Buscar de novo: o Pão de Açúcar aparece como "bloqueado" com 0 ms. No registro: "chamada bloqueada (circuito aberto)" — o backend nem tentou a rede.
- Esperar o contador. Buscar: o circuito vai para **meio-aberto**, a chamada de teste falha (o processo ainda está fora) e o circuito **reabre** (registro: "circuito meio-aberto → aberto: chamada de teste falhou").

Alternativa sem matar processo: Mateus → **Fora do ar** e buscar 3 vezes.

## 6. Recuperação (item 13)

- Subir o serviço de novo, em outro terminal:

  ```bash
  .venv/bin/python -m services.paodeacucar
  ```

- A caixa volta para "Respondendo", mas o circuito ainda está aberto. Quando o contador zerar, buscar: a chamada de teste passa, o circuito **fecha** (registro: "meio-aberto → fechado: chamada de teste respondeu") e os 4 mercados voltam — sem reiniciar o backend.
- Mostrar também a recuperação automática: Mateus → marcar **Voltar ao normal após 20 s** → **Fora do ar**. A caixa mostra "volta em N s"; depois disso ele responde sozinho.

## 7. Registro de falhas e experimentos

- Terminal 2:

  ```bash
  tail -n 5 logs/eventos.jsonl
  ```

- Mostrar o relatório (`docs/relatorio/relatorio.md`) com as tabelas e os gráficos dos 6 experimentos.
