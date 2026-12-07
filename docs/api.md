# Endpoints REST e formato das mensagens

Protocolo escolhido: **Alternativa A – HTTP + JSON (REST)**. Motivos:

- as quatro APIs reais dos supermercados já falam HTTP/JSON, então a cadeia inteira usa um único estilo;
- o navegador consome JSON nativamente (`fetch`), sem bibliotecas de SOAP/XML no frontend;
- o FastAPI gera o contrato automaticamente em OpenAPI: com o sistema no ar, `http://127.0.0.1:8000/docs` (backend) e `http://127.0.0.1:5001/docs` (qualquer serviço) mostram todos os endpoints e esquemas, e permitem testá-los;
- os códigos de status HTTP (200, 502, 503, 504) carregam a semântica da falha, o que o retry e o circuit breaker usam para decidir.

A comunicação é real entre processos independentes: o frontend chama o backend pela rede, e o backend chama cada serviço pela rede (`httpx`).

---

## 1. Serviços de supermercado (portas 5001–5004)

Os quatro expõem exatamente o mesmo contrato.

### `GET /api/produtos?nome={termo}&limite={n}`

Busca produtos. `limite` vai de 1 a 50 (padrão 20).

**200 OK**

```json
{
  "servico": "Carrefour",
  "servico_id": "carrefour",
  "termo": "arroz",
  "status": "sucesso",
  "origem": "ao_vivo",
  "tempo_ms": 903.4,
  "total": 2,
  "produtos": [
    {
      "id": "87",
      "nome": "Arroz Branco Longo-fino Tipo 1 Prato Fino 1 Kg",
      "marca": "Prato Fino",
      "preco": 5.29,
      "preco_original": 6.29,
      "disponivel": true,
      "imagem": "https://carrefourbrfood.vtexassets.com/arquivos/ids/211783/3142248_1.jpg",
      "url": "https://mercado.carrefour.com.br/arroz-branco-longofino-tipo-1-prato-fino-1-kg-3142248/p"
    }
  ]
}
```

| Campo | Significado |
|---|---|
| `origem` | `ao_vivo` (consultou a API real agora), `cache` (resposta da API real guardada há menos de 5 min), `snapshot` (cópia local, usada quando a API real falha ou no modo offline) |
| `preco` | preço atual para 1 unidade, em R$ |
| `preco_original` | preço "de" quando há promoção; `null` se não há |
| `tempo_ms` | tempo de processamento dentro do serviço |

**Erros**

| HTTP | Quando | Corpo |
|---|---|---|
| 503 | falha simulada `indisponivel` | `{"servico": "Carrefour", "servico_id": "carrefour", "status": "indisponivel", "erro": "serviço indisponível (falha simulada)"}` |
| 500 | falha simulada `intermitente` | `{"status": "erro", "erro": "erro interno intermitente (falha simulada)", ...}` |
| 502 | a API real falhou e não há snapshot | `{"status": "erro", "erro": "API do Carrefour falhou: ConnectTimeout", ...}` |
| 422 | parâmetro inválido (ex.: `nome` vazio) | erro de validação do FastAPI |
| — | falha simulada `sem_resposta` | a conexão fica aberta e nada é respondido |

### `GET /health`

`200 {"servico_id": "carrefour", "status": "ok", "fonte": "auto"}`. Sujeito às falhas simuladas (responde 503 se o serviço estiver "fora do ar").

### `GET /admin/falhas`

Configuração atual de falhas e contadores. **Não** é afetada pelas falhas simuladas, por isso o backend a usa para saber se o processo está no ar.

```json
{
  "servico_id": "carrefour",
  "falha": {"modo": "normal", "atraso_ms": 0, "taxa_erro": 0.5, "duracao_s": null, "restante_s": null},
  "estatisticas": {"requisicoes": 42, "falhas_simuladas": 6, "erros_upstream": 0}
}
```

### `PUT /admin/falhas`

Liga uma falha simulada. Corpo:

```json
{"modo": "indisponivel", "atraso_ms": 0, "taxa_erro": 0.5, "duracao_s": 20}
```

| Campo | Valores |
|---|---|
| `modo` | `normal`, `indisponivel` (HTTP 503), `sem_resposta` (não responde), `intermitente` (HTTP 500 com probabilidade `taxa_erro`) |
| `atraso_ms` | 0 a 120000: atraso artificial somado a qualquer modo |
| `duracao_s` | opcional: a falha expira sozinha depois desse tempo (indisponibilidade temporária + recuperação) |

### `DELETE /admin/falhas`

Volta ao funcionamento normal.

### `DELETE /admin/cache`

Esvazia o cache de respostas da API real (usado no experimento 1).

---

## 2. Backend (porta 8000)

### `GET /api/busca?termo={t}&limite={n}&ordenar={campo}&fallback={bool}&servicos={ids}`

| Parâmetro | Padrão | Descrição |
|---|---|---|
| `termo` | — | produto procurado (1 a 80 caracteres) |
| `limite` | 10 | produtos pedidos a cada supermercado (1 a 30) |
| `ordenar` | `preco` | `preco`, `preco_unitario` (R$/kg ou R$/L), `mercado`, `nome` |
| `fallback` | `true` | se um serviço falhar, usar o último resultado bom dele (até 10 min) |
| `servicos` | todos | lista separada por vírgula, ex.: `atacadao,mateus` |

**200 OK** — sempre 200, mesmo com serviços falhando: a falha de um serviço é informação, não erro da busca.

