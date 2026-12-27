"""Os artigos da norma que tratam de um detalhe."""

from __future__ import annotations

from radar_cfm_mcp.mcp_server.tools.resolucoes import (
    MAX_ARTIGOS,
    MAX_CARACTERES_DO_ARTIGO,
    _artigos,
)

TEXTO = (
    """RESOLUÇÃO CFM nº 1/2022
CONSIDERANDO o art. 5º da Constituição e a consulta presencial;
RESOLVE:
Art. 1º Definir a telemedicina como o exercício da medicina
mediado por tecnologias.
Art. 2º O médico deve registrar o atendimento em prontuário.
§ 1º O registro segue o art. 87 do Código de Ética.
Art. 3º A consulta presencial é o padrão ouro, e o médico deve
marcar retorno em intervalo não superior a 180 dias.
Artigo 4 O médico pode recusar o atendimento a distância.
Art. 5º Esta resolução entra em vigor na data de sua publicação.
"""
    + "EXPOSIÇÃO DE MOTIVOS "
    + "x " * 5000
)


def test_escolhe_o_artigo_do_detalhe_e_nao_o_que_so_repete_a_palavra_comum() -> None:
    achados = _artigos(TEXTO, "consulta presencial intervalo do médico")
    assert achados[0].startswith("Art. 2") or achados[0].startswith("Art. 3")
    assert any(a.startswith("Art. 3º A consulta presencial") and "180 dias" in a for a in achados)
    assert _artigos(TEXTO, "intervalo retorno") == [a for a in achados if a.startswith("Art. 3")]


def test_artigo_vai_inteiro_com_paragrafo_e_sem_quebra_de_linha() -> None:
    (artigo,) = _artigos(TEXTO, "prontuário")
    assert artigo.endswith("§ 1º O registro segue o art. 87 do Código de Ética.")
    assert "\n" not in artigo


def test_ordem_e_a_da_norma_e_ha_teto() -> None:
    texto = "\n".join(f"Art. {n}º Prontuário eletrônico número {n}." for n in range(1, 9))
    achados = _artigos(texto, "prontuário eletrônico")
    assert achados == [f"Art. {n}º Prontuário eletrônico número {n}." for n in range(1, 5)]
    assert len(achados) == MAX_ARTIGOS


def test_o_ultimo_artigo_nao_arrasta_a_exposicao_de_motivos() -> None:
    (artigo,) = _artigos(TEXTO, "vigor publicação")
    assert len(artigo) <= MAX_CARACTERES_DO_ARTIGO + 3 and artigo.endswith("...")


def test_sem_texto_sem_palavra_ou_sem_relacao_volta_vazio() -> None:
    assert _artigos(None, "prontuário") == []
    assert _artigos(TEXTO, "de em o") == []
    assert _artigos(TEXTO, "acupuntura") == []
    assert _artigos("Texto sem artigo nenhum sobre prontuário.", "prontuário") == []
