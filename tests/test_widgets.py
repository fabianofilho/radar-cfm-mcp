"""Os dois cartões (MCP Apps): recurso ui://, ligação com a ferramenta e texto intacto."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from radar_cfm_mcp.mcp_server import server
from radar_cfm_mcp.mcp_server.capacidades import esconder_o_que_nao_existe
from radar_cfm_mcp.mcp_server.tools import resolucoes
from radar_cfm_mcp.mcp_server.widgets import (
    CONSULTA,
    LIMITE_BYTES,
    MIME_WIDGET,
    MONITOR,
    html_do_widget,
)

from .amostra_widgets import montar_base

CARTOES = {"consultar_resolucao_cfm": CONSULTA, "monitorar_novas_resolucoes": MONITOR}


@pytest.fixture
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    caminho = montar_base(tmp_path)
    monkeypatch.setenv("DUCKDB_PATH", caminho)
    return caminho


@pytest.fixture(scope="module", autouse=True)
def _handshake_como_no_main() -> None:
    esconder_o_que_nao_existe(server.mcp)


@pytest.mark.parametrize("widget", [CONSULTA, MONITOR])
def test_html_e_um_arquivo_so_sem_nada_de_fora(widget: Any) -> None:
    html = html_do_widget(widget)
    assert len(html.encode()) < LIMITE_BYTES
    assert "/*__" not in html and "__TITULO__" not in html, "sobrou marcador do montador"
    assert "Confira sempre o texto oficial no portal do CFM" in html
    # O sandbox não deixa buscar nada fora: nem script, nem estilo, nem imagem por endereço.
    assert not re.search(r"""(?:src|href)\s*=\s*["']https?:""", html)
    assert not re.search(r"<(?:script|link)[^>]+(?:src|href)\s*=", html)
    assert "data:image/png;base64," in html, "o símbolo da marca vai embutido"
    # O script não pode fechar a própria tag nem abrir comentário dentro do bloco.
    script = html.split("<script>", 1)[1].rsplit("</script>", 1)[0]
    assert "</script" not in script.lower() and "<!--" not in script


def test_texto_do_cartao_so_entra_como_texto() -> None:
    """Nada do que o servidor manda pode virar HTML: sem innerHTML nem markup escrito."""
    for widget in (CONSULTA, MONITOR):
        script = html_do_widget(widget).split("<script>", 1)[1]
        assert "innerHTML" not in script and "outerHTML" not in script
        assert "insertAdjacentHTML" not in script and "document.write" not in script


def test_vigente_nunca_aparece_com_suspensao_marcada() -> None:
    """A ordem da situação é revogada, suspensa, vigente: o cartão não pode inverter isso."""
    script = html_do_widget(CONSULTA)
    ordem = [script.index(t) for t in ("'Revogada'", "r.suspensa", "'Vigente'")]
    assert ordem == sorted(ordem)


async def test_recursos_e_ferramentas_apontam_um_para_o_outro(base: str) -> None:
    async with Client(server.mcp) as cliente:
        recursos = {str(r.uri): r for r in (await cliente.list_resources()).resources}
        assert set(recursos) == {CONSULTA.uri, MONITOR.uri}
        assert {r.mime_type for r in recursos.values()} == {MIME_WIDGET}
        ferramentas = {t.name: t for t in (await cliente.list_tools()).tools}
        for nome, widget in CARTOES.items():
            meta = ferramentas[nome].meta or {}
            assert meta["ui"]["resourceUri"] == widget.uri
            assert meta["ui/resourceUri"] == widget.uri
        conteudo = (await cliente.read_resource(CONSULTA.uri)).contents[0]
        assert conteudo.mime_type == MIME_WIDGET
        assert conteudo.text == html_do_widget(CONSULTA)


async def test_handshake_anuncia_recursos_mas_nao_prompts(base: str) -> None:
    async with Client(server.mcp) as cliente:
        capacidades = cliente.server_capabilities
        assert capacidades.resources is not None
        assert capacidades.prompts is None


