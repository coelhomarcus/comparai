#!/usr/bin/env python3
"""Sobe o sistema inteiro: 4 serviços + backend + site do cliente + painel, cada um no seu processo.

    python start.py                  # API real com snapshot de reserva
    python start.py --fonte snapshot # tudo offline (sem internet)

Ctrl+C encerra todos os processos.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time

from common import settings

CORES = ["\033[33m", "\033[34m", "\033[31m", "\033[32m", "\033[35m", "\033[36m"]
RESET = "\033[0m"


def _repassar_saida(nome: str, cor: str, proc: subprocess.Popen) -> None:
    assert proc.stdout is not None
    for linha in proc.stdout:
        sys.stdout.write(f"{cor}{nome:>12}{RESET} │ {linha}")
        sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fonte", choices=["auto", "ao_vivo", "snapshot"], default="auto")
    parser.add_argument("--sem-frontend", action="store_true", help="não sobe o site do cliente nem o painel")
    args = parser.parse_args()

    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    comandos: list[tuple[str, list[str]]] = [
        (sid, [sys.executable, "-m", f"services.{sid}", "--fonte", args.fonte]) for sid in settings.SERVICES
    ]
    comandos.append(("backend", [sys.executable, "-m", "backend"]))
    if not args.sem_frontend:
        comandos.append(("cliente", [sys.executable, "-m", "frontend", "cliente"]))
        comandos.append(("painel", [sys.executable, "-m", "frontend", "painel"]))

    processos: list[subprocess.Popen] = []
    for i, (nome, cmd) in enumerate(comandos):
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
            cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        processos.append(proc)
        threading.Thread(target=_repassar_saida, args=(nome, CORES[i % len(CORES)], proc), daemon=True).start()
        if nome == "backend":
            time.sleep(0.5)

    print(f"\n  Site do cliente:    http://127.0.0.1:{settings.FRONTEND_PORT}")
    print(f"  Painel de controle: http://127.0.0.1:{settings.PAINEL_PORT}")
    print(f"  Backend (API):      http://127.0.0.1:{settings.BACKEND_PORT}/docs")
    print("  Ctrl+C encerra tudo.\n", flush=True)

    def encerrar(*_: object) -> None:
        print("\nEncerrando...", flush=True)
        for p in processos:
            if p.poll() is None:
                p.terminate()
        for p in processos:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        sys.exit(0)

    signal.signal(signal.SIGINT, encerrar)
    signal.signal(signal.SIGTERM, encerrar)
    while True:
        time.sleep(1)
        for (nome, _), p in zip(comandos, processos):
            if p.poll() is not None and getattr(p, "_avisado", False) is False:
                p._avisado = True  # type: ignore[attr-defined]
                print(f"!! {nome} terminou (código {p.returncode})", flush=True)


if __name__ == "__main__":
    main()
