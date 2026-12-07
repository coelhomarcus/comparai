"""Formato das mensagens JSON trocadas entre os serviços e o backend."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Produto(BaseModel):
    """Produto normalizado: o mesmo formato para todos os supermercados."""

    id: str
    nome: str
    marca: str | None = None
    preco: float = Field(description="Preço atual (R$) para 1 unidade")
    preco_original: float | None = Field(
        default=None, description="Preço sem desconto, quando há promoção"
    )
    disponivel: bool = True
    imagem: str | None = None
    url: str | None = Field(default=None, description="Página do produto no site do supermercado")
    quantidade: float | None = Field(
        default=None, description="Quanto o preço compra, em kg ou L, quando a API informa (ex.: 0.5)"
    )
    unidade_medida: Literal["kg", "L"] | None = Field(default=None, description="Unidade de `quantidade`")
    preco_unitario: float | None = Field(
        default=None, description="Preço por kg ou L informado pela API (produtos vendidos a granel)"
    )
    peso_variavel: bool = Field(
        default=False, description="Vendido por peso: o valor final depende do que for pesado"
    )


Origem = Literal["ao_vivo", "cache", "snapshot"]


class RespostaProdutos(BaseModel):
    """Resposta de ``GET /api/produtos`` de um serviço de supermercado."""

    servico: str
    servico_id: str
    termo: str
    status: Literal["sucesso"] = "sucesso"
    origem: Origem
    tempo_ms: float
    total: int
    produtos: list[Produto]


class RespostaErro(BaseModel):
    """Corpo das respostas de erro (HTTP 4xx/5xx) de um serviço."""

    servico: str
    servico_id: str
    status: Literal["indisponivel", "erro"]
    erro: str


ModoFalha = Literal["normal", "indisponivel", "sem_resposta", "intermitente"]


class ConfigFalha(BaseModel):
    """Configuração da simulação de falhas de um serviço."""

    modo: ModoFalha = "normal"
    atraso_ms: int = Field(default=0, ge=0, le=120_000)
    taxa_erro: float = Field(default=0.5, ge=0.0, le=1.0)
    duracao_s: float | None = Field(
        default=None,
        gt=0,
        description="Se informado, a falha dura esse tempo e o serviço volta ao normal sozinho",
    )
