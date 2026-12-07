from backend.resilience import CircuitBreaker


class Relogio:
    def __init__(self) -> None:
        self.agora = 0.0

    def __call__(self) -> float:
        return self.agora


def novo(limite=3, tempo=10.0):
    relogio = Relogio()
    transicoes = []
    cb = CircuitBreaker(
        "teste", limite, tempo, relogio=relogio, ouvinte=lambda n, de, para, m: transicoes.append((de, para))
    )
    return cb, relogio, transicoes


def test_comeca_fechado_e_permite_chamadas():
    cb, _, _ = novo()
    assert cb.estado == "fechado"
    assert cb.permite_chamada()


def test_abre_apos_limite_de_falhas_seguidas():
    cb, _, transicoes = novo(limite=3)
    for _ in range(2):
        cb.permite_chamada()
        cb.registrar_falha()
    assert cb.estado == "fechado"
    cb.permite_chamada()
    cb.registrar_falha()
    assert cb.estado == "aberto"
    assert transicoes == [("fechado", "aberto")]


def test_sucesso_zera_contador_de_falhas():
    cb, _, _ = novo(limite=3)
    cb.registrar_falha()
    cb.registrar_falha()
    cb.registrar_sucesso()
    cb.registrar_falha()
    cb.registrar_falha()
    assert cb.estado == "fechado"


def test_aberto_bloqueia_ate_o_tempo_de_espera():
    cb, relogio, _ = novo(limite=1, tempo=10)
    cb.registrar_falha()
    relogio.agora = 9.9
    assert not cb.permite_chamada()
    assert cb.chamadas_bloqueadas == 1
    assert cb.segundos_para_teste() is not None


def test_meio_aberto_permite_um_unico_teste():
    cb, relogio, _ = novo(limite=1, tempo=10)
    cb.registrar_falha()
    relogio.agora = 10
    assert cb.permite_chamada()  # a chamada de teste
    assert cb.estado == "meio_aberto"
    assert not cb.permite_chamada()  # outra chamada enquanto o teste não terminou


def test_teste_com_sucesso_fecha_o_circuito():
    cb, relogio, transicoes = novo(limite=1, tempo=10)
    cb.registrar_falha()
    relogio.agora = 10
    cb.permite_chamada()
    cb.registrar_sucesso()
    assert cb.estado == "fechado"
    assert transicoes == [("fechado", "aberto"), ("aberto", "meio_aberto"), ("meio_aberto", "fechado")]


def test_teste_com_falha_reabre_e_reinicia_a_espera():
    cb, relogio, _ = novo(limite=1, tempo=10)
    cb.registrar_falha()
    relogio.agora = 10
    cb.permite_chamada()
    cb.registrar_falha()
    assert cb.estado == "aberto"
    relogio.agora = 19
    assert not cb.permite_chamada()
    relogio.agora = 20
    assert cb.permite_chamada()


def test_reset_manual():
    cb, _, _ = novo(limite=1)
    cb.registrar_falha()
    cb.resetar()
    assert cb.estado == "fechado" and cb.falhas_seguidas == 0
