"""Rotas REST do backend."""

from . import busca, eventos, servicos

routers = [busca.router, servicos.router, eventos.router]
