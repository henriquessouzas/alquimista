"""Leitura de valores por extenso: "mil e cem reais" vira Decimal("1100.00")."""

import re
import unicodedata
from decimal import Decimal

_UNIDADES = {
    palavra: numero
    for numero, palavras in enumerate(
        (
            "um/uma/hum dois/duas tres quatro cinco seis sete oito nove dez onze doze treze "
            "quatorze/catorze quinze dezesseis dezessete dezoito dezenove"
        ).split(),
        start=1,
    )
    for palavra in palavras.split("/")
}
_DEZENAS = {
    palavra: numero * 10
    for numero, palavra in enumerate(
        "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split(), start=2
    )
}
_CENTENAS = {
    palavra: numero * 100
    for numero, palavra in enumerate(
        (
            "cento duzentos trezentos quatrocentos quinhentos "
            "seiscentos setecentos oitocentos novecentos"
        ).split(),
        start=1,
    )
}


def ler_valor_por_extenso(texto: str) -> Decimal | None:
    """Lê valores até 999.999,99. Devolve `None` se não reconhecer o texto."""
    sem_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    palavras = [p for p in re.findall(r"[a-z0-9]+", sem_acentos.lower()) if p != "e"]

    reais = centavos = 0
    if "real" in palavras or "reais" in palavras:
        fim = palavras.index("reais" if "reais" in palavras else "real")
        reais, palavras = _ler_numero(palavras[:fim]), palavras[fim + 1 :]
    elif not palavras:
        return None
    if palavras:
        if palavras[-1] not in ("centavo", "centavos"):
            return None
        centavos = _ler_ate_999(palavras[:-1])

    if reais is None or centavos is None or centavos > 99:
        return None
    return Decimal(reais * 100 + centavos).scaleb(-2)


def _ler_numero(palavras: list[str]) -> int | None:
    if "mil" not in palavras:
        return _ler_ate_999(palavras)
    posicao = palavras.index("mil")
    antes, depois = palavras[:posicao], palavras[posicao + 1 :]
    milhares = _ler_ate_999(antes) if antes else 1
    resto = _ler_ate_999(depois) if depois else 0
    return None if milhares is None or resto is None else milhares * 1000 + resto


def _ler_ate_999(palavras: list[str]) -> int | None:
    if palavras == ["cem"]:
        return 100
    total = 0
    restantes = list(palavras)
    # Nesta ordem, "vinte e trinta" ou "dois e cento" não são aceitos.
    for grupo in (_CENTENAS, _DEZENAS, _UNIDADES):
        if not restantes or restantes[0] not in grupo:
            continue
        if grupo is _UNIDADES and total % 100 and grupo[restantes[0]] > 9:
            return None  # "vinte e doze" não existe
        total += grupo[restantes.pop(0)]
    return total if total and not restantes else None
