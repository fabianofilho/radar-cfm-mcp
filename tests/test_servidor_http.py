"""Servidor no modo HTTP: o teto por origem no middleware e a entrada main()."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
import uvicorn
from mcp import Client

from radar_cfm_mcp.config import Config
from radar_cfm_mcp.mcp_server import server
from radar_cfm_mcp.mcp_server.server import _com_limite, main
from radar_cfm_mcp.mcp_server.widgets import MIME_WIDGET, MONITOR, html_do_widget

ORIGEM = ("198.51.100.7", 1)


class _AppFalso:
    """App ASGI que só anota as chamadas e responde 200."""

    def __init__(self) -> None:
        self.chamadas: list[dict[str, Any]] = []

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        self.chamadas.append(scope)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})


async def _troca(app: Any, scope: dict[str, Any]) -> list[dict[str, Any]]:
    """Roda uma requisição ASGI até o fim e devolve as mensagens que o app enviou."""

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    enviados: list[dict[str, Any]] = []

    async def send(mensagem: dict[str, Any]) -> None:
        enviados.append(mensagem)

    await app(scope, receive, send)
    return enviados


# --- o middleware de limite ----------------------------------------------


def test_segunda_requisicao_da_mesma_origem_leva_429() -> None:
    """Estourado o teto, o middleware responde ele mesmo e o app nem fica sabendo."""
    app = _AppFalso()
    middleware = _com_limite(app, 1, 100)
    scope = {"type": "http", "client": ORIGEM}

    primeira = asyncio.run(_troca(middleware, scope))
    segunda = asyncio.run(_troca(middleware, scope))

    assert primeira[-1]["body"] == b"ok"
    assert len(app.chamadas) == 1, "a segunda requisição não pode chegar ao app"

    inicio, corpo = segunda
    assert (inicio["type"], inicio["status"]) == ("http.response.start", 429)
    assert inicio["headers"] == [
        (b"content-type", b"application/json"),
        (b"retry-after", b"60"),
    ]
    assert corpo["type"] == "http.response.body"
    assert json.loads(corpo["body"]) == {
        "erro": "limite de requisicoes excedido; tente em 1 minuto"
    }


def test_teto_global_recusa_ate_origem_que_nunca_chamou() -> None:
    """O teto global é da máquina: origem nova também leva 429 quando ele estourou."""
    app = _AppFalso()
    middleware = _com_limite(app, limite_por_minuto=100, limite_global=1)

    primeira = asyncio.run(_troca(middleware, {"type": "http", "client": ORIGEM}))
    recusa = asyncio.run(_troca(middleware, {"type": "http", "client": ("203.0.113.9", 1)}))

    assert primeira[-1]["body"] == b"ok"
    assert recusa[0]["status"] == 429
    assert len(app.chamadas) == 1


def test_escopo_que_nao_e_http_passa_direto_ao_app() -> None:
    """Lifespan e websocket não são requisições de origem: não consomem nem levam teto."""
    app = _AppFalso()
    middleware = _com_limite(app, 1, 100)

    for scope in ({"type": "lifespan"}, {"type": "websocket", "client": ORIGEM}):
        mensagens = asyncio.run(_troca(middleware, scope))
        assert mensagens[-1]["body"] == b"ok"

    assert len(app.chamadas) == 2


# --- cartões -------------------------------------------------------------


async def test_cartao_do_monitor_e_servido_pelo_recurso() -> None:
    """O segundo cartão também é lido pelo cliente, com o mime do widget."""
    async with Client(server.mcp) as cliente:
        conteudo = (await cliente.read_resource(MONITOR.uri)).contents[0]

    assert conteudo.mime_type == MIME_WIDGET
    assert conteudo.text == html_do_widget(MONITOR)


# --- main() --------------------------------------------------------------


def _config(**campos: Any) -> Config:
    return Config(_env_file=None, **campos)


def _nunca_subir_servidor(*_: Any, **__: Any) -> None:
    raise AssertionError("nenhum servidor de verdade pode subir no teste")


def test_main_em_stdio_entrega_ao_run_do_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(transporte="stdio")
    chamadas: list[dict[str, Any]] = []
    monkeypatch.setattr(server, "carregar_config", lambda: config)

    def run(**argumentos: Any) -> None:
        chamadas.append(argumentos)

    monkeypatch.setattr(server.mcp, "run", run)
    monkeypatch.setattr(uvicorn, "run", _nunca_subir_servidor)

    main()

    assert chamadas == [{"transport": "stdio"}]


def test_main_em_http_monta_o_app_e_entrega_ao_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(transporte="streamable-http", http_porta=8765, http_path="/cfm/mcp")
    monkeypatch.setattr(server, "carregar_config", lambda: config)

    recebidas: list[Config] = []
    montados: list[Any] = []
    montar = server._app_http

    def registrar(config_recebida: Config) -> Any:
        recebidas.append(config_recebida)
        montados.append(montar(config_recebida))
        return montados[-1]

    uvicorns: list[dict[str, Any]] = []

    def run(app: Any, **argumentos: Any) -> None:
        uvicorns.append({"app": app, **argumentos})

    monkeypatch.setattr(server, "_app_http", registrar)
    monkeypatch.setattr(server.mcp, "run", _nunca_subir_servidor)
    monkeypatch.setattr(uvicorn, "run", run)

    main()

    assert len(recebidas) == 1 and recebidas[0] is config
    [chamada] = uvicorns
    assert chamada["app"] is montados[0]
    assert (chamada["host"], chamada["port"]) == ("127.0.0.1", 8765)
    assert chamada["log_level"] == "warning"
    assert chamada["timeout_graceful_shutdown"] == 5
