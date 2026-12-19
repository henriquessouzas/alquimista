from datetime import date
from decimal import Decimal

import pytest
from boleto_ficticio import montar_linha

from alquimista.regras.linha_digitavel import LinhaDigitavelInvalida, ler_linha_digitavel
from alquimista.regras.motivos import Codigo

# Exemplo calculado passo a passo no manual do Santander (abril de 2025).
EXEMPLO_DO_MANUAL = "03399.02827 03356.661243 57800.201014 8 20460000027371"


def codigo_do_erro(texto: str) -> Codigo:
    with pytest.raises(LinhaDigitavelInvalida) as erro:
        ler_linha_digitavel(texto)
    return erro.value.codigo


def test_le_o_exemplo_do_manual():
    linha = ler_linha_digitavel(EXEMPLO_DO_MANUAL)

    assert linha.banco == "033"
    assert linha.valor == Decimal("273.71")
    assert linha.vencimentos_possiveis == (date(2003, 5, 15), date(2028, 1, 4))


@pytest.mark.parametrize(
    ("fator", "vencimento"),
    [
        ("1156", date(2000, 12, 6)),  # exemplos do manual, antes do reinício
        ("1180", date(2000, 12, 30)),
        ("9999", date(2025, 2, 21)),  # último dia do primeiro ciclo
        ("1000", date(2025, 2, 22)),  # exemplos do manual, depois do reinício
        ("1001", date(2025, 2, 23)),
        ("1002", date(2025, 2, 24)),
    ],
)
def test_fator_de_vencimento(fator, vencimento):
    linha = ler_linha_digitavel(montar_linha(fator, "0000010000"))
    assert vencimento in linha.vencimentos_possiveis


def test_linha_sem_valor_e_sem_vencimento():
    linha = ler_linha_digitavel(montar_linha("0000", "0000000000"))
    assert linha.valor is None
    assert linha.vencimentos_possiveis == ()


@pytest.mark.parametrize("posicao", range(32))
def test_percebe_um_digito_trocado_nos_tres_primeiros_campos(posicao):
    linha = montar_linha("1300", "0000010000")
    for digito in set("0123456789") - {linha[posicao]}:
        trocada = linha[:posicao] + digito + linha[posicao + 1 :]
        assert codigo_do_erro(trocada) == Codigo.LINHA_DIGITO_INVALIDO


def test_percebe_verificador_geral_errado():
    linha = EXEMPLO_DO_MANUAL.replace(" 8 ", " 7 ")
    assert codigo_do_erro(linha) == Codigo.LINHA_DIGITO_INVALIDO


def test_percebe_valor_alterado():
    linha = EXEMPLO_DO_MANUAL.replace("27371", "27372")
    assert codigo_do_erro(linha) == Codigo.LINHA_DIGITO_INVALIDO


@pytest.mark.parametrize("texto", ["", "123", EXEMPLO_DO_MANUAL[:-1], EXEMPLO_DO_MANUAL + "0", "A"])
def test_recusa_formato_errado(texto):
    assert codigo_do_erro(texto) == Codigo.LINHA_FORMATO_INVALIDO


def test_identifica_conta_de_consumo():
    assert codigo_do_erro("8" + "0" * 47) == Codigo.LINHA_DE_ARRECADACAO


def test_recusa_outra_moeda():
    linha = montar_linha("1300", "0000010000", moeda="8")
    assert codigo_do_erro(linha) == Codigo.LINHA_MOEDA_NAO_SUPORTADA
