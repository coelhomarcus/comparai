// API administrativa do backend (/api/admin/...): usada só pelo painel.

import { pedir } from "/comum/http.js";

export const admin = {
  servicos: () => pedir("/api/admin/servicos"),
  metricas: () => pedir("/api/admin/metricas"),
  config: () => pedir("/api/admin/config"),
  configurarFalha: (id, config) =>
    pedir(`/api/admin/servicos/${id}/falhas`, { method: "PUT", body: JSON.stringify(config) }),
  removerFalha: (id) => pedir(`/api/admin/servicos/${id}/falhas`, { method: "DELETE" }),
  resetarCircuito: (id) => pedir(`/api/admin/servicos/${id}/circuito/reset`, { method: "POST" }),
  normalizarTudo: () => pedir("/api/admin/servicos/normalizar", { method: "POST" }),
  eventos: (desde) => pedir(`/api/admin/eventos?desde=${desde}&limite=300`),
  limparEventos: () => pedir("/api/admin/eventos", { method: "DELETE" }),
};

export const MODOS = {
  normal: "Normal",
  indisponivel: "Fora do ar",
  sem_resposta: "Sem resposta",
  intermitente: "Instável",
};

export const STATUS = {
  sucesso: "respondeu",
  timeout: "timeout",
  indisponivel: "indisponível",
  erro: "erro",
  circuito_aberto: "bloqueado pelo circuito",
};