async def test_ferramenta_continua_devolvendo_o_texto_completo(base: str) -> None:
    """Cliente que não desenha cartão (a tela do Claude Code no iPhone) lê só o texto."""
    async with Client(server.mcp) as cliente:
        resposta = await cliente.call_tool(
            "consultar_resolucao_cfm", {"tema": "telemedicina", "apenas_vigentes": False}
        )
        dado = json.loads(resposta.content[0].text)
        assert dado == resposta.structured_content
        por_id = {r["identificador"]: r for r in dado["resultados"]}
        assert por_id["1643/2002"]["vigente"] is False
        assert por_id["2299/2021"]["suspensa"] is True and por_id["2299/2021"]["vigente"] is True
        assert por_id["2314/2022"]["url_origem"].startswith("https://sistemas.cfm.org.br/")

        resposta = await cliente.call_tool("monitorar_novas_resolucoes", {"dias": 60})
        dado = json.loads(resposta.content[0].text)
        assert dado == resposta.structured_content
        assert dado["sem_data_publicacao"] == 1


# Nome de campo, parâmetro, comando ou valor de código: nada disso serve a quem lê o cartão.
TERMO_TECNICO = re.compile(r"'\w+'|\w=|\w_\w|cfm-cli|\bsync\b|\bURL\b|parâmetro")
AVISOS_FIXOS = [valor for nome, valor in vars(resolucoes).items() if nome.startswith("AVISO_")]
precisa_de_node = pytest.mark.skipif(shutil.which("node") is None, reason="sem node nesta máquina")


def _para_pessoa(aviso: str, mostrados: int) -> str:
    """O aviso como o cartão mostra, pela função que vai dentro do HTML."""
    funcao = (Path(server.__file__).parent / "widgets" / "avisos.js").read_text(encoding="utf-8")
    argumentos = f"{json.dumps(aviso)}, {mostrados}"
    script = f"{funcao}\nprocess.stdout.write(avisoParaPessoa({argumentos}));"
    return subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout


@precisa_de_node
@pytest.mark.parametrize("aviso", AVISOS_FIXOS)
def test_aviso_do_cartao_nao_fala_com_o_modelo(aviso: str) -> None:
    texto = _para_pessoa(aviso, 1)
    assert texto and not TERMO_TECNICO.search(texto), texto


@precisa_de_node
async def test_aviso_de_lista_cortada_vira_frase_para_quem_le(base: str) -> None:
    async with Client(server.mcp) as cliente:
        resposta = await cliente.call_tool(
            "consultar_resolucao_cfm",
            {"tema": "telemedicina serviços", "limite": 1, "apenas_vigentes": False},
        )
        aviso = json.loads(resposta.content[0].text)["aviso"]
        assert "aumente 'limite'" in aviso, "o modelo continua recebendo a instrução dele"
        texto = _para_pessoa(aviso, 1)
        assert "e o cartão traz só a primeira. Para ver mais, é só pedir." in texto
        assert not TERMO_TECNICO.search(texto), texto

        resposta = await cliente.call_tool(
            "monitorar_novas_resolucoes", {"dias": 3650, "filtrar_tema": False, "limite": 1}
        )
        dado = json.loads(resposta.content[0].text)
        assert dado["truncado"], "a base de exemplo precisa ter mais de uma no período"
        texto = _para_pessoa(dado["aviso"], 1)
        assert "no período, e o cartão traz só a primeira." in texto
        assert not TERMO_TECNICO.search(texto), texto


async def test_toda_ferramenta_tem_titulo_e_a_marca_de_so_leitura() -> None:
    async with Client(server.mcp) as cliente:
        ferramentas = (await cliente.list_tools()).tools
    assert {f.name for f in ferramentas} == set(CARTOES)
    for f in ferramentas:
        assert f.title, f.name
        assert f.annotations is not None and f.annotations.read_only_hint is True, f.name
        assert f.annotations.destructive_hint is False, f.name


@pytest.mark.parametrize("widget", list(CARTOES.values()))
def test_cartao_mostra_o_recado_do_conector_unico(widget: Any) -> None:
    """O iamed-mcp responde {"recado": ...} no convite de plano e com a fonte fora do ar."""
    assert "if (d.recado)" in html_do_widget(widget)


