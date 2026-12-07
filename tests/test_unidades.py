"""Testes das peças isoladas: retry, falhas simuladas, consolidação e adapters."""

import random

import pytest

from backend.consolidation import consolidar, extrair_medida
from backend.resilience import RetryPolicy
from services.atacadao.adapter import AtacadaoAdapter
from services.carrefour.adapter import CarrefourAdapter
from services.carrefour.turbo_stream import decode
from services.core.faults import FalhaSimulada, FaultInjector
from services.core.models import ConfigFalha
from services.core.snapshot import Snapshot
from services.mateus.adapter import MateusAdapter
from services.paodeacucar.adapter import PaoDeAcucarAdapter

# ------------------------------------------------------------------ retry


@pytest.mark.parametrize(
    ("tipo", "status", "esperado"),
    [
        ("erro_conexao", None, True),
        ("erro_http", 503, True),
        ("erro_http", 500, True),
        ("erro_http", 404, False),
        ("timeout", None, False),
        ("resposta_invalida", 200, False),
    ],
)
def test_retry_so_repete_falhas_transitorias(tipo, status, esperado):
    assert RetryPolicy().deve_repetir(tipo, status, tentativa=1) is esperado


def test_retry_respeita_maximo_de_tentativas():
    politica = RetryPolicy(max_tentativas=3)
    assert politica.deve_repetir("erro_conexao", None, 2)
    assert not politica.deve_repetir("erro_conexao", None, 3)


def test_retry_espera_exponencial_com_teto():
    politica = RetryPolicy(espera_base_s=0.2, espera_maxima_s=0.5, jitter=0)
    assert [politica.espera(t) for t in (1, 2, 3, 4)] == [0.2, 0.4, 0.5, 0.5]
    com_jitter = RetryPolicy(jitter=0.25).espera(1, random.Random(1))
    assert 0.15 <= com_jitter <= 0.25


# ------------------------------------------------------------------ falhas simuladas


async def test_falha_indisponivel_e_intermitente():
    injetor = FaultInjector(ConfigFalha(modo="indisponivel"))
    with pytest.raises(FalhaSimulada) as erro:
        await injetor.aplicar()
    assert erro.value.status_code == 503

    injetor.configurar(ConfigFalha(modo="intermitente", taxa_erro=1.0))
    with pytest.raises(FalhaSimulada):
        await injetor.aplicar()
    injetor.configurar(ConfigFalha(modo="intermitente", taxa_erro=0.0))
    await injetor.aplicar()


async def test_falha_temporaria_expira_sozinha(monkeypatch):
    import services.core.faults as faults

    agora = [100.0]
    monkeypatch.setattr(faults.time, "monotonic", lambda: agora[0])
    injetor = FaultInjector()
    injetor.configurar(ConfigFalha(modo="indisponivel", duracao_s=20))
    assert injetor.config.modo == "indisponivel"
    agora[0] = 120.1
    assert injetor.config.modo == "normal"


# ------------------------------------------------------------------ consolidação


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("Arroz Tipo 1 Prato Fino 5kg", (5.0, "kg")),
        ("Café Pilão 500g", (0.5, "kg")),
        ("Leite UHT Integral 1L", (1.0, "L")),
        ("Refrigerante 2 Litros", (2.0, "L")),
        ("Água Mineral 12 x 500ml", (6.0, "L")),
        ("Óleo de Soja 900 ml", (0.9, "L")),
        ("Feijão Carioca 1,5 Kg", (1.5, "kg")),
        ("Esponja de Limpeza", None),
    ],
)
def test_extrair_medida(nome, esperado):
    assert extrair_medida(nome) == esperado


def test_consolidar_ordena_e_escolhe_melhor_oferta():
    r = consolidar(
        [
            ("a", "Mercado A", [{"id": "1", "nome": "Arroz 5kg", "preco": 25.0, "disponivel": True}]),
            ("b", "Mercado B", [
                {"id": "2", "nome": "Arroz 1kg", "preco": 6.0, "disponivel": True},
                {"id": "3", "nome": "Arroz 2kg", "preco": 1.0, "disponivel": False},
            ]),
        ]
    )
    assert [p["id"] for p in r["produtos"]] == ["2", "1", "3"]  # indisponível vai para o fim
    assert r["melhor_oferta"]["id"] == "2"
    assert r["produtos"][1]["preco_unitario"] == 5.0
    por_kg = consolidar([("a", "A", [{"id": "1", "nome": "Arroz 5kg", "preco": 25.0},
                                    {"id": "2", "nome": "Arroz 1kg", "preco": 6.0}])], "preco_unitario")
    assert por_kg["produtos"][0]["id"] == "1"


# ------------------------------------------------------------------ adapters (formato das APIs reais)


def test_turbo_stream_reconstroi_objetos():
    texto = '[{"_1":2},"rota",{"_3":4,"_5":-5},"data",[6],"x",{"_7":8},"nome","Arroz"]'
    assert decode(texto) == {"rota": {"data": [{"nome": "Arroz"}], "x": None}}


def test_adapter_atacadao_usa_preco_de_varejo():
    node = {
        "id": "15228", "slug": "arroz-x", "name": "Arroz X 5kg", "brand": {"brandName": "X"},
        "image": [{"url": "http://img"}],
        "offers": {"offers": [{"price": 18.49, "listPrice": 18.49, "minQuantity": 6},
                              {"price": 18.99, "listPrice": 20.0, "minQuantity": 1}]},
    }
    p = AtacadaoAdapter().converter(node)
    assert (p.preco, p.preco_original, p.url) == (18.99, 20.0, "https://www.atacadao.com.br/arroz-x/p")


