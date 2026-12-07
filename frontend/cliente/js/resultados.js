// Resultado da busca para o cliente: o que cada supermercado respondeu (abas de
// filtro), aviso de resultado parcial em linguagem simples, melhor oferta e a
// vitrine de produtos.

import { el, hora, preco, tempo } from "/comum/formato.js";
import { comNome, simbolo } from "/comum/logos.js";

const abas = document.getElementById("mercados");
const rodape = document.getElementById("lista-rodape");
const logosBoasVindas = document.getElementById("logos-mercados");
const aviso = document.getElementById("aviso");
const melhor = document.getElementById("melhor");
const vazio = document.getElementById("vazio");
const barra = document.getElementById("barra-lista");
const contagem = document.getElementById("contagem");
const lista = document.getElementById("produtos");

// Como cada falha aparece para o cliente (sem jargão técnico).
const MOTIVO = {
  timeout: "demorou demais para responder",
  indisponivel: "está fora do ar",
  erro: "teve um problema",
  circuito_aberto: "está temporariamente indisponível",
};

let mercados = [];
let resultado = null;
let filtro = null; // id do supermercado escolhido nas abas, ou null para todos

const reais = (valor) => `R$ ${preco(valor)}`;
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const decimal = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });

// "600 g", "1,1 kg", "350 ml", "2 L": quanto o preço compra.
function tamanho(quantidade, unidade) {
  if (quantidade < 1) {
    const pequeno = unidade === "kg" ? "g" : "ml";
    return `${Math.round((quantidade * 1000) / 10) * 10} ${pequeno}`;
  }
  return `${decimal.format(quantidade)} ${unidade}`;
}

// Linha abaixo do preço: preço por kg/L e, nos produtos pesados, o peso aproximado.
function linhaUnidade(p) {
  const porMedida = p.preco_unitario ? `${reais(p.preco_unitario)} por ${p.unidade_medida}` : null;
  if (!p.peso_variavel) return porMedida;
  const peso = p.quantidade ? `Aprox. ${tamanho(p.quantidade, p.unidade_medida || "kg")}` : "Peso variável";
  return porMedida ? `${peso}, ${porMedida}` : peso;
}
const corDe = (id) => mercados.find((m) => m.id === id)?.cor || "#888";

// ---------- abas dos supermercados ----------

function aba(id, nome, detalhe, { cor = null, classe = "", desativada = false } = {}) {
  const ativa = filtro === id;
  return el(
    "li",
    {},
    el(
      "button",
      {
        type: "button",
        class: `aba ${classe}`,
        style: cor ? `--cor-mercado:${cor}` : null,
        "aria-pressed": String(ativa),
        disabled: desativada,
        "data-id": id ?? "",
      },
      id ? el("span", { class: "aba-logo" }, simbolo(id)) : null,
      el("span", { class: "aba-texto" }, el("b", {}, nome), detalhe ? el("small", {}, detalhe) : null),
    ),
  );
}

function desenharAbas(estado) {
  if (!resultado || estado === "consultando") {
    abas.replaceChildren(
      aba(null, "Todos", estado === "consultando" ? "consultando…" : null),
      ...mercados.map((m) => aba(m.id, m.nome, estado === "consultando" ? "consultando…" : null, { cor: m.cor })),
    );
    return;
  }
  const r = resultado;
  abas.replaceChildren(
    aba(null, "Todos", plural(r.produtos.length, "produto", "produtos")),
    ...r.servicos.map((s) => {
      const resumo = r.por_mercado[s.id];
      const opcoes = { cor: s.cor };
      if (s.fallback) return aba(s.id, s.nome, `preços salvos às ${hora(s.fallback.salvo_em)}`, { ...opcoes, classe: "salvo" });
      if (s.status !== "sucesso") return aba(s.id, s.nome, "não respondeu", { ...opcoes, classe: "falhou", desativada: true });
      if (!resumo) return aba(s.id, s.nome, "nada encontrado", { ...opcoes, desativada: true });
      return aba(s.id, s.nome, `${plural(resumo.quantidade, "produto", "produtos")}, desde ${reais(resumo.menor_preco)}`, opcoes);
    }),
  );
}

