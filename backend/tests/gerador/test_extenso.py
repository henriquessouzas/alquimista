from datetime import date
from decimal import Decimal

import pytest

from avaliacao.gerador.extenso import data_por_extenso, valor_em_reais, valor_por_extenso


@pytest.mark.parametrize(
    ("valor", "texto"),
    [
        ("0.01", "um centavo"),
        ("1.00", "um real"),
        ("16.50", "dezesseis reais e cinquenta centavos"),
        ("100.00", "cem reais"),
        ("101.00", "cento e um reais"),
        ("342.21", "trezentos e quarenta e dois reais e vinte e um centavos"),
        ("1000.00", "mil reais"),
        ("1100.00", "mil e cem reais"),
        ("1020.00", "mil e vinte reais"),
        ("2583.23", "dois mil quinhentos e oitenta e três reais e vinte e três centavos"),
    ],
)
def test_valor_por_extenso(valor, texto):
    assert valor_por_extenso(Decimal(valor)) == texto


def test_formatos_brasileiros():
    assert valor_em_reais(Decimal("1250.9")) == "R$ 1.250,90"
    assert data_por_extenso(date(2026, 3, 6)) == "6 de março de 2026"
