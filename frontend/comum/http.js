// Acesso ao backend via REST/JSON, usado pelo site do cliente e pelo painel.

// Em desenvolvimento (start.py) as interfaces rodam nas portas 8080 e 8081 e o
// backend na 8000. No deploy (docker compose) tudo passa por um proxy no mesmo
// domínio, que encaminha /api ao backend: o site do cliente usa /api e o painel
// usa /painel/api, para ficar dentro da área protegida por senha do painel.
export const DESENVOLVIMENTO = ["8080", "8081"].includes(location.port);
const parametro = new URLSearchParams(location.search).get("backend");
const noPainel = location.pathname.startsWith("/painel/");
const padrao = DESENVOLVIMENTO
  ? `${location.protocol}//${location.hostname}:8000`
  : location.origin + (noPainel ? "/painel" : "");
export const BACKEND = (parametro || padrao).replace(/\/$/, "");

export async function pedir(caminho, opcoes = {}) {
  let resposta;
  try {
    resposta = await fetch(BACKEND + caminho, {
      headers: { "Content-Type": "application/json" },
      ...opcoes,
    });
  } catch {
    throw new Error(`Não foi possível falar com o servidor em ${BACKEND}.`);
  }
  const corpo = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    const detalhe = corpo?.detail;
    const texto = typeof detalhe === "string" ? detalhe : detalhe?.erro || `HTTP ${resposta.status}`;
    throw new Error(texto);
  }
  return corpo;
}
