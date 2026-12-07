// Tempo de resposta de cada serviço na busca mais recente (feita por qualquer
// cliente), com o traço do timeout, e os parâmetros de tolerância a falhas.

import { el, hora, tempo } from "/comum/formato.js";
import { STATUS } from "./api.js";
import { simbolo } from "/comum/logos.js";

const alvo = document.getElementById("ultima-busca");
const config = document.getElementById("config");
let timeoutMs = 5000;
let servicos = {};

export function definirServicos(lista) {
  servicos = Object.fromEntries(lista.map((s) => [s.id, s]));
}

export function mostrarConfig(c) {
  timeoutMs = c.timeout_s * 1000;
  const itens = [
    ["Timeout por tentativa", `${c.timeout_s} s (conexão: ${c.connect_timeout_s} s)`],
    ["Prazo total por serviço", `${c.prazo_total_s} s`],
    ["Tentativas", `até ${c.retry_max_tentativas}, espera ${tempo(c.retry_espera_base_s * 1000)} dobrando (máx. ${tempo(c.retry_espera_maxima_s * 1000)})`],
    ["Circuit breaker", `abre com ${c.cb_limite_falhas} falhas seguidas, testa após ${c.cb_tempo_aberto_s} s`],
    ["Preços salvos (fallback)", `válidos por ${Math.round(c.fallback_ttl_s / 60)} min`],
  ];
  config.replaceChildren(...itens.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));
}

export function mostrarUltimaBusca(b) {
  const maior = Math.max(timeoutMs, ...b.servicos.map((s) => s.tempo_ms));
  alvo.replaceChildren(
    el(
      "div",
      { class: "ultima-titulo" },
      el("span", {}, `"${b.termo}" às ${hora(b.data_hora)} (traço = timeout)`),
      el("strong", {}, `${b.responderam} de ${b.servicos.length} em ${tempo(b.tempo_ms)}`),
    ),
    ...b.servicos.flatMap((s) => {
      const info = servicos[s.id] || { nome: s.id, cor: "#888" };
      const falhou = s.status !== "sucesso";
      const detalhes = [STATUS[s.status]];
      if (s.tentativas > 1) detalhes.push(`${s.tentativas} tentativas`);
      if (s.fallback) detalhes.push("cliente recebeu preços salvos");
      return [
        el(
          "div",
          { class: "barra-linha", style: `--cor-mercado:${info.cor}` },
          el("span", { class: "barra-nome" }, simbolo(s.id), info.nome),
          el(
            "span",
            { class: "barra-trilho" },
            el("span", { class: `barra${falhou ? " falhou" : ""}`, style: `width:${(s.tempo_ms / maior) * 100}%` }),
            el("span", { class: "barra-limite", style: `left:${(timeoutMs / maior) * 100}%` }),
          ),
          el("span", { class: `barra-valor${falhou ? " falhou" : ""}` }, s.status === "circuito_aberto" ? "bloqueado" : tempo(s.tempo_ms)),
          falhou || s.tentativas > 1 ? el("span", { class: "barra-status" }, detalhes.join(", ")) : null,
        ),
      ];
    }),
  );
}
