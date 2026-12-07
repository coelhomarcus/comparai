const reais = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const preco = (valor) => reais.format(valor);

export function tempo(ms) {
  if (ms == null) return "–";
  return ms >= 1000 ? `${(ms / 1000).toFixed(1).replace(".", ",")} s` : `${Math.round(ms)} ms`;
}

export function hora(iso) {
  const d = new Date(iso);
  return d.toLocaleTimeString("pt-BR", { hour12: false });
}

export const STATUS = {
  sucesso: "respondeu",
  timeout: "não respondeu a tempo",
  indisponivel: "fora do ar",
  erro: "respondeu com erro",
  circuito_aberto: "bloqueado pelo disjuntor",
};

export const MODOS = {
  normal: "Normal",
  indisponivel: "Fora do ar",
  sem_resposta: "Sem resposta",
  intermitente: "Instável",
};

export function el(tag, atributos = {}, ...filhos) {
  const no = document.createElement(tag);
  for (const [chave, valor] of Object.entries(atributos)) {
    if (valor == null || valor === false) continue;
    if (chave === "class") no.className = valor;
    else if (chave === "style") no.style.cssText = valor;
    else no.setAttribute(chave, valor === true ? "" : valor);
  }
  for (const filho of filhos.flat()) {
    if (filho == null || filho === false) continue;
    no.append(filho instanceof Node ? filho : document.createTextNode(String(filho)));
  }
  return no;
}
