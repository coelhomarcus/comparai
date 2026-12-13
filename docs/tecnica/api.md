# Endpoints REST e formato das mensagens

Protocolo escolhido: **Alternativa A – HTTP + JSON (REST)**, porque:

- as APIs reais dos supermercados já são HTTP/JSON;
- o navegador consome JSON nativamente (`fetch`);
- o FastAPI publica o contrato em OpenAPI (`/docs` em cada processo);
- os códigos HTTP (503, 500, 502) dizem ao retry e ao circuit breaker que tipo de falha ocorreu.

O site e o painel chamam o backend pela rede, e o backend chama cada serviço pela rede (`httpx`). O backend tem duas APIs:

Tabela: APIs do backend e quem as usa

| API | Prefixo | Quem usa |
|---|---|---|
| Pública | `/api/busca`, `/api/mercados` | site do cliente (:8080) |
| Administrativa | `/api/admin/...` | painel (:8081), experimentos e testes |

---

## 1. Serviços de supermercado (portas 5001–5004)

Os quatro têm o mesmo contrato.

### `GET /api/produtos?nome={termo}&limite={n}`

Busca produtos (`limite` de 1 a 50, padrão 20).

**200 OK**

```json
{
  "servico": "Carrefour",
  "servico_id": "carrefour",
  "termo": "arroz",
  "status": "sucesso",
  "origem": "ao_vivo",
  "tempo_ms": 903.4,
  "total": 1,
  "produtos": [
    {
      "id": "211370",
      "nome": "Banana Nanica Carrefour Aprox. 600g",
      "marca": "Carrefour",
      "preco": 3.77,
      "preco_original": 4.73,
      "disponivel": true,
      "imagem": "https://carrefourbrfood.vtexassets.com/arquivos/ids/.../211370_1.jpg",
      "url": "https://mercado.carrefour.com.br/banana-nanica-carrefour-kg-211370/p",
      "quantidade": 0.599,
      "unidade_medida": "kg",
      "preco_unitario": 6.29,
      "peso_variavel": true
    }
  ]
}
```

Tabela: Campos da resposta dos serviços

| Campo | Significado |
|---|---|
| `origem` | `ao_vivo` (API real), `cache` (até 5 min) ou `snapshot` (cópia local) |
| `tempo_ms` | tempo de processamento no serviço |
| `preco`, `preco_original` | preço atual e preço "de" (`null` sem promoção) |
| `quantidade`, `unidade_medida` | medida informada pela API (ex.: `0.5` `kg`); sem ela, o backend lê do nome |
| `preco_unitario` | preço por kg/L, nos produtos vendidos por peso |
| `peso_variavel` | `true` em produtos pesados na hora: o preço é de uma unidade aproximada |

Cada *adapter* converte o formato da API real nesse formato comum, inclusive os produtos vendidos por peso (`measurementUnit` no Atacadão e no Carrefour, `is_bulk` no Mateus, `variableWeight` no Pão de Açúcar).

Tabela: Respostas de erro dos serviços

| HTTP | Quando |
|---|---|
| 503 | falha simulada `indisponivel` |
| 500 | falha simulada `intermitente` |
| 502 | a API real falhou e não há snapshot |
| 422 | parâmetro inválido |
| — | falha simulada `sem_resposta`: a conexão fica aberta sem resposta |

O corpo do erro traz `status` e `erro`, ex.: `{"status": "indisponivel", "erro": "serviço indisponível (falha simulada)"}`.

### Outras rotas dos serviços

Tabela: Rotas de saúde e de simulação de falhas dos serviços

| Rota | Função |
|---|---|
| `GET /health` | verificação; também sofre as falhas simuladas |
| `GET /admin/falhas` | falha ativa e contadores; não sofre as falhas, por isso indica se o processo está no ar |
| `PUT /admin/falhas` | liga uma falha simulada |
| `DELETE /admin/falhas` | volta ao normal |
| `DELETE /admin/cache` | esvazia o cache (experimento 1) |

Corpo do `PUT /admin/falhas`:

```json
{"modo": "indisponivel", "atraso_ms": 0, "taxa_erro": 0.5, "duracao_s": 20}
```

Tabela: Campos da configuração de falhas simuladas

| Campo | Valores |
|---|---|
| `modo` | `normal`, `indisponivel` (503), `sem_resposta`, `intermitente` (500 com probabilidade `taxa_erro`) |
| `atraso_ms` | 0 a 120000, somado a qualquer modo |
| `duracao_s` | opcional: a falha some sozinha depois desse tempo |

