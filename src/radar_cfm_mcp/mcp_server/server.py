"""Entrypoint MCP (stdio) do radar do CFM."""

from __future__ import annotations

import base64
import logging
import sys
from pathlib import Path
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import Icon, ToolAnnotations
from pydantic import Field

from radar_cfm_mcp.config import Config, carregar_config
from radar_cfm_mcp.mcp_server.capacidades import esconder_o_que_nao_existe
from radar_cfm_mcp.mcp_server.limite import LimitadorPorOrigem, origem_da_requisicao
from radar_cfm_mcp.mcp_server.login import LoginSupabase
from radar_cfm_mcp.mcp_server.servico import AcessoDeServico
from radar_cfm_mcp.mcp_server.tools.resolucoes import RespostaConsulta, RespostaMonitoramento
from radar_cfm_mcp.mcp_server.tools.resolucoes import (
    consultar_resolucao_cfm as _consultar_resolucao_cfm,
)
from radar_cfm_mcp.mcp_server.tools.resolucoes import (
    monitorar_novas_resolucoes as _monitorar_novas_resolucoes,
)
from radar_cfm_mcp.mcp_server.widgets import (
    CONSULTA,
    MIME_WIDGET,
    MONITOR,
    Widget,
    html_do_widget,
)

logger = logging.getLogger(__name__)

# Ícone do servidor e das tools, no molde da família (ecg-mcp): o robô do IA.med
# com radar com cruz no visor. Em data URI, e não URL: o cliente precisa ver o
# ícone antes de autenticar, e o endereço do Funnel é um só para todos os servidores.
ICONE = [
    Icon(
        src="data:image/svg+xml;base64,"
        + base64.b64encode((Path(__file__).parent / "icone.svg").read_bytes()).decode(),
        mime_type="image/svg+xml",
        sizes=["any"],
    )
]

mcp = MCPServer("radar-cfm-mcp", version="0.1.0", icons=ICONE)


def _meta_do_cartao(widget: Widget) -> dict[str, Any]:
    """A ferramenta aponta para o cartão que a desenha (MCP Apps). A chave plana é a dos hosts
    que ainda não leem o objeto `ui`. Quem não desenha cartão ignora e usa o texto da resposta."""
    return {"ui": {"resourceUri": widget.uri}, "ui/resourceUri": widget.uri}


# As ferramentas só consultam a base local e não mudam nada. O diretório de conectores do
# Claude exige título e esta marca em toda ferramenta.
_SOMENTE_LEITURA = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


@mcp.resource(
    CONSULTA.uri,
    name="consulta",
    title=CONSULTA.titulo,
    description=CONSULTA.descricao,
    mime_type=MIME_WIDGET,
)
def _cartao_consulta() -> str:
    return html_do_widget(CONSULTA)


@mcp.resource(
    MONITOR.uri,
    name="monitor",
    title=MONITOR.titulo,
    description=MONITOR.descricao,
    mime_type=MIME_WIDGET,
)
def _cartao_monitor() -> str:
    return html_do_widget(MONITOR)


# Tetos dos parâmetros das tools. O connector e publico: sem teto, uma chamada
# com limite enorme devolve a base inteira e um cliente em laco multiplica isso.
LIMITE_MAXIMO = 100
DIAS_MAXIMO = 3650