```json
{
  "id_requisicao": "b0350ac0",
  "termo": "arroz 5kg",
  "data_hora": "2026-12-07T15:31:57",
  "tempo_total_ms": 812.4,
  "resumo": {
    "servicos_consultados": 4,
    "responderam": 3,
    "falharam": 1,
    "parcial": true,
    "com_fallback": 0,
    "total_produtos": 30
  },
  "servicos": [
    {"id": "atacadao", "nome": "Atacadão", "status": "sucesso", "tempo_ms": 806.1, "tentativas": 1,
     "circuito": "fechado", "origem": "ao_vivo", "total": 10, "mensagem": null, "http_status": 200, "fallback": null},
    {"id": "carrefour", "nome": "Carrefour", "status": "indisponivel", "tempo_ms": 646.0, "tentativas": 3,
     "circuito": "fechado", "origem": null, "total": 0, "mensagem": "falha de conexão: ConnectError",
     "http_status": null, "fallback": null}
  ],
  "produtos": [
    {"id": "...", "nome": "Arroz Parboilizado Tipo 1 Qualitá Pacote 5kg", "marca": "Qualitá", "preco": 19.49,
     "preco_original": null, "disponivel": true, "imagem": "...", "url": "...",
     "servico_id": "paodeacucar", "mercado": "Pão de Açúcar", "preco_unitario": 3.9, "unidade_medida": "kg"}
  ],
  "melhor_oferta": {"...": "o produto disponível mais barato"},
  "por_mercado": {
    "atacadao": {"mercado": "Atacadão", "quantidade": 10, "menor_preco": 21.89, "preco_medio": 27.4}
  }
}
```

`servicos[].status`:

| Status | Significado |
|---|---|
| `sucesso` | respondeu dentro do prazo |
| `timeout` | não respondeu em 5 s |
| `indisponivel` | conexão recusada ou HTTP 503 (após as novas tentativas) |
| `erro` | outro erro HTTP ou resposta inválida |
| `circuito_aberto` | o circuit breaker bloqueou a chamada (o serviço não foi chamado) |

Quando `fallback` não é `null`, `produtos` traz os dados salvos: `{"origem": "cache_backend", "salvo_em": "2026-12-07T15:30:02", "idade_s": 115}`.

### `GET /api/servicos`

Situação de cada serviço: se o processo está no ar (`processo`: `no_ar`/`fora_do_ar`), a falha simulada ativa e o estado do circuit breaker.

```json
[{
  "id": "carrefour", "nome": "Carrefour", "cor": "#1e5bc6", "url": "http://127.0.0.1:5002",
  "processo": "no_ar",
  "falha": {"modo": "indisponivel", "atraso_ms": 0, "taxa_erro": 0.5, "duracao_s": null, "restante_s": null},
  "estatisticas_servico": {"requisicoes": 9, "falhas_simuladas": 9, "erros_upstream": 0},
  "circuito": {
    "estado": "aberto", "falhas_seguidas": 3, "limite_falhas": 3, "tempo_aberto_s": 15.0,
    "proximo_teste_em_s": 11.2, "chamadas_bloqueadas": 2, "vezes_aberto": 1,
    "historico": [{"instante": 1796668365.2, "de": "fechado", "para": "aberto", "motivo": "3 falhas seguidas (...)"}]
  }
}]
```

### `PUT /api/servicos/{id}/falhas` e `DELETE /api/servicos/{id}/falhas`

Repassam a configuração para `PUT/DELETE /admin/falhas` do serviço. Assim o frontend controla as falhas sem falar direto com os serviços. Se o processo do serviço estiver fora do ar, respondem 502.

### `POST /api/servicos/{id}/circuito/reset`

Fecha o disjuntor manualmente.

### `GET /api/eventos?desde={seq}&limite={n}&servico={id}`

Registro de chamadas (seção 6.6). Tipos de evento:

```json
{"seq": 812, "data_hora": "2026-12-07T15:32:40.517", "tipo": "chamada", "servico": "carrefour",
 "id_requisicao": "9f1c2a7d", "termo": "café 500g", "tentativa": 1, "resultado": "erro_http",
 "tempo_ms": 17.2, "http_status": 503, "erro": "serviço indisponível (falha simulada)",
 "circuito": "fechado", "disponivel": false}
{"seq": 813, "tipo": "retry", "servico": "carrefour", "proxima_tentativa": 2, "espera_ms": 221, "motivo": "..."}
{"seq": 820, "tipo": "circuito", "servico": "carrefour", "de": "fechado", "para": "aberto", "motivo": "3 falhas seguidas (...)"}
{"seq": 821, "tipo": "fallback", "servico": "carrefour", "motivo": "indisponivel", "idade_s": 37}
{"seq": 822, "tipo": "busca", "servico": null, "termo": "café 500g", "tempo_ms": 718.4, "responderam": 3, "falharam": ["carrefour"]}
{"seq": 830, "tipo": "simulacao", "servico": "carrefour", "acao": "PUT", "config": {"modo": "indisponivel"}}
```

Os mesmos eventos são gravados, um por linha, em `logs/eventos.jsonl`. `DELETE /api/eventos` limpa a memória (o arquivo é mantido).

### `GET /api/metricas`

Resumo por serviço dos eventos em memória: tentativas, sucessos, timeouts, erros, retries, aberturas do circuito, tempo médio e p95.

### `GET /api/config` e `GET /health`

Parâmetros de tolerância a falhas em uso, e verificação de que o backend está no ar.
