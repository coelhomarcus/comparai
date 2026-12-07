import { api } from "./api.js";
import { atualizarServicos, registrarBusca } from "./caixas.js";
import { atualizarEventos, definirNomes, limparEventos } from "./eventos.js";
import { mostrarErro, mostrarResultado } from "./resultados.js";

const form = document.getElementById("busca");
const campo = document.getElementById("termo");
const ordenar = document.getElementById("ordenar");
const botao = document.getElementById("botao-buscar");
let timeoutMs = 5000;
let ultimoTermo = null;

async function buscar(termo) {
  ultimoTermo = termo;
  botao.disabled = true;
  botao.textContent = "Consultando…";
  try {
    const resultado = await api.buscar(termo, ordenar.value);
    mostrarResultado(resultado, timeoutMs);
    registrarBusca(resultado);
  } catch (erro) {
    mostrarErro(erro.message);
  } finally {
    botao.disabled = false;
    botao.textContent = "Comparar preços";
    sincronizar();
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const termo = campo.value.trim();
  if (termo) buscar(termo);
});
ordenar.addEventListener("change", () => ultimoTermo && buscar(ultimoTermo));
document.querySelectorAll(".sugestao").forEach((b) =>
  b.addEventListener("click", () => {
    campo.value = b.textContent;
    buscar(b.textContent);
  }),
);
document.getElementById("limpar-registro").addEventListener("click", limparEventos);

let servicosCarregados = false;
async function sincronizar() {
  try {
    const servicos = await api.servicos();
    if (!servicosCarregados) definirNomes(servicos);
    servicosCarregados = true;
    atualizarServicos(servicos);
    await atualizarEventos();
  } catch (erro) {
    if (!servicosCarregados) mostrarErro(erro.message);
  }
}
document.addEventListener("atualizar-servicos", sincronizar);

api.config().then((c) => (timeoutMs = c.timeout_s * 1000)).catch(() => {});

sincronizar();
setInterval(sincronizar, 1500);
