// API pública do backend: é tudo o que o site do cliente usa.

import { pedir } from "/comum/http.js";

export const api = {
  mercados: () => pedir("/api/mercados"),
  buscar: (termo, ordenar) => pedir(`/api/busca?${new URLSearchParams({ termo, ordenar, limite: 10 })}`),
};
