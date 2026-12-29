"""Limitador: a janela que desliza, a poda da tabela e a origem anonimizada para o log."""

from __future__ import annotations

import pytest

from radar_cfm_mcp.mcp_server import limite
from radar_cfm_mcp.mcp_server.limite import (
    JANELA_SEGUNDOS,
    LimitadorPorOrigem,
    zerar_ultimo_octeto,
)


class _Relogio:
    """Relógio controlado pelo teste, no lugar de time.monotonic do módulo."""

    def __init__(self) -> None:
        self.agora = 1_000.0

    def monotonic(self) -> float:
        return self.agora


@pytest.fixture
def relogio(monkeypatch: pytest.MonkeyPatch) -> _Relogio:
    novo = _Relogio()
    monkeypatch.setattr(limite, "time", novo)
    return novo


# --- a janela de um minuto desliza ---------------------------------------


def test_janela_da_origem_desliza(relogio: _Relogio) -> None:
    """Passado um minuto da última chamada, a origem volta a ter cota."""
    limitador = LimitadorPorOrigem(1)
    assert limitador.permitir("1.1.1.1")

    relogio.agora += JANELA_SEGUNDOS
    assert not limitador.permitir("1.1.1.1"), "em 60 s exatos a chamada antiga ainda conta"

    relogio.agora += 1
    assert limitador.permitir("1.1.1.1")


def test_janela_global_desliza(relogio: _Relogio) -> None:
    """O teto global também é janela: libera quando a chamada antiga sai dela."""
    limitador = LimitadorPorOrigem(limite_por_minuto=100, limite_global_por_minuto=1)
    assert limitador.permitir("1.1.1.1")
    assert not limitador.permitir("2.2.2.2")
    assert limitador.motivo_ultima_recusa == "global"

    relogio.agora += JANELA_SEGUNDOS + 1
    assert limitador.permitir("2.2.2.2")
    assert not limitador.permitir("3.3.3.3")
    assert limitador.motivo_ultima_recusa == "global"


# --- poda da tabela de origens -------------------------------------------


def test_tabela_cheia_de_origens_paradas_abre_lugar(
    monkeypatch: pytest.MonkeyPatch, relogio: _Relogio
) -> None:
    """Tabela cheia só de origens sem chamada há mais de um minuto é podada."""
    monkeypatch.setattr(limite, "MAX_ORIGENS", 2)
    limitador = LimitadorPorOrigem(100)
    assert limitador.permitir("a") and limitador.permitir("b")

    assert not limitador.permitir("c"), "ainda dentro da janela, não há o que podar"
    assert limitador.motivo_ultima_recusa == "tabela"

    relogio.agora += JANELA_SEGUNDOS + 1
    assert limitador.permitir("c"), "a e b saíram da janela e abriram lugar"
    assert limitador.permitir("d")
    assert not limitador.permitir("e"), "agora são c e d as origens ativas"
    assert limitador.motivo_ultima_recusa == "tabela"


# --- origem para o log, sem identificar a pessoa -------------------------


@pytest.mark.parametrize(
    ("ip", "esperado"),
    [
        ("198.51.100.7", "198.51.100.0"),
        ("10.0.0.1", "10.0.0.0"),
        ("2001:db8::1", "2001:db8:0::"),
        ("2001:0db8:85a3::8a2e:370:7334", "2001:db8:85a3::"),
        ("::1", "0:0:0::"),
        ("desconhecido", "desconhecido"),
        ("198.51.100", "198.51.100"),
    ],
)
def test_zerar_ultimo_octeto(ip: str, esperado: str) -> None:
    """IPv4 perde o último octeto, IPv6 fica com três grupos e o resto passa como está."""
    assert zerar_ultimo_octeto(ip) == esperado
