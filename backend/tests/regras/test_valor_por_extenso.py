from decimal import Decimal

import pytest

from alquimista.regras.extenso import ler_valor_por_extenso
from avaliacao.gerador.extenso import valor_por_extenso


@pytest.mark.parametrize(
    ("texto", "valor"),
    [
        ("Cem reais", "100"),
        ("HUM MIL REAIS", "1000"),
        ("mil, duzentos e dez reais e catorze centavos", "1210.14"),
        ("tres mil e cem reais", "3100"),  # sem acento
        ("cento e vinte mil reais", "120000"),
        ("um real", "1"),
        ("cinquenta centavos", "0.50"),
    ],
)
def test_le_variacoes_de_escrita(texto, valor):
    assert ler_valor_por_extenso(texto) == Decimal(valor)


def test_le_tudo_que_o_gerador_escreve():
    for reais in range(10_000):
        valor = Decimal(f"{reais}.{reais % 99 + 1:02}")
        assert ler_valor_por_extenso(valor_por_extenso(valor)) == valor


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "reais",
        "trezentos",
        "vinte e trinta reais",
        "vinte e doze reais",
        "cem e dois reais",
        "dez reais e cento e dois centavos",
        "dez reais e cinquenta",
        "um milhão de reais",
        "mil mil reais",
        "350 reais",
        "trezentos reais ou mais",
    ],
)
def test_recusa_o_que_nao_reconhece(texto):
    assert ler_valor_por_extenso(texto) is None
