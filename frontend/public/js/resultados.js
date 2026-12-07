// Resultado da busca: aviso de resultado parcial, tempo de cada mercado,
// melhor oferta e a lista de produtos (etiquetas de gôndola).

import { corDe } from "./caixas.js";
import { STATUS, el, hora, preco, tempo } from "./formato.js";

const aviso = document.getElementById("aviso");
const tempos = document.getElementById("tempos");
const melhor = document.getElementById("melhor");
const vazio = document.getElementById("vazio");
const lista = document.getElementById("produtos");

function etiqueta(p, grande = false) {
  return el(
    "span",
    { class: "etiqueta" },
    p.preco_original ? el("span", { class: "de" }, `de R$ ${preco(p.preco_original)}`) : null,
    el("span", { class: "valor" }, el("small", {}, "R$"), preco(p.preco)),
    p.preco_unitario && !grande
      ? el("span", { class: "unitario" }, `R$ ${preco(p.preco_unitario)}/${p.unidade_medida}`)
      : null,
  );
}

function desenharAviso(r) {
  const falhas = r.servicos.filter((s) => s.status !== "sucesso");
  if (!falhas.length) {
    aviso.hidden = true;
    return;
  }
  const todos = falhas.length === r.servicos.length && !falhas.some((s) => s.fallback);
  aviso.className = `aviso${todos ? " erro" : ""}`;
  aviso.replaceChildren(
    el(
      "strong",
      {},
      todos
        ? "Nenhum mercado respondeu."
        : `Resultado parcial: ${r.resumo.responderam} de ${r.resumo.servicos_consultados} mercados responderam.`,
    ),
    el(
      "ul",
      {},
      falhas.map((s) =>
        el(
          "li",
          {},
          `${s.nome} ${STATUS[s.status]}`,
          s.tentativas > 1 ? ` depois de ${s.tentativas} tentativas` : "",
          s.mensagem ? ` (${s.mensagem})` : "",
          s.fallback ? `. Mostrando preços salvos às ${hora(s.fallback.salvo_em)}.` : ".",
        ),
      ),
    ),
  );
  aviso.hidden = false;
}

function desenharTempos(r, timeoutMs) {
  const maior = Math.max(timeoutMs, ...r.servicos.map((s) => s.tempo_ms));
  tempos.replaceChildren(
    el(
      "div",
      { class: "tempos-titulo" },
      el("span", {}, "Tempo de resposta de cada mercado (traço = limite de espera)"),
      el("strong", {}, `busca em ${tempo(r.tempo_total_ms)}`),
    ),
    ...r.servicos.map((s) => {
      const falhou = s.status !== "sucesso";
      return el(
        "div",
        { class: "barra-linha", style: `--cor-mercado:${corDe(s.id)}` },
        el("span", {}, s.nome),
        el(
          "span",
          { class: "barra-trilho" },
          el("span", {
            class: `barra${falhou ? " falhou" : ""}`,
            style: `display:block;width:${(s.tempo_ms / maior) * 100}%`,
          }),
          el("span", { class: "barra-limite", style: `left:${(timeoutMs / maior) * 100}%` }),
        ),
        el("span", { class: `barra-valor${falhou ? " falhou" : ""}` }, falhou && s.tempo_ms === 0 ? "bloqueado" : tempo(s.tempo_ms)),
      );
    }),
  );
  tempos.hidden = false;
}

function desenharMelhor(r) {
  const m = r.melhor_oferta;
  if (!m) {
    melhor.hidden = true;
    return;
  }
  melhor.style.setProperty("--cor-mercado", corDe(m.servico_id));
  melhor.replaceChildren(
    el(
      "div",
      { class: "melhor-texto" },
      el("span", {}, `Menor preço para "${r.termo}"`),
      el("h3", {}, m.nome),
      el("span", {}, `no ${m.mercado}`, m.preco_unitario ? `, R$ ${preco(m.preco_unitario)}/${m.unidade_medida}` : ""),
    ),
    etiqueta(m, true),
  );
  melhor.hidden = false;
}

function desenharProdutos(r) {
  const deCache = new Set(r.servicos.filter((s) => s.fallback).map((s) => s.id));
  lista.replaceChildren(
    ...r.produtos.map((p) =>
      el(
        "li",
        {
          class: `produto${p.disponivel ? "" : " indisponivel"}${deCache.has(p.servico_id) ? " de-cache" : ""}`,
          style: `--cor-mercado:${corDe(p.servico_id)}`,
        },
        p.imagem
          ? el("img", { src: p.imagem, alt: "", loading: "lazy", referrerpolicy: "no-referrer" })
          : el("span", { class: "sem-foto" }),
        el(
          "div",
          {},
          el("div", { class: "produto-nome" }, p.url ? el("a", { href: p.url, target: "_blank", rel: "noopener" }, p.nome) : p.nome),
          el(
            "div",
            { class: "produto-meta" },
            el("b", {}, p.mercado),
            p.marca ? ` ${p.marca}` : "",
            p.disponivel ? null : el("span", { class: "selo" }, "sem estoque"),
            deCache.has(p.servico_id) ? el("span", { class: "selo" }, "preço salvo") : null,
          ),
        ),
        etiqueta(p),
      ),
    ),
  );
}

export function mostrarResultado(r, timeoutMs) {
  vazio.hidden = r.produtos.length > 0;
  if (!r.produtos.length) {
    vazio.replaceChildren(el("p", {}, `Nenhum produto encontrado para "${r.termo}". Tente um nome mais curto, como "arroz".`));
  }
  desenharAviso(r);
  desenharTempos(r, timeoutMs);
  desenharMelhor(r);
  desenharProdutos(r);
}

export function mostrarErro(mensagem) {
  aviso.className = "aviso erro";
  aviso.replaceChildren(el("strong", {}, "A busca não foi feita."), el("p", {}, mensagem));
  aviso.hidden = false;
}