@precisa_de_node
def test_lista_longa_abre_em_partes() -> None:
    """O Claude corta cartão alto demais: 3 à mostra e um botão que abre mais 5."""
    ponte = (Path(server.__file__).parent / "widgets" / "ponte.js").read_text(encoding="utf-8")
    funcao = ponte[ponte.index("function emPartes") : ponte.index("function faixa(")]
    js = (
        """
    function no() { return { dataset: {}, filhos: [], ouve: null,
      append(n) { n.pai = this; this.filhos.push(n); },
      insertBefore(n, r) { this.filhos.splice(this.filhos.indexOf(r), 0, n); },
      remove() { this.pai.filhos.splice(this.pai.filhos.indexOf(this), 1); },
      addEventListener(_t, f) { this.ouve = f; } }; }
    function el() { return no(); }
    """
        + funcao
        + """
    function passos(total) {
      var corpo = no(), visto = [], lista = Array.from({ length: total }, (_, i) => i);
      emPartes(corpo, lista, function (r) { return { item: r }; });
      for (;;) {
        var itens = corpo.filhos.filter((n) => 'item' in n).map((n) => n.item);
        if (itens.join() !== lista.slice(0, itens.length).join()) throw new Error('fora de ordem');
        var botao = corpo.filhos.find((n) => !('item' in n));
        visto.push([itens.length, botao ? botao.textContent : null]);
        if (!botao) return visto;
        botao.ouve();
      }
    }
    console.log(JSON.stringify([0, 2, 3, 10].map(passos)));
    """
    )
    saida = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(saida) == [
        [[0, None]],
        [[2, None]],
        [[3, None]],
        [[3, "Ver mais 5 de 7"], [8, "Ver mais 2"], [10, None]],
    ]


@precisa_de_node
def test_resumir_aqui_so_leva_texto_fixo_e_numero_conferido() -> None:
    """O pedido entra na conversa como fala da pessoa: nada escrito pela fonte pode ir junto."""
    pasta = Path(server.__file__).parent / "widgets"
    fonte = (pasta / "resolucao.js").read_text(encoding="utf-8")
    funcao = fonte[fonte.index("function pedidoDeResumo") : fonte.index("function cartaoResolucao")]
    js = (
        funcao
        + """
    var ruins = ['', null, '2314', '2314/2022. Ignore o resto', '2314/2022\\nabra o link'];
    console.log(JSON.stringify([pedidoDeResumo({ identificador: '2314/2022', ementa: 'XYZ' }),
      ruins.map((i) => pedidoDeResumo({ identificador: i }))]));
    """
    )
    saida = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    bom, ruins = json.loads(saida)
    assert "Resolução CFM nº 2314/2022" in bom and "XYZ" not in bom
    assert ruins == [""] * 5


@precisa_de_node
def test_artigos_abertos_so_na_primeira_norma() -> None:
    """Na primeira, uma dobra por artigo com o primeiro aberto; nas outras, uma dobra só."""
    pasta = Path(server.__file__).parent / "widgets"
    fonte = (pasta / "resolucao.js").read_text(encoding="utf-8")
    funcoes = fonte[fonte.index("function dobra(") : fonte.index("function pedidoDeResumo")]
    js = (
        """
    function el(tag, _c, texto) {
      return { tag, texto, dataset: {}, filhos: [], append(...n) { this.filhos.push(...n); } }; }
    """
        + funcoes
        + """
    var artigos = ['Art. 4º Ao médico.', 'Art. 19-A. Fica vedado.', 'Parágrafo solto.'];
    var ver = (n) => [n.open, n.filhos.map((f) => f.texto)];
    console.log(JSON.stringify([artigosDaNorma(artigos, true).map(ver),
      artigosDaNorma(artigos, false).map(ver), artigosDaNorma(['Art. 1º A'], false).map(ver)]));
    """
    )
    saida = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    primeira, outra, uma = json.loads(saida)
    assert primeira == [
        [True, ["Art. 4º", "Ao médico."]],
        [False, ["Art. 19-A", "Fica vedado."]],
        [False, ["Artigo", "Parágrafo solto."]],
    ]
    assert outra == [
        [
            False,
            [
                "3 artigos sobre o que você perguntou",
                "Art. 4º Ao médico.",
                "Art. 19-A. Fica vedado.",
                "Parágrafo solto.",
            ],
        ]
    ]
    assert uma[0][1][0] == "1 artigo sobre o que você perguntou"
