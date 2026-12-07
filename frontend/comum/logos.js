// Logos dos supermercados, tirados dos próprios sites (cabeçalho de cada loja).
// "simbolo" é a marca pequena, para etiquetas e abas; "completo" é o logo com o
// nome, quando o supermercado tem um (Atacadão e Carrefour usam só o símbolo).

import { el } from "./formato.js";

const PASTA = "/comum/logos";

export const LOGOS = {
  atacadao: { simbolo: `${PASTA}/atacadao.svg`, completo: null },
  carrefour: { simbolo: `${PASTA}/carrefour.svg`, completo: null },
  mateus: { simbolo: `${PASTA}/mateus-simbolo.svg`, completo: `${PASTA}/mateus.svg` },
  paodeacucar: { simbolo: `${PASTA}/paodeacucar-simbolo.png`, completo: `${PASTA}/paodeacucar.png` },
};

/** Símbolo do supermercado (decorativo: o nome sempre aparece ao lado). */
export function simbolo(id, classe = "simbolo") {
  const logo = LOGOS[id];
  return logo ? el("img", { class: classe, src: logo.simbolo, alt: "", "aria-hidden": "true" }) : null;
}

/** Símbolo seguido do nome, igual para todos os supermercados. */
export function comNome(id, nome, classe = "logo-mercado") {
  return el("span", { class: classe }, simbolo(id), el("span", { class: `${classe}-nome` }, nome));
}

/** Logo completo; sem um, o símbolo seguido do nome. */
export function logoCompleto(id, nome, classe = "logo-mercado") {
  const logo = LOGOS[id];
  if (logo?.completo) return el("img", { class: `${classe} ${classe}-imagem`, src: logo.completo, alt: nome });
  return comNome(id, nome, classe);
}
