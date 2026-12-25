"""Base de exemplo para provar os cartões: o mesmo conteúdo serve ao teste e à renderização.

As respostas vêm das ferramentas de verdade, chamadas pelo servidor, e não de JSON escrito à mão:
um campo com nome errado no cartão aparece aqui e não só no Claude.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from radar_cfm_mcp.store.db import aplicar_schema, conectar, reindexar_fts
from radar_cfm_mcp.store.queries import gravar


def _registro(
    numero: str, ano: str, dias_atras: int | None, ementa: str, **campos: Any
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "identificador": f"{numero}/{ano}",
        "numero": numero,
        "ano": ano,
        "data_publicacao": date.today() - timedelta(days=dias_atras)
        if dias_atras is not None
        else None,
        "ementa": ementa,
        "texto_completo": None,
        "vigente": True,
        "revogada_por": None,
        "url_origem": f"https://sistemas.cfm.org.br/normas/visualizar/resolucoes/BR/{ano}/{numero}",
        "url_pdf": f"https://sistemas.cfm.org.br/normas/arquivos/resolucoes/BR/{ano}/{numero}_{ano}.pdf",
        "metadados_incompletos": False,
    }
    base.update(campos)
    return base


def montar_base(caminho: Path) -> str:
    """Cria um DuckDB com resoluções de exemplo (vigente, revogada, suspensa)."""
    destino = str(caminho / "widgets.duckdb")
    with conectar(destino) as conexao:
        aplicar_schema(conexao)
        gravar(
            conexao,
            [
                _registro(
                    "2314",
                    "2022",
                    12,
                    "Define e regulamenta a telemedicina como forma de serviços médicos.",
                    texto_completo="Art. 1º A telemedicina é a medicina a distância.",
                ),
                _registro(
                    "1643",
                    "2002",
                    4000,
                    "Define e disciplina a prestação de serviços através da telemedicina.",
                    vigente=False,
                    revogada_por="2314/2024",
                ),
                _registro(
                    "2299",
                    "2021",
                    400,
                    "Disciplina a telemedicina em plantões. (RESOLUÇÃO SUSPENSA)",
                ),
                _registro("2400", "2024", None, "Telemedicina sem data de publicação extraída."),
            ],
        )
        reindexar_fts(conexao)
    return destino
