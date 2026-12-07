// Comunicação com o backend (REST/JSON). O frontend nunca fala direto com os
// serviços de supermercado: tudo passa pelo backend.

const parametro = new URLSearchParams(location.search).get("backend");
export const BACKEND = (parametro || `${location.protocol}//${location.hostname}:8000`).replace(/\/$/, "");

async function pedir(caminho, opcoes = {}) {
  let resposta;
  try {
    resposta = await fetch(BACKEND + caminho, {
      headers: { "Content-Type": "application/json" },
      ...opcoes,
    });
  } catch {
    throw new Error(`O backend não respondeu em ${BACKEND}. Verifique se ele está rodando.`);
  }
  const corpo = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    const detalhe = corpo?.detail;
    const texto = typeof detalhe === "string" ? detalhe : detalhe?.erro || `HTTP ${resposta.status}`;
    throw new Error(texto);
  }
  return corpo;
}

export const api = {
  buscar: (termo, ordenar) =>
    pedir(`/api/busca?${new URLSearchParams({ termo, ordenar, limite: 10 })}`),
  servicos: () => pedir("/api/servicos"),
  config: () => pedir("/api/config"),
  configurarFalha: (id, config) =>
    pedir(`/api/servicos/${id}/falhas`, { method: "PUT", body: JSON.stringify(config) }),
  removerFalha: (id) => pedir(`/api/servicos/${id}/falhas`, { method: "DELETE" }),
  resetarCircuito: (id) => pedir(`/api/servicos/${id}/circuito/reset`, { method: "POST" }),
  eventos: (desde) => pedir(`/api/eventos?desde=${desde}&limite=200`),
  limparEventos: () => pedir("/api/eventos", { method: "DELETE" }),
};
