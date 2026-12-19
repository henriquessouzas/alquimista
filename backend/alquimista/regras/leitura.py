"""Conversão do texto extraído para os tipos usados nas regras."""

import re
from datetime import date
from decimal import Decimal

# Até 10 dígitos inteiros e 2 decimais: cabe em NUMERIC(12, 2).
_VALOR = re.compile(r"-?[0-9]{1,10}(\.[0-9]{1,2})?")
_DATA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def ler_valor(texto: str) -> Decimal | None:
    texto = texto.strip()
    return Decimal(texto) if _VALOR.fullmatch(texto) else None


def ler_data(texto: str) -> date | None:
    texto = texto.strip()
    if not _DATA.fullmatch(texto):
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:  # formato certo, mas a data não existe: 2026-02-31
        return None