def test_adapter_carrefour():
    item = {"productId": "87", "productName": "Arroz 1 Kg", "brand": "Prato Fino", "link": "/arroz/p",
            "items": [{"bestSeller": {"commertialOffer": {"Price": 5.29, "ListPrice": 6.29, "AvailableQuantity": 10}},
                       "images": [{"imageUrl": "http://img"}]}]}
    p = CarrefourAdapter().converter(item)
    assert (p.preco, p.preco_original, p.disponivel) == (5.29, 6.29, True)


def test_adapter_mateus_usa_preco_promocional():
    hit = {"id": "u1", "name": "Arroz 1kg", "brand": "BIJU", "price": 5.99, "sale_price": 5.79,
           "for_sale": True, "amount_in_stock": 10}
    p = MateusAdapter().converter(hit)
    assert (p.preco, p.preco_original, p.marca) == (5.79, 5.99, "Biju")


def test_adapter_pao_de_acucar_monta_url_da_imagem():
    item = {"id": 1, "name": "Arroz", "price": 7.79, "stock": True, "productImages": ["/img/a.png"]}
    p = PaoDeAcucarAdapter().converter(item)
    assert p.imagem == "https://static.paodeacucar.com/img/a.png"


def test_adapter_mateus_monta_link_e_le_a_medida_da_api():
    hit = {"objectID": "abc", "market_id": "loja1", "name": "Café Melitta", "price": 34.79,
           "for_sale": True, "amount_in_stock": 3, "measure": 500, "measure_type": "G"}
    p = MateusAdapter().converter(hit)
    assert p.url == "https://mateusmais.com.br/produtos/loja1/abc"
    assert (p.quantidade, p.unidade_medida, p.peso_variavel) == (0.5, "kg", False)


def test_adapter_mateus_granel_e_preco_da_porcao():
    # Queijo vendido por peso: R$ 16,48 por uma porção de 220 g (R$ 74,90/kg no site).
    hit = {"objectID": "q", "name": "Queijo Mussarela Kg", "price": 17.8, "sale_price": 16.48,
           "for_sale": True, "amount_in_stock": 5, "is_bulk": True, "bulk_portion": 220,
           "measure": 1, "measure_type": "porção"}
    p = MateusAdapter().converter(hit)
    assert (p.preco, p.quantidade, p.preco_unitario, p.peso_variavel) == (16.48, 0.22, 74.91, True)


def test_adapter_atacadao_produto_por_quilo():
    # Site: "Banana Nanica Quilo R$ 6,98/kg – R$ 1,05, 1un / Aprox. 150g".
    node = {"id": "41985", "slug": "banana", "name": "Banana Nanica Quilo", "measurementUnit": "kg",
            "unitMultiplier": 0.15, "offers": {"offers": [{"price": 6.98, "listPrice": 6.98, "minQuantity": 1}]}}
    p = AtacadaoAdapter().converter(node)
    assert (p.preco, p.quantidade, p.preco_unitario, p.peso_variavel) == (1.05, 0.15, 6.98, True)


def test_adapter_carrefour_produto_por_quilo():
    # Site: "Banana Nanica Aprox. 600g – de R$ 4,73 por R$ 3,77 – R$ 6,29/kg".
    oferta = {"Price": 6.29, "ListPrice": 7.89, "calculatedPrice": 3.77, "calculatedListPrice": 4.73,
              "AvailableQuantity": 10}
    item = {"productId": "1", "productName": "Banana Nanica Aprox. 600g", "link": "/banana/p",
            "items": [{"measurementUnit": "kg", "bestSeller": {"commertialOffer": oferta}}]}
    p = CarrefourAdapter().converter(item)
    assert (p.preco, p.preco_original, p.preco_unitario, p.unidade_medida) == (3.77, 4.73, 6.29, "kg")
    assert p.peso_variavel and round(p.quantidade, 1) == 0.6


def test_adapter_pao_de_acucar_marca_peso_variavel():
    item = {"id": 1, "name": "Banana Nanica Granel 800g", "price": 7.99, "variableWeight": True}
    assert PaoDeAcucarAdapter().converter(item).peso_variavel


def test_consolidar_prefere_a_medida_informada_pela_api():
    itens = [
        {"id": "1", "nome": "Queijo Kg", "preco": 16.48, "quantidade": 0.22, "unidade_medida": "kg",
         "preco_unitario": 74.9},
        {"id": "2", "nome": "Café Especial", "preco": 30.0, "quantidade": 0.5, "unidade_medida": "kg"},
        {"id": "3", "nome": "Arroz 5kg", "preco": 25.0},
    ]
    r = {p["id"]: p for p in consolidar([("m", "M", itens)])["produtos"]}
    assert r["1"]["preco_unitario"] == 74.9
    assert r["2"]["preco_unitario"] == 60.0
    assert r["3"]["preco_unitario"] == 5.0


def test_adapters_ignoram_produto_sem_preco():
    assert PaoDeAcucarAdapter().converter({"id": 1, "name": "X", "price": 0}) is None


def test_snapshots_gravados_carregam_e_buscam():
    for servico in ("atacadao", "carrefour", "mateus", "paodeacucar"):
        snap = Snapshot.carregar(servico)
        assert snap is not None and snap.produtos
        assert snap.buscar("arroz", 5)
