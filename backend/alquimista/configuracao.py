"""Configuração lida das variáveis de ambiente."""

import os
from dataclasses import dataclass
from pathlib import Path

_RAIZ_DO_PROJETO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Configuracao:
    url_banco: str
    extrator: str
    pasta_avaliacao: Path


def ler_configuracao() -> Configuracao:
    return Configuracao(
        url_banco=os.environ.get(
            "URL_BANCO", "postgresql+psycopg://alquimista:alquimista@localhost:5433/alquimista"
        ),
        extrator=os.environ.get("EXTRATOR", "falso"),
        pasta_avaliacao=Path(os.environ.get("PASTA_AVALIACAO", _RAIZ_DO_PROJETO / "avaliacao")),
    )
