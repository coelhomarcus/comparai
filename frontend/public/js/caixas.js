// Os 4 mercados como caixas de supermercado: a luz mostra o estado do
// circuit breaker e o painel "Simular falha" controla a falha do serviço.

import { api } from "./api.js";
import { MODOS, STATUS, tempo } from "./formato.js";

const lista = document.getElementById("lista-caixas");
const modelo = document.getElementById("tpl-caixa");
const caixas = new Map(); // id -> { no, ultimo, estado }

function criar(servico, numero) {
  const no = modelo.content.firstElementChild.cloneNode(true);
  no.style.setProperty("--cor-mercado", servico.cor);
  no.querySelector(".caixa-numero").textContent = numero;
  no.querySelector(".caixa-nome").textContent = servico.nome;

  const slider = no.querySelector(".atraso input");
  const saida = no.querySelector(".atraso output");
  const temporaria = no.querySelector(".temporaria input");
  const caixa = { no, ultimo: null, estado: servico, ocupado: false };

  async function aplicar(modo) {
    const atraso = Number(slider.value);
    caixa.ocupado = true;
    try {
      if (modo === "normal" && atraso === 0) {
        await api.removerFalha(servico.id);
      } else {
        await api.configurarFalha(servico.id, {
          modo,
          atraso_ms: atraso,
          duracao_s: temporaria.checked ? 20 : null,
        });
      }
    } catch (erro) {
      no.querySelector(".caixa-detalhe").textContent = erro.message;
    } finally {
      caixa.ocupado = false;
      document.dispatchEvent(new Event("atualizar-servicos"));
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
    await api.resetarCircuito(servico.id);
    document.dispatchEvent(new Event("atualizar-servicos"));
  });

  lista.append(no);
  caixas.set(servico.id, caixa);
  return caixa;
}

function descrever(caixa) {
  const s = caixa.estado;
  const c = s.circuito;
  const falha = s.falha;
  const ultimo = caixa.ultimo;

  if (s.processo === "fora_do_ar") {
    return { luz: "fora", estado: "Processo fora do ar", classe: "ruim", detalhe: `nada escutando em ${s.url}` };
  }
  if (c.estado === "aberto") {
    return {
      luz: "aberto",
      estado: "Bloqueado pelo disjuntor",
      classe: "ruim",
      detalhe: `novo teste em ${Math.ceil(c.proximo_teste_em_s)} s (${c.chamadas_bloqueadas} chamadas evitadas)`,
    };
  }
  if (c.estado === "meio_aberto") {
    return { luz: "meio_aberto", estado: "Testando recuperação", classe: "alerta", detalhe: "a próxima busca é o teste" };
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
  if (ultimo) {
    partes.push(`última busca: ${STATUS[ultimo.status]} em ${tempo(ultimo.tempo_ms)}`);
  }
  if (c.falhas_seguidas > 0) partes.push(`${c.falhas_seguidas}/${c.limite_falhas} falhas seguidas`);
  return {
    luz: "fechado",
    estado: simulada ? "Respondendo com falha simulada" : "Respondendo",
    classe: simulada ? "alerta" : "",
    detalhe: partes.join(", "),
  };
}

function desenhar(caixa) {
  const { no, estado: s } = caixa;
  const d = descrever(caixa);
  no.querySelector(".luz").className = `luz luz-${d.luz}`;
  const estado = no.querySelector(".caixa-estado");
  estado.textContent = d.estado;
  estado.className = `caixa-estado ${d.classe}`;
  no.querySelector(".caixa-detalhe").textContent = d.detalhe;

  // Sincroniza os controles com o estado real do serviço (sem atrapalhar quem está mexendo).
  const modo = s.falha?.modo ?? "normal";
  no.querySelectorAll(".modos button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modo === modo)));
  const slider = no.querySelector(".atraso input");
  if (s.falha && document.activeElement !== slider && !caixa.ocupado) {
    slider.value = s.falha.atraso_ms;
    no.querySelector(".atraso output").textContent = tempo(s.falha.atraso_ms);
  }
  no.querySelectorAll(".caixa-controles button, .caixa-controles input").forEach((c) => {
    if (!c.classList.contains("resetar-circuito")) c.disabled = s.processo === "fora_do_ar";
  });
}

export function atualizarServicos(servicos) {
  servicos.forEach((s, i) => {
    const caixa = caixas.get(s.id) || criar(s, i + 1);
    caixa.estado = s;
    desenhar(caixa);
  });
}

export function registrarBusca(resultado) {
  for (const s of resultado.servicos) {
    const caixa = caixas.get(s.id);
    if (!caixa) continue;
    caixa.ultimo = s;
    desenhar(caixa);
  }
}

export function corDe(id) {
  return caixas.get(id)?.estado.cor;
}
