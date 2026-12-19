"""Monta linhas digitáveis fictícias para os testes."""

from alquimista.regras.digitos import modulo_10
from alquimista.regras.linha_digitavel import verificador_do_codigo_de_barras

# 999 não pertence a nenhuma instituição na lista do Banco Central,
# então a linha passa na conta, mas não pode ser paga.
BANCO_INEXISTENTE = "999"


def montar_linha(
    fator: str, centavos: str, moeda: str = "9", campo_livre: str = "1234567890123456789012345"
) -> str:
    inicio = BANCO_INEXISTENTE + moeda
    geral = verificador_do_codigo_de_barras(inicio + fator + centavos + campo_livre)
    campos = inicio + campo_livre[:5], campo_livre[5:15], campo_livre[15:]
    return "".join(f"{campo}{modulo_10(campo)}" for campo in campos) + f"{geral}{fator}{centavos}"