@mcp.tool(
    title="Resoluções do CFM por tema",
    annotations=_SOMENTE_LEITURA,
    icons=ICONE,
    meta=_meta_do_cartao(CONSULTA),
)
async def consultar_resolucao_cfm(
    tema: str,
    apenas_vigentes: bool = True,
    limite: Annotated[int, Field(ge=1, le=LIMITE_MAXIMO)] = 10,
    detalhe: Annotated[str | None, Field(max_length=200)] = None,
) -> RespostaConsulta:
    """Consulta resoluções do CFM relacionadas a um tema.

    Devolve as resoluções mais relevantes, com número, ano, data, ementa, o
    trecho em volta do termo buscado e sempre a URL de origem. Resoluções
    revogadas vêm com vigente=false e o número da que as substituiu.

    A resposta traz `total` (quantas casam na base) e `retornados` (quantas
    vieram). Com `truncado=true`, há mais resoluções sobre o tema além das
    devolvidas, e um `limite` maior as traz.

    `trecho_relevante=null` significa que o termo não aparece no texto, e não
    que a norma não trate do assunto. Nesse caso a resolução casou pela ementa
    ou pelo índice, e o conteúdo dela está na URL.

    Um trecho não equivale à posição do CFM: ela está no texto integral, no link
    que acompanha cada resolução.

    Args:
        tema: assunto a buscar, por exemplo "telemedicina" ou "inteligência artificial".
        apenas_vigentes: quando True, omite as resoluções já revogadas.
        limite: quantas resoluções trazer, no máximo 100. Aumente para ver além das
            mais relevantes.
        detalhe: o ponto da norma que interessa, em poucas palavras, por exemplo
            "consulta presencial intervalo". Com ele, as 10 primeiras resoluções trazem em
            `artigos` os artigos que mais tratam desse ponto, quando a base tem o texto.
    """
    config = carregar_config()
    return await _consultar_resolucao_cfm(
        tema,
        caminho_db=str(config.duckdb_path),
        apenas_vigentes=apenas_vigentes,
        limite=limite,
        detalhe=detalhe,
    )


@mcp.tool(
    title="Resoluções recentes do CFM",
    annotations=_SOMENTE_LEITURA,
    icons=ICONE,
    meta=_meta_do_cartao(MONITOR),
)
async def monitorar_novas_resolucoes(
    dias: Annotated[int, Field(ge=1, le=DIAS_MAXIMO)] = 30,
    filtrar_tema: bool = True,
    limite: Annotated[int, Field(ge=1, le=LIMITE_MAXIMO)] = 50,
) -> RespostaMonitoramento:
    """Resoluções do CFM publicadas nos últimos dias, mais recentes primeiro.

    A janela usa a data de publicação extraída do texto da resolução. As que
    ficaram sem data não entram, e `sem_data_publicacao` diz quantas são: total
    zero com esse número alto quer dizer "não sei", não "nada foi publicado".

    A resposta traz `total` (quantas casam no período) e `retornados` (quantas
    vieram). Com `truncado=true`, aumente `limite` ou encurte `dias`.

    Args:
        dias: tamanho da janela, em dias, a contar de hoje (máximo 3650).
        filtrar_tema: quando True, devolve só as que mencionam, na ementa ou no
            texto, as palavras-chave configuradas no servidor (por padrão
            inteligência artificial, telemedicina, prontuário eletrônico e algoritmo).
        limite: quantas resoluções trazer, no máximo 100.
    """
    config = carregar_config()
    return await _monitorar_novas_resolucoes(
        dias,
        caminho_db=str(config.duckdb_path),
        palavras_chave=config.palavras_chave if filtrar_tema else (),
        limite=limite,
    )


def _seguranca_de_transporte(config: Any) -> Any:
    """Regras de Host/Origin quando o servidor atende por um nome publico.

    O SDK so liga a protecao contra DNS rebinding sozinho quando o bind e
    loopback, e ai aceita apenas Host de loopback. Atrás de um tunel ou proxy o
    Host que chega e o nome publico, e a requisição legitima levaria 421. Em vez
    de desligar a checagem, declaramos os nomes por onde o servidor responde.

    Devolve None quando não ha nome publico configurado, deixando o padrao do
    SDK valer.
    """
    if not config.http_hosts_publicos:
        return None

    from mcp.server.transport_security import TransportSecuritySettings

    hosts: list[str] = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
    origens: list[str] = ["http://127.0.0.1:*", "http://localhost:*"]
    for nome in config.http_hosts_publicos:
        # Com e sem porta: atrás de TLS o Host costuma vir sem o ":443".
        hosts += [nome, f"{nome}:*"]
        origens += [f"https://{nome}", f"https://{nome}:*"]
    return TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origens)