---

## 2. Backend (porta 8000) – API do cliente

### `GET /api/busca?termo={t}&limite={n}&ordenar={campo}&fallback={bool}&servicos={ids}`

Tabela: Parâmetros de GET /api/busca

| Parâmetro | Padrão | Descrição |
|---|---|---|
| `termo` | — | produto procurado (1 a 80 caracteres) |
| `limite` | 10 | produtos por supermercado (1 a 30) |
| `ordenar` | `preco` | `preco`, `preco_unitario`, `mercado` ou `nome` |
| `fallback` | `true` | usar o último resultado bom de um serviço que falhou (até 10 min) |
| `servicos` | todos | ex.: `atacadao,mateus` |

Responde sempre **200**, mesmo com serviços falhando: a falha de um serviço vem descrita na resposta.

```json
{
  "termo": "arroz 5kg",
  "tempo_total_ms": 812.4,
  "resumo": {"servicos_consultados": 4, "responderam": 3, "falharam": 1, "parcial": true, "total_produtos": 30},
  "servicos": [
    {"id": "atacadao", "status": "sucesso", "tempo_ms": 806.1, "tentativas": 1, "circuito": "fechado", "fallback": null},
    {"id": "carrefour", "status": "indisponivel", "tempo_ms": 646.0, "tentativas": 3, "circuito": "fechado",
     "mensagem": "falha de conexão: ConnectError", "fallback": null}
  ],
  "produtos": [
    {"nome": "Arroz Parboilizado Tipo 1 Qualitá Pacote 5kg", "preco": 19.49, "mercado": "Pão de Açúcar",
     "preco_unitario": 3.9, "unidade_medida": "kg"}
  ],
  "melhor_oferta": {"...": "o produto disponível mais barato"}
}
```

Tabela: Status de cada serviço na resposta da busca

| Status | Significado |
|---|---|
| `sucesso` | respondeu no prazo |
| `timeout` | não respondeu em 5 s |
| `indisponivel` | conexão recusada ou HTTP 503, após as novas tentativas |
| `erro` | outro erro HTTP ou resposta inválida |
| `circuito_aberto` | o circuit breaker bloqueou a chamada |

Com `fallback` preenchido (`{"origem": "cache_backend", "idade_s": 115}`), os produtos daquele serviço são os salvos.

### `GET /api/mercados`

Lista dos supermercados (`id`, `nome`, `cor`), para o site montar as etiquetas.

---

## 3. Backend (porta 8000) – API administrativa

Tabela: Rotas da API administrativa do backend

| Rota | Função |
|---|---|
| `GET /api/admin/servicos[/{id}]` | se o processo está no ar, falha simulada ativa e estado do circuito |
| `PUT`/`DELETE /api/admin/servicos/{id}/falhas` | repassa a falha ao serviço (502 se o processo estiver fora) |
| `POST /api/admin/servicos/{id}/circuito/reset` | fecha o disjuntor manualmente |
| `POST /api/admin/servicos/normalizar` | fecha todos os disjuntores e remove todas as falhas |
| `GET /api/admin/eventos?desde={seq}` | registro de chamadas (seção 6.6) |
| `DELETE /api/admin/eventos` | limpa o registro em memória |
| `GET /api/admin/metricas` | tentativas, sucessos, timeouts, retries, tempo médio e p95 por serviço |
| `GET /api/admin/config`, `GET /health` | parâmetros em uso e verificação do backend |

Exemplos de eventos do registro, também gravados em `logs/eventos.jsonl`:

```json
{"seq": 812, "data_hora": "2026-12-07T15:32:40.517-03:00", "tipo": "chamada", "servico": "carrefour", "tentativa": 1,
 "resultado": "erro_http", "tempo_ms": 17.2, "http_status": 503, "circuito": "fechado", "disponivel": false}
{"seq": 813, "tipo": "retry", "servico": "carrefour", "proxima_tentativa": 2, "espera_ms": 221}
{"seq": 820, "tipo": "circuito", "servico": "carrefour", "de": "fechado", "para": "aberto", "motivo": "3 falhas seguidas"}
{"seq": 821, "tipo": "fallback", "servico": "carrefour", "motivo": "indisponivel", "idade_s": 37}
```
