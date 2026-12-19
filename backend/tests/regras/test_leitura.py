from datetime import date
from decimal import Decimal

import pytest

from alquimista.regras.leitura import ler_data, ler_valor


@pytest.mark.parametrize(
    ("texto", "valor"), [("1250.90", "1250.90"), ("10", "10"), ("0.1", "0.1"), ("-5.00", "-5")]
)
def test_le_valor_exato(texto, valor):
    assert ler_valor(texto) == Decimal(valor)


@pytest.mark.parametrize(
    "texto", ["1.250,90", "1,250.90", "R$ 10", "10.999", "NaN", "Infinity", "1e5", "", "1" * 11]
)
def test_recusa_valor_ambiguo_ou_fora_do_formato(texto):
    assert ler_valor(texto) is None


def test_le_data():
    assert ler_data("2024-02-29") == date(2024, 2, 29)


@pytest.mark.parametrize(
    "texto", ["2026-02-31", "2025-02-29", "19/12/2026", "20261219", "", "hoje"]
)
def test_recusa_data_inexistente_ou_fora_do_formato(texto):
    assert ler_data(texto) is None
