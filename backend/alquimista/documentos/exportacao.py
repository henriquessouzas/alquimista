"""Exportação dos documentos aprovados em CSV."""

import csv
from collections.abc import Iterable
from io import StringIO

from alquimista.banco.modelos import Documento

COLUNAS = [
    "id",
    "arquivo",
    "emitente",
    "cpf_cnpj",
    "data",
    "valor_total",
    "valor_por_extenso",
    "descricao",
    "revisado_por_pessoa",
]

# Texto começando com um destes o Excel pode executar como fórmula.
_INICIO_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def gerar_csv(documentos: Iterable[Documento]) -> str:
    """Separado por ponto e vírgula e com vírgula nos centavos, como o Excel em português abre.

    Começa com a marca BOM, para o Excel reconhecer os acentos.
    """
    saida = StringIO()
    planilha = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    planilha.writerow(COLUNAS)
    for documento in documentos:
        campos = {campo.nome: campo.valor_final for campo in documento.campos}
        planilha.writerow(
            [
                documento.id,
                _texto(documento.nome_arquivo),
                _texto(campos.get("emitente")),
                _texto(campos.get("cpf_cnpj")),
                documento.data.strftime("%d/%m/%Y") if documento.data else "",
                str(documento.valor).replace(".", ",") if documento.valor is not None else "",
                _texto(campos.get("valor_por_extenso")),
                _texto(campos.get("descricao")),
                "sim" if documento.revisado_em else "não",
            ]
        )
    return "\ufeff" + saida.getvalue()


def _texto(valor: str | None) -> str:
    """O texto veio de um documento de fora: não pode virar fórmula na planilha."""
    if not valor:
        return ""
    if valor.startswith(_INICIO_DE_FORMULA):
        return "'" + valor
    return valor