abas.addEventListener("click", (e) => {
  const botao = e.target.closest("button.aba");
  if (!botao || !resultado) return;
  filtro = botao.dataset.id || null;
  desenharAbas();
  desenharProdutos();
});

// ---------- aviso de resultado parcial ----------

function desenharAviso() {
  const r = resultado;
  const falhas = r.servicos.filter((s) => s.status !== "sucesso");
  if (!falhas.length) {
    aviso.hidden = true;
    return;
  }
  const nenhum = r.resumo.responderam === 0 && !falhas.some((s) => s.fallback);
  aviso.className = `aviso${nenhum ? " erro" : ""}`;
  aviso.replaceChildren(
    el(
      "strong",
      {},
      nenhum
        ? "Nenhum supermercado respondeu agora. Tente de novo em alguns instantes."
        : `Mostrando preços de ${r.resumo.responderam} de ${r.resumo.servicos_consultados} supermercados.`,
    ),
    el(
      "ul",
      {},
      falhas.map((s) =>
        el(
          "li",
          {},
          `O ${s.nome} ${MOTIVO[s.status]}`,
          s.fallback
            ? `; mostramos os últimos preços dele, consultados às ${hora(s.fallback.salvo_em)}.`
            : "; os produtos dele ficaram de fora desta busca.",
        ),
      ),
    ),
  );
  aviso.hidden = false;
}

// ---------- melhor oferta ----------

function foto(p, classe) {
  return p.imagem
    ? el("img", { class: classe, src: p.imagem, alt: "", loading: "lazy", referrerpolicy: "no-referrer" })
    : el("span", { class: `${classe} sem-foto`, "aria-hidden": "true" });
}

function linkMercado(p, classe) {
  return p.url ? el("a", { class: classe, href: p.url, target: "_blank", rel: "noopener" }, `Ver no ${p.mercado}`) : null;
}

function desenharMelhor() {
  const r = resultado;
  const m = r.melhor_oferta;
  melhor.hidden = !m;
  if (!m) return;
  melhor.style.setProperty("--cor-mercado", corDe(m.servico_id));
  melhor.replaceChildren(
    el("div", { class: "melhor-foto" }, foto(m, "")),
    el(
      "div",
      { class: "melhor-texto" },
      el("p", { class: "melhor-chamada" }, `Menor preço para "${r.termo}"`),
      el("h2", {}, m.nome),
      el(
        "p",
        { class: "melhor-onde" },
        el("span", { class: "pilula" }, simbolo(m.servico_id), m.mercado),
        linhaUnidade(m) ? ` ${linhaUnidade(m)}` : "",
      ),
    ),
    el(
      "div",
      { class: "melhor-preco" },
      el(
        "span",
        { class: "etiqueta" },
        m.preco_original ? el("span", { class: "de" }, `de ${reais(m.preco_original)}`) : null,
        el("span", { class: "valor" }, el("small", {}, "R$"), preco(m.preco)),
      ),
      linkMercado(m, "botao-mercado"),
    ),
  );
}

// ---------- vitrine ----------

function desconto(p) {
  if (!p.preco_original || p.preco_original <= p.preco) return null;
  const pct = Math.round((1 - p.preco / p.preco_original) * 100);
  return pct > 0 ? pct : null;
}

