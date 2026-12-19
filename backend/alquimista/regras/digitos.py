"""Somas usadas pelos dígitos verificadores de CPF, CNPJ e boleto."""

from collections.abc import Sequence


def soma_ponderada(valores: Sequence[int], peso_maximo: int) -> int:
    """Multiplica da direita para a esquerda por 2, 3, ... e soma.

    Depois de `peso_maximo`, o peso volta para 2.
    """
    quantidade_de_pesos = peso_maximo - 1
    return sum(
        valor * (2 + posicao % quantidade_de_pesos)
        for posicao, valor in enumerate(reversed(valores))
    )


def modulo_10(digitos: str) -> int:
    """Dígito dos três primeiros campos da linha digitável."""
    soma = 0
    for posicao, digito in enumerate(reversed(digitos)):
        produto = int(digito) * (2 if posicao % 2 == 0 else 1)
        # Produto de dois algarismos: soma os dois (18 vira 1 + 8).
        soma += produto // 10 + produto % 10
    return (10 - soma % 10) % 10