def _com_limite(app: Any, limite_por_minuto: int, limite_global: int) -> Any:
    """Embrulha o app ASGI com o teto de requisições por origem.

    O `run()` do SDK não aceita middleware, então o app e construido por
    `streamable_http_app()`, embrulhado aqui e servido por uvicorn.
    """
    limitador = LimitadorPorOrigem(limite_por_minuto, limite_global)

    async def middleware(scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await app(scope, receive, send)
            return
        origem = origem_da_requisicao(scope)
        if not limitador.permitir(origem):
            logger.warning("limite %s excedido (origem %s)", limitador.motivo_ultima_recusa, origem)
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"retry-after", b"60"),
                    ],
                }
            )
            await send(
                {
                    "type": "http.response.body",
                    "body": b'{"erro":"limite de requisicoes excedido; tente em 1 minuto"}',
                }
            )
            return
        await app(scope, receive, send)

    return middleware


def _app_http(config: Config) -> Any:
    """App ASGI do modo connector: o MCP, o login (se ligado) e o limite por origem.

    O login fica por dentro do limite: quem estoura o teto da máquina é barrado
    antes de o servidor gastar uma leitura no Supabase.
    """
    app: Any = mcp.streamable_http_app(
        streamable_http_path=config.http_path,
        stateless_http=config.http_stateless,
        host=config.http_host,
        transport_security=_seguranca_de_transporte(config),
    )
    if config.mcp_login == "supabase":
        login = LoginSupabase(
            supabase_url=config.supabase_url,
            chave_anon=config.supabase_anon_key.get_secret_value(),
            recurso=config.mcp_login_recurso,
            caminho_mcp=config.http_path,
            plano_minimo=config.mcp_login_plano_minimo,
            limite_por_usuario=config.mcp_login_limite_por_usuario,
            emissores=config.mcp_login_emissores or None,
            auth_publica=config.mcp_login_auth_publica or None,
        )
        aberto, app = app, login.proteger(app)
        if config.mcp_servico_chave_publica:
            servico = AcessoDeServico(
                chave_publica=config.mcp_servico_chave_publica,
                recurso=config.mcp_login_recurso,
                limite_por_usuario=config.mcp_login_limite_por_usuario,
            )
            app = servico.proteger(aberto, app)
            logger.info("acesso do app ligado, recurso %s", config.mcp_login_recurso)
        logger.info(
            "login ligado: plano %s ou acima, recurso %s",
            config.mcp_login_plano_minimo,
            config.mcp_login_recurso,
        )
    return _com_limite(app, config.http_limite_por_minuto, config.http_limite_global_por_minuto)


def main() -> None:
    """Sobe o servidor MCP. Stdio por padrao; HTTP no modo connector."""
    config = carregar_config()
    # Este servidor tem tools e os dois cartoes (resources ui://). Prompts nao existem:
    # anunciar prompts faria quem mapeia o servidor gastar chamadas para descobrir lista vazia.
    esconder_o_que_nao_existe(mcp)
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if config.transporte == "stdio":
        logger.info("radar-cfm-mcp subindo em stdio (base em %s)", config.duckdb_path)
        mcp.run(transport="stdio")
        return

    # Modo connector. A base e aberta somente para leitura a cada requisição, e
    # o sync roda FORA deste processo: um escritor com leitor aberto e recusado
    # pelo DuckDB, então a coleta grava num arquivo novo e troca por rename.
    import uvicorn

    app = _app_http(config)
    logger.info(
        "radar-cfm-mcp em http://%s:%d%s (stateless=%s, limite %d/min por origem e "
        "%d/min global, base=%s)",
        config.http_host,
        config.http_porta,
        config.http_path,
        config.http_stateless,
        config.http_limite_por_minuto,
        config.http_limite_global_por_minuto,
        config.duckdb_path,
    )
    # Parada: sem este prazo o uvicorn espera as conexões SSE do claude.ai fecharem e o
    # serviço só saía no SIGKILL do systemd (90 s padrão, 15 s desde 25/10/2026).
    # Cinco segundos bastam para terminar a requisição em curso.
    uvicorn.run(
        app,
        host=config.http_host,
        port=config.http_porta,
        log_level="warning",
        timeout_graceful_shutdown=5,
    )


if __name__ == "__main__":
    main()