function cartao(p, { salvo, maisBarato }) {
  const pct = desconto(p);
  return el(
    "li",
    {
      class: `produto${p.disponivel ? "" : " indisponivel"}${maisBarato ? " mais-barato" : ""}`,
      style: `--cor-mercado:${corDe(p.servico_id)}`,
    },
    el(
      "div",
      { class: "produto-vitrine" },
      foto(p, "produto-foto"),
      el(
        "div",
        { class: "selos" },
        maisBarato ? el("span", { class: "selo selo-melhor" }, "Mais barato") : null,
        pct ? el("span", { class: "selo selo-oferta" }, `${pct}% OFF`) : null,
      ),
      el("span", { class: "pilula produto-mercado" }, simbolo(p.servico_id), p.mercado),
    ),
    el(
      "div",
      { class: "produto-info" },
      p.marca ? el("p", { class: "produto-marca" }, p.marca) : null,
      el("h3", { class: "produto-nome", title: p.nome }, p.nome),
      el(
        "div",
        { class: "produto-preco" },
        pct ? el("s", { class: "de" }, reais(p.preco_original)) : null,
        el("p", { class: "por" }, el("small", {}, "R$ "), preco(p.preco)),
        linhaUnidade(p) ? el("p", { class: "unitario" }, linhaUnidade(p)) : null,
      ),
      !p.disponivel || salvo
        ? el(
            "p",
            { class: "avisos-produto" },
            p.disponivel ? null : el("span", {}, "Sem estoque"),
            salvo ? el("span", {}, "Preço salvo") : null,
          )
        : null,
    ),
    linkMercado(p, "botao-mercado"),
  );
}

function desenharProdutos() {
  const r = resultado;
  const salvos = new Set(r.servicos.filter((s) => s.fallback).map((s) => s.id));
  const visiveis = filtro ? r.produtos.filter((p) => p.servico_id === filtro) : r.produtos;
  const m = r.melhor_oferta;
  const ehMelhor = (p) => m && p.id === m.id && p.servico_id === m.servico_id;

  barra.hidden = !r.produtos.length;
  contagem.replaceChildren(
    el("b", {}, plural(visiveis.length, "produto encontrado", "produtos encontrados")),
    ` para "${r.termo}"`,
    filtro ? ` no ${visiveis[0]?.mercado ?? ""}` : "",
    el("small", {}, ` em ${tempo(r.tempo_total_ms)}`),
  );

  if (!r.produtos.length) {
    lista.replaceChildren(
      el(
        "li",
        { class: "nada" },
        el("b", {}, `Nada encontrado para "${r.termo}".`),
        " Tente um nome mais curto, como \"arroz\" ou \"café\".",
      ),
    );
    return;
  }
  lista.replaceChildren(...visiveis.map((p) => cartao(p, { salvo: salvos.has(p.servico_id), maisBarato: ehMelhor(p) })));
}

// ---------- entrada ----------

export function definirMercados(lista) {
  mercados = lista;
  rodape.replaceChildren(
    ...lista.map((m) => el("li", {}, comNome(m.id, m.nome))),
  );
  // Trilho de preços da foto de boas-vindas: símbolo e nome de cada supermercado.
  logosBoasVindas.replaceChildren(
    ...lista.map((m) => el("li", { style: `--cor-mercado:${m.cor}` }, simbolo(m.id), el("span", {}, m.nome))),
  );
  desenharAbas();
}

export function mostrarConsultando() {
  lista.classList.add("carregando");
  desenharAbas("consultando");
}

export function mostrarResultado(r) {
  resultado = r;
  mercados = r.servicos.map((s) => ({ id: s.id, nome: s.nome, cor: s.cor }));
  if (filtro && !r.produtos.some((p) => p.servico_id === filtro)) filtro = null;
  lista.classList.remove("carregando");
  vazio.hidden = true;
  desenharAbas();
  desenharAviso();
  desenharMelhor();
  desenharProdutos();
}

export function mostrarErro(mensagem) {
  lista.classList.remove("carregando");
  if (resultado) desenharAbas();
  aviso.className = "aviso erro";
  aviso.replaceChildren(el("strong", {}, "Não conseguimos fazer a busca agora."), el("p", {}, mensagem));
  aviso.hidden = false;
}
