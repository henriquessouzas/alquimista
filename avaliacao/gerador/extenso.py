"""Escreve valores e datas como aparecem em recibos brasileiros."""

from datetime import date
from decimal import Decimal

_ATE_19 = (
    "zero um dois três quatro cinco seis sete oito nove dez onze doze treze "
    "quatorze quinze dezesseis dezessete dezoito dezenove"
).split()
_DEZENAS = "_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
_CENTENAS = (
    "_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos"
).split()
_MESES = (
    "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro"
).split()


def numero_por_extenso(numero: int) -> str:
    """Números de 0 a 9999."""
    if not 0 <= numero <= 9999:
        raise ValueError(numero)
    if numero < 20:
        return _ATE_19[numero]
    if numero < 100:
        dezena, unidade = divmod(numero, 10)
        return _DEZENAS[dezena] + (f" e {_ATE_19[unidade]}" if unidade else "")
    if numero == 100:
        return "cem"
    if numero < 1000:
        centena, resto = divmod(numero, 100)
        return _CENTENAS[centena] + (f" e {numero_por_extenso(resto)}" if resto else "")

    milhar, resto = divmod(numero, 1000)
    inicio = "mil" if milhar == 1 else f"{_ATE_19[milhar]} mil"
    if not resto:
        return inicio
    # "mil e cem", "mil e vinte", mas "mil duzentos e dez".
    ligacao = " e " if resto < 100 or resto % 100 == 0 else " "
    return inicio + ligacao + numero_por_extenso(resto)


def valor_por_extenso(valor: Decimal) -> str:
    reais, centavos = divmod(int(valor * 100), 100)
    partes = []
    if reais:
        partes.append(f"{numero_por_extenso(reais)} {'real' if reais == 1 else 'reais'}")
    if centavos:
        nome = "centavo" if centavos == 1 else "centavos"
        partes.append(f"{numero_por_extenso(centavos)} {nome}")
    return " e ".join(partes)


def valor_em_reais(valor: Decimal) -> str:
    """Decimal("1250.9") vira "R$ 1.250,90"."""
    americano = f"{valor:,.2f}"
    return "R$ " + americano.replace(",", "_").replace(".", ",").replace("_", ".")


def data_numerica(data: date) -> str:
    return f"{data:%d/%m/%Y}"


def data_por_extenso(data: date) -> str:
    return f"{data.day} de {_MESES[data.month - 1]} de {data.year}"
