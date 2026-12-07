import { DESENVOLVIMENTO } from "/comum/http.js";
import { admin } from "./api.js";
import { atualizarCaixas, registrarUltimaBusca } from "./caixas.js";
import { atualizarEventos, definirServicos as nomesEventos, limparEventos } from "./eventos.js";
import { definirServicos as nomesBusca, mostrarConfig, mostrarUltimaBusca } from "./ultima-busca.js";

const aviso = document.getElementById("aviso");
let iniciado = false;
let emAndamento = false;

async function sincronizar() {
  if (emAndamento) return;
  emAndamento = true;
  try {
    const [servicos, metricas] = await Promise.all([admin.servicos(), admin.metricas()]);
    if (!iniciado) {
      nomesEventos(servicos);
      nomesBusca(servicos);
      iniciado = true;
    }
    atualizarCaixas(servicos, metricas);
    const busca = await atualizarEventos();
    if (busca) {
      mostrarUltimaBusca(busca);
      registrarUltimaBusca(busca);
    }
    aviso.hidden = true;
  } catch (erro) {
    aviso.textContent = `${erro.message} O painel tenta de novo a cada 1,5 s.`;
    aviso.hidden = false;
  } finally {
    emAndamento = false;
  }
}

document.addEventListener("atualizar-painel", sincronizar);
document.getElementById("limpar-registro").addEventListener("click", limparEventos);
document.getElementById("normalizar").addEventListener("click", async () => {
  await admin.normalizarTudo();
  sincronizar();
});
// Em desenvolvimento o site do cliente está na porta 8080; no deploy, na raiz do domínio.
document.getElementById("link-cliente").href = DESENVOLVIMENTO
  ? `${location.protocol}//${location.hostname}:8080/${location.search}`
  : `/${location.search}`;

admin.config().then(mostrarConfig).catch(() => {});
sincronizar();
setInterval(sincronizar, 1500);
