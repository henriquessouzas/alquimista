"""Validação de CPF e CNPJ, incluindo o CNPJ alfanumérico."""

import re

from alquimista.regras.digitos import soma_ponderada

_SEPARADORES = re.compile(r"[.\-/\s]")
_CPF = re.compile(r"[0-9]{11}")
# Só os 12 primeiros caracteres podem ter letras. Os verificadores são números.
_CNPJ = re.compile(r"[0-9A-Z]{12}[0-9]{2}")


def limpar(texto: str) -> str:
    """Tira a pontuação e usa letras maiúsculas."""
    return _SEPARADORES.sub("", texto).upper()


def cpf_cnpj_valido(texto: str) -> bool:
    codigo = limpar(texto)
    if len(set(codigo)) == 1:
        # 000..., 111... passam na conta, mas não são documentos reais.
        return False
    if _CPF.fullmatch(codigo) or _CNPJ.fullmatch(codigo):
        return codigo == completar_verificadores(codigo[:-2])
    return False


def completar_verificadores(base: str) -> str:
    """Recebe o CPF ou CNPJ sem os dois últimos dígitos e devolve completo."""
    # No CPF o peso cresce sem reiniciar, até 11. No CNPJ vai de 2 a 9.
    peso_maximo = 11 if len(base) == 9 else 9
    for _ in range(2):  # o segundo dígito inclui o primeiro na conta
        base += _verificador(base, peso_maximo)
    return base


def _verificador(base: str, peso_maximo: int) -> str:
    # Código ASCII menos 48: "0" a "9" valem 0 a 9, "A" vale 17, "B" vale 18...
    valores = [ord(caractere) - 48 for caractere in base]
    resto = soma_ponderada(valores, peso_maximo) % 11
    return "0" if resto < 2 else str(11 - resto)
