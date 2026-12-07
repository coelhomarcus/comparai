"""Serviços independentes: um processo por supermercado."""

from __future__ import annotations

from importlib import import_module

from .core.adapter import MarketAdapter

_ADAPTERS = {
    "atacadao": "services.atacadao.adapter:AtacadaoAdapter",
    "carrefour": "services.carrefour.adapter:CarrefourAdapter",
    "mateus": "services.mateus.adapter:MateusAdapter",
    "paodeacucar": "services.paodeacucar.adapter:PaoDeAcucarAdapter",
}


def get_adapter(servico_id: str) -> MarketAdapter:
    modulo, classe = _ADAPTERS[servico_id].split(":")
    return getattr(import_module(modulo), classe)()
