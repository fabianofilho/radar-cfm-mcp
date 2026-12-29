"""CLI de administração: carrega e lista os comandos, sem tocar no portal nem na base."""

from __future__ import annotations

from typer.testing import CliRunner

from radar_cfm_mcp.cli import app

COMANDOS = ("sync", "reextrair-datas", "consultar", "novas", "schema")


def test_ajuda_lista_os_comandos() -> None:
    """Se a CLI não carrega, o sync diário não roda; ninguém mais importava este módulo."""
    resultado = CliRunner().invoke(app, ["--help"])

    assert resultado.exit_code == 0, resultado.output
    for comando in COMANDOS:
        assert comando in resultado.output


def test_sem_argumentos_mostra_a_ajuda() -> None:
    """`cfm-cli` sozinho não roda nada: mostra a ajuda. O código de saída é convenção do click."""
    resultado = CliRunner().invoke(app, [])

    assert "Administração do radar-cfm-mcp" in resultado.output
    for comando in COMANDOS:
        assert comando in resultado.output
