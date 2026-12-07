import { api } from "./api.js";
import { definirMercados, mostrarConsultando, mostrarErro, mostrarResultado } from "./resultados.js";

const form = document.getElementById("busca");
const campo = document.getElementById("termo");
const ordenar = document.getElementById("ordenar");
const botao = document.getElementById("botao-buscar");
const rotulo = botao.querySelector("span");
let ultimoTermo = null;

async function buscar(termo) {
  ultimoTermo = termo;
  botao.disabled = true;
  rotulo.textContent = "Buscando…";
  mostrarConsultando();
  try {
    mostrarResultado(await api.buscar(termo, ordenar.value));
  } catch (erro) {
    mostrarErro(erro.message);
  } finally {
    botao.disabled = false;
    rotulo.textContent = "Buscar";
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
    const termo = b.dataset.termo || b.textContent.trim();
    campo.value = termo;
    buscar(termo);
  }),
);

api
  .mercados()
  .then(definirMercados)
  .catch((erro) => mostrarErro(erro.message));
