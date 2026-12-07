// Registro de chamadas: espelho do log de falhas do backend (GET /api/eventos).

import { api } from "./api.js";
import { MODOS, el, tempo } from "./formato.js";

const lista = document.getElementById("eventos");
const MAXIMO = 150;
let ultimoSeq = 0;
let nomes = {};

const RESULTADOS = {
  sucesso: "respondeu",
  timeout: "timeout",
  erro_conexao: "conexão recusada",
  erro_http: "erro HTTP",
  resposta_invalida: "resposta inválida",
  circuito_aberto: "bloqueada (circuito aberto)",
};
const CIRCUITO = { fechado: "fechado", aberto: "aberto", meio_aberto: "meio-aberto" };

function descrever(e) {
  const nome = nomes[e.servico] || e.servico;
  switch (e.tipo) {
    case "chamada": {
      const classe = e.resultado === "sucesso" ? (e.tempo_ms > 2000 ? "lento" : "ok") : "falha";
      const http = e.http_status && e.resultado !== "sucesso" ? ` ${e.http_status}` : "";
      if (e.resultado === "circuito_aberto") return [classe, el("b", {}, nome), " chamada bloqueada (circuito aberto)"];
      return [classe, el("b", {}, nome), ` tentativa ${e.tentativa}: ${RESULTADOS[e.resultado]}${http} em ${tempo(e.tempo_ms)}`];
    }
    case "retry":
      return ["lento", el("b", {}, nome), ` nova tentativa em ${e.espera_ms} ms`];
    case "circuito":
      return ["circuito", el("b", {}, nome), ` circuito ${CIRCUITO[e.de]} → ${CIRCUITO[e.para]}: ${e.motivo}`];
    case "fallback":
      return ["lento", el("b", {}, nome), ` usando preços salvos há ${e.idade_s} s`];
    case "busca":
      return ["busca", el("b", {}, `Busca "${e.termo}"`), `: ${e.responderam} responderam em ${tempo(e.tempo_ms)}`];
    case "simulacao":
      return ["circuito", el("b", {}, nome), e.acao === "DELETE" ? " falha simulada removida" : ` falha simulada: ${descreverFalha(e.config)}`];
    default:
      return ["", e.tipo];
  }
}

function descreverFalha(c = {}) {
  const partes = [];
  if (c.modo && c.modo !== "normal") partes.push(MODOS[c.modo]);
  if (c.atraso_ms) partes.push(`atraso de ${tempo(c.atraso_ms)}`);
  if (c.duracao_s) partes.push(`por ${c.duracao_s} s`);
  return partes.join(", ") || "normal";
}

export function definirNomes(servicos) {
  nomes = Object.fromEntries(servicos.map((s) => [s.id, s.nome]));
}

export async function atualizarEventos() {
  const novos = await api.eventos(ultimoSeq);
  if (!novos.length) return;
  if (novos[0].seq < ultimoSeq) lista.replaceChildren(); // backend reiniciou
  ultimoSeq = novos[novos.length - 1].seq;
  for (const e of novos) {
    const [classe, ...conteudo] = descrever(e);
    lista.prepend(el("li", { class: `evento ev-${classe}` }, el("time", {}, e.data_hora.slice(11, 19)), ...conteudo));
  }
  while (lista.children.length > MAXIMO) lista.lastChild.remove();
}

export async function limparEventos() {
  await api.limparEventos();
  lista.replaceChildren();
}
