"""Servidores estáticos das duas interfaces Web, cada uma no seu processo.

    python -m frontend cliente   # site do cliente: buscar e comparar preços (porta 8080)
    python -m frontend painel    # painel de controle: falhas, circuitos, registro (porta 8081)

As duas são só HTML, CSS e JavaScript e falam com o backend via REST/JSON
(``http://<host>:8000`` por padrão, ou ``?backend=URL``). O cliente usa apenas
a API pública (``/api/busca``, ``/api/mercados``); o painel usa a API
administrativa (``/api/admin/...``). Arquivos em ``frontend/comum/`` são
servidos às duas em ``/comum/``.
"""

from __future__ import annotations

import argparse
import functools
import socketserver
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from common import settings

RAIZ = Path(__file__).resolve().parent
APPS = {"cliente": settings.FRONTEND_PORT, "painel": settings.PAINEL_PORT}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002 - silencioso
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def translate_path(self, path: str) -> str:
        # /comum/... vem da pasta compartilhada; o resto, da pasta da interface.
        if path.startswith("/comum/"):
            return str(RAIZ / "comum" / Path(path.split("?", 1)[0]).relative_to("/comum"))
        return super().translate_path(path)


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        # O HTTPServer padrão chama socket.getfqdn(), que faz uma consulta DNS
        # reversa e pode travar por vários segundos em algumas redes.
        socketserver.TCPServer.server_bind(self)
        host, porta = self.server_address[:2]
        self.server_name, self.server_port = str(host), porta


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor estático das interfaces Web")
    parser.add_argument("app", choices=list(APPS), help="cliente ou painel")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--porta", type=int, help="padrão: 8080 (cliente) ou 8081 (painel)")
    args = parser.parse_args()
    porta = args.porta or APPS[args.app]
    pasta = RAIZ / args.app
    servidor = Servidor((args.host, porta), functools.partial(Handler, directory=str(pasta)))
    nome = "Site do cliente" if args.app == "cliente" else "Painel de controle"
    print(f"{nome} em http://{args.host}:{porta}", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
