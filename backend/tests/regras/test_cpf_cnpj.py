import pytest

from alquimista.regras.cpf_cnpj import cpf_cnpj_valido


@pytest.mark.parametrize(
    "texto",
    [
        "100.000.987-44",  # exemplo da Receita (NE CIEF/CSAR 17/1991)
        "60.602.224/0001-03",  # exemplo da Receita (NE CIEF/CSAR 17/1991)
        "12.ABC.345/01DE-35",  # exemplo da Receita (manual do CNPJ alfanumérico)
        "12ABC34501DE35",
        "12.abc.345/01de-35",
        " 100 000 987 44 ",
    ],
)
def test_aceita_documentos_validos(texto):
    assert cpf_cnpj_valido(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "100.000.987-45",  # segundo verificador errado
        "100.000.987-54",  # primeiro verificador errado
        "60.602.224/0001-04",
        "12.ABC.345/01DE-36",
        "12.ABD.345/01DE-35",  # letra trocada
        "12.ABC.345/01DE-3A",  # verificador não pode ser letra
        "111.111.111-11",
        "00.000.000/0000-00",
        "1000009874",  # um dígito a menos
        "ABC.000.987-44",  # CPF não tem letras
        "١٠٠٠٠٠٩٨٧٤٤",  # algarismos que não são ASCII
        "",
        "não informado",
    ],
)
def test_recusa_documentos_invalidos(texto):
    assert not cpf_cnpj_valido(texto)
