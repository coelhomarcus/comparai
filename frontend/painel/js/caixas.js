// Um cartão por serviço: estado do processo e do circuit breaker, métricas
// e os controles de simulação de falha.

import { el, tempo } from "/comum/formato.js";
import { simbolo } from "/comum/logos.js";
import { MODOS, STATUS, admin } from "./api.js";

const lista = document.getElementById("lista-caixas");
const modelo = document.getElementById("tpl-caixa");
const caixas = new Map(); // id -> { no, estado, metricas, ultimo, ocupado }

const atualizar = () => document.dispatchEvent(new Event("atualizar-painel"));

function criar(servico, numero) {
  const no = modelo.content.firstElementChild.cloneNode(true);
  no.style.setProperty("--cor-mercado", servico.cor);
  no.querySelector(".caixa-numero").textContent = numero;
  no.querySelector(".caixa-nome").replaceChildren(simbolo(servico.id), servico.nome);

  const slider = no.querySelector(".atraso input");
  const saida = no.querySelector(".atraso output");
  const temporaria = no.querySelector(".temporaria input");
  const caixa = { no, estado: servico, metricas: null, ultimo: null, ocupado: false };

  async function aplicar(modo) {
    const atraso = Number(slider.value);
    caixa.ocupado = true;
    try {
      if (modo === "normal" && atraso === 0) {
        await admin.removerFalha(servico.id);
      } else {
        await admin.configurarFalha(servico.id, { modo, atraso_ms: atraso, duracao_s: temporaria.checked ? 20 : null });
      }
    } catch (erro) {
      no.querySelector(".caixa-detalhe").textContent = erro.message;
    } finally {
      caixa.ocupado = false;
      atualizar();
    }
  }

  no.querySelectorAll(".modos button").forEach((botao) =>
    botao.addEventListener("click", () => {
      if (botao.dataset.modo === "normal") {
        slider.value = 0;
        saida.textContent = "0 ms";
      }
      aplicar(botao.dataset.modo);
    }),
  );
  slider.addEventListener("input", () => (saida.textContent = tempo(Number(slider.value))));
  slider.addEventListener("change", () => aplicar(caixa.estado.falha?.modo || "normal"));
  no.querySelector(".resetar-circuito").addEventListener("click", async () => {
    await admin.resetarCircuito(servico.id);
    atualizar();
  });

  lista.append(no);
  caixas.set(servico.id, caixa);
  return caixa;
}

function descrever({ estado: s, ultimo }) {
  const c = s.circuito;
  const falha = s.falha;

  if (s.processo === "fora_do_ar") {
    return { luz: "fora", estado: "Processo fora do ar", classe: "ruim", detalhe: `nada escutando em ${s.url}` };
  }
  if (c.estado === "aberto") {
    return {
      luz: "aberto",
      estado: "Circuito aberto: chamadas bloqueadas",
      classe: "ruim",
      detalhe: `teste de recuperação em ${Math.ceil(c.proximo_teste_em_s)} s; ${c.falhas_seguidas} falhas seguidas`,
    };
  }
  if (c.estado === "meio_aberto") {
    return { luz: "meio_aberto", estado: "Meio-aberto: testando", classe: "alerta", detalhe: "a próxima busca é a chamada de teste" };
  }

  const simulada = falha && (falha.modo !== "normal" || falha.atraso_ms > 0);
  const partes = [];
  if (simulada) {
    const nomes = [];
    if (falha.modo !== "normal") nomes.push(MODOS[falha.modo]);
    if (falha.atraso_ms > 0) nomes.push(`atraso de ${tempo(falha.atraso_ms)}`);
    partes.push(nomes.join(" + "));
    if (falha.restante_s != null) partes.push(`volta em ${Math.ceil(falha.restante_s)} s`);
  }
  if (ultimo) partes.push(`última busca: ${STATUS[ultimo.status]} em ${tempo(ultimo.tempo_ms)}`);
  if (c.falhas_seguidas > 0) partes.push(`${c.falhas_seguidas}/${c.limite_falhas} falhas seguidas`);
  return {
    luz: "fechado",
    estado: simulada ? "No ar, com falha simulada" : "No ar, circuito fechado",
    classe: simulada ? "alerta" : "",
    detalhe: partes.join("; "),
  };
}

function desenharMetricas(caixa) {
  const m = caixa.metricas || {};
  const c = caixa.estado.circuito;
  const pct = m.taxa_sucesso != null ? `${Math.round(m.taxa_sucesso * 100)} %` : "–";
  const itens = [
    ["Tentativas", m.tentativas ?? 0],
    ["Sucesso", pct],
    ["Tempo médio", tempo(m.tempo_medio_ms)],
    ["p95", tempo(m.tempo_p95_ms)],
    ["Novas tentativas", m.retries ?? 0],
    ["Bloqueadas", c.chamadas_bloqueadas],
  ];
  caixa.no.querySelector(".metricas").replaceChildren(
    ...itens.map(([nome, valor]) => el("div", {}, el("dt", {}, nome), el("dd", {}, valor))),
  );
}

function desenhar(caixa) {
  const { no, estado: s } = caixa;
  const d = descrever(caixa);
  no.querySelector(".luz").className = `luz luz-${d.luz}`;
  const estado = no.querySelector(".caixa-estado");
  estado.textContent = d.estado;
  estado.className = `caixa-estado ${d.classe}`;
  no.querySelector(".caixa-detalhe").textContent = d.detalhe;
  desenharMetricas(caixa);

  // Sincroniza os controles com o estado real (sem atrapalhar quem está mexendo).
  const modo = s.falha?.modo ?? "normal";
  no.querySelectorAll(".modos button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modo === modo)));
  const slider = no.querySelector(".atraso input");
  if (s.falha && document.activeElement !== slider && !caixa.ocupado) {
    slider.value = s.falha.atraso_ms;
    no.querySelector(".atraso output").textContent = tempo(s.falha.atraso_ms);
  }
  no.querySelectorAll(".controles button, .controles input").forEach((c) => {
    if (!c.classList.contains("resetar-circuito")) c.disabled = s.processo === "fora_do_ar";
  });
}

export function atualizarCaixas(servicos, metricas) {
  servicos.forEach((s, i) => {
    const caixa = caixas.get(s.id) || criar(s, i + 1);
    caixa.estado = s;
    caixa.metricas = metricas[s.id] || null;
    desenhar(caixa);
  });
}

export function registrarUltimaBusca(busca) {
  for (const s of busca.servicos || []) {
    const caixa = caixas.get(s.id);
    if (caixa) {
      caixa.ultimo = s;
      desenhar(caixa);
    }
  }
}
