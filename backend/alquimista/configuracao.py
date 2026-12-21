"""Configuração lida das variáveis de ambiente."""

import os
from dataclasses import dataclass
from pathlib import Path

_RAIZ_DO_PROJETO = Path(__file__).resolve().parents[2]
MODELO_GEMINI_PADRAO = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class Configuracao:
    url_banco: str
    extrator: str
    pasta_avaliacao: Path
    chave_gemini: str
    modelo_gemini: str
    pasta_tela: Path | None = None


def ler_configuracao() -> Configuracao:
    return Configuracao(
        url_banco=os.environ.get(
            "URL_BANCO", "postgresql+psycopg://alquimista:alquimista@localhost:5433/alquimista"
        ),
        extrator=os.environ.get("EXTRATOR", "falso"),
        pasta_avaliacao=Path(os.environ.get("PASTA_AVALIACAO", _RAIZ_DO_PROJETO / "avaliacao")),
        chave_gemini=os.environ.get("GEMINI_API_KEY", "").strip(),
        modelo_gemini=os.environ.get("MODELO_GEMINI", "").strip() or MODELO_GEMINI_PADRAO,
        # A tela já compilada. Sem ela, a API funciona sozinha.
        pasta_tela=Path(os.environ["PASTA_TELA"]) if os.environ.get("PASTA_TELA") else None,
    )
