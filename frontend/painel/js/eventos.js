// Registro de chamadas: espelho do log de falhas do backend (/api/admin/eventos).
// Também avisa o painel sobre a busca mais recente feita por qualquer cliente.

import { el, tempo } from "/comum/formato.js";
import { MODOS, admin } from "./api.js";

const lista = document.getElementById("eventos");
const filtro = document.getElementById("filtro-servico");
const MAXIMO = 300;
let ultimoSeq = 0;
let nomes = {};
let todos = [];

const RESULTADOS = {
  sucesso: "respondeu",
  timeout: "timeout",
  erro_conexao: "conexão recusada",
  erro_http: "erro HTTP",
  resposta_invalida: "resposta inválida",
};
const CIRCUITO = { fechado: "fechado", aberto: "aberto", meio_aberto: "meio-aberto" };

function descreverFalha(c = {}) {
  const partes = [];
  if (c.modo && c.modo !== "normal") partes.push(MODOS[c.modo]);
  if (c.atraso_ms) partes.push(`atraso de ${tempo(c.atraso_ms)}`);
  if (c.duracao_s) partes.push(`por ${c.duracao_s} s`);
  return partes.join(", ") || "normal";
}

function descrever(e) {
  const nome = el("b", {}, nomes[e.servico] || e.servico || "");
  switch (e.tipo) {
    case "chamada": {
      if (e.resultado === "circuito_aberto") return ["falha", nome, " chamada bloqueada (circuito aberto)"];
      const classe = e.resultado === "sucesso" ? (e.tempo_ms > 2000 ? "lento" : "ok") : "falha";
      const http = e.http_status && e.resultado !== "sucesso" ? ` ${e.http_status}` : "";
      return [classe, nome, ` tentativa ${e.tentativa}: ${RESULTADOS[e.resultado]}${http} em ${tempo(e.tempo_ms)}`];
    }
    case "retry":
      return ["lento", nome, ` nova tentativa em ${e.espera_ms} ms`];
    case "circuito":
      return ["circuito", nome, ` circuito ${CIRCUITO[e.de]} → ${CIRCUITO[e.para]}: ${e.motivo}`];
    case "fallback":
      return ["lento", nome, ` usando preços salvos há ${e.idade_s} s`];
    case "busca":
      return ["busca", el("b", {}, `Busca "${e.termo}"`), `: ${e.responderam} de ${e.servicos?.length ?? 4} responderam em ${tempo(e.tempo_ms)}`];
    case "simulacao":
      if (e.acao === "NORMALIZAR") return ["circuito", el("b", {}, "Todos os serviços"), " normalizados"];
      return ["circuito", nome, e.acao === "DELETE" ? " falha simulada removida" : ` falha simulada: ${descreverFalha(e.config)}`];
    default:
      return ["", e.tipo];
  }
}

function linha(e) {
  const [classe, ...conteudo] = descrever(e);
  return el("li", { class: `evento ev-${classe}` }, el("time", {}, e.data_hora.slice(11, 19)), ...conteudo);
}

function visivel(e) {
  return !filtro.value || e.servico === filtro.value;
}

function redesenhar() {
  lista.replaceChildren(...todos.filter(visivel).slice(-MAXIMO).reverse().map(linha));
}

export function definirServicos(servicos) {
  nomes = Object.fromEntries(servicos.map((s) => [s.id, s.nome]));
  for (const s of servicos) filtro.append(el("option", { value: s.id }, s.nome));
}

/** Busca eventos novos; devolve o último evento de busca, se houver. */
export async function atualizarEventos() {
  const novos = await admin.eventos(ultimoSeq);
  if (!novos.length) return null;
  if (novos[0].seq <= ultimoSeq) {
    todos = []; // o backend reiniciou
    lista.replaceChildren();
  }
  ultimoSeq = novos[novos.length - 1].seq;
  todos = todos.concat(novos).slice(-1000);
  for (const e of novos.filter(visivel)) lista.prepend(linha(e));
  while (lista.children.length > MAXIMO) lista.lastChild.remove();
  return [...novos].reverse().find((e) => e.tipo === "busca") || null;
}

export async function limparEventos() {
  await admin.limparEventos();
  todos = [];
  lista.replaceChildren();
}

filtro.addEventListener("change", redesenhar);
