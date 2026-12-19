"""Leitura e conferência da linha digitável do boleto bancário (47 dígitos).

AAABC.CCCCX DDDDD.DDDDDY EEEEE.EEEEEZ K FFFFVVVVVVVVVV

A  banco                     K  verificador geral
B  moeda (9 = real)          F  fator de vencimento
C, D, E  campo livre         V  valor em centavos
X, Y, Z  verificador de cada campo
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from alquimista.regras.digitos import modulo_10, soma_ponderada
from alquimista.regras.motivos import Codigo

_BASE_DO_FATOR = date(1997, 10, 7)
# O fator tem 4 dígitos. Depois de 9999 (21/02/2025), voltou para 1000 (22/02/2025).
_DIAS_POR_CICLO = 9000


class LinhaDigitavelInvalida(Exception):
    def __init__(self, codigo: Codigo):
        super().__init__(codigo)
        self.codigo = codigo


@dataclass(frozen=True)
class LinhaDigitavel:
    banco: str
    vencimentos_possiveis: tuple[date, ...]
    """Vazio quando a linha não informa o vencimento."""
    valor: Decimal | None
    """`None` quando a linha não informa o valor."""


def ler_linha_digitavel(texto: str) -> LinhaDigitavel:
    linha = re.sub(r"[.\-\s]", "", texto)

    if re.fullmatch(r"8[0-9]{47}", linha):
        # Contas de consumo e tributos têm outro formato, fora do escopo.
        raise LinhaDigitavelInvalida(Codigo.LINHA_DE_ARRECADACAO)
    if not re.fullmatch(r"[0-9]{47}", linha):
        raise LinhaDigitavelInvalida(Codigo.LINHA_FORMATO_INVALIDO)

    campos = linha[0:10], linha[10:21], linha[21:32]
    verificador_geral, fator, centavos = linha[32], linha[33:37], linha[37:47]

    if any(modulo_10(campo[:-1]) != int(campo[-1]) for campo in campos):
        raise LinhaDigitavelInvalida(Codigo.LINHA_DIGITO_INVALIDO)

    banco_e_moeda = campos[0][:4]
    campo_livre = campos[0][4:-1] + campos[1][:-1] + campos[2][:-1]
    # Ordem do código de barras, sem a posição do próprio verificador.
    if verificador_do_codigo_de_barras(banco_e_moeda + fator + centavos + campo_livre) != int(
        verificador_geral
    ):
        raise LinhaDigitavelInvalida(Codigo.LINHA_DIGITO_INVALIDO)

    if banco_e_moeda[3] != "9":
        raise LinhaDigitavelInvalida(Codigo.LINHA_MOEDA_NAO_SUPORTADA)

    return LinhaDigitavel(
        banco=banco_e_moeda[:3],
        vencimentos_possiveis=_vencimentos_possiveis(int(fator)),
        valor=Decimal(centavos).scaleb(-2) if int(centavos) else None,
    )


def verificador_do_codigo_de_barras(digitos: str) -> int:
    """Módulo 11 sobre os 43 dígitos. Resultados 0, 10 e 11 viram 1."""
    resultado = 11 - soma_ponderada([int(digito) for digito in digitos], peso_maximo=9) % 11
    return 1 if resultado in (10, 11) else resultado


def _vencimentos_possiveis(fator: int) -> tuple[date, ...]:
    """O mesmo fator indica uma data antes e outra depois do reinício de 2025.

    O número sozinho não diz qual é a certa, então as duas são devolvidas.
    """
    if fator < 1000:
        # 0000 significa "sem vencimento". De 0001 a 0999 não são usados.
        return ()
    antes = _BASE_DO_FATOR + timedelta(days=fator)
    return antes, antes + timedelta(days=_DIAS_POR_CICLO)
