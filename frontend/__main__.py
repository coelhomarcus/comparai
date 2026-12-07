"""``python -m frontend`` – serve a interface Web (arquivos estáticos) em um processo próprio.

O frontend é independente do backend: só HTML, CSS e JavaScript, que falam com
o backend via REST/JSON (``http://<host>:8000`` por padrão, ou ``?backend=URL``).
"""

from __future__ import annotations

import argparse
import functools
import socketserver
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from common import settings

PUBLIC = Path(__file__).resolve().parent / "public"


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002 - silencioso
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        # O HTTPServer padrão chama socket.getfqdn(), que faz uma consulta DNS
        # reversa e pode travar por vários segundos em algumas redes.
        socketserver.TCPServer.server_bind(self)
        host, porta = self.server_address[:2]
        self.server_name, self.server_port = str(host), porta


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor estático do frontend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--porta", type=int, default=settings.FRONTEND_PORT)
    args = parser.parse_args()
    servidor = Servidor((args.host, args.porta), functools.partial(Handler, directory=str(PUBLIC)))
    print(f"Frontend em http://{args.host}:{args.porta}", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
