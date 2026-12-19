"""Chave que identifica documentos com os mesmos dados principais."""

import re
import unicodedata
from datetime import date
from decimal import Decimal

from alquimista.regras.cpf_cnpj import cpf_cnpj_valido, limpar


def chave_de_duplicata(
    tipo: str,
    emitente: str | None,
    cpf_cnpj: str | None,
    valor: Decimal | None,
    data: date | None,
    numero: str | None = None,
) -> str | None:
    """Documentos com a mesma chave são possíveis duplicatas.

    Devolve `None` quando faltam dados para comparar.
    """
    if cpf_cnpj and cpf_cnpj_valido(cpf_cnpj):
        # O CPF ou CNPJ é melhor que o nome, que pode vir abreviado.
        quem = limpar(cpf_cnpj)
    else:
        quem = _simplificar(emitente or "")

    if not quem or valor is None or data is None:
        return None
    return "|".join([tipo, quem, f"{valor:.2f}", data.isoformat(), _simplificar(numero or "")])


def _simplificar(texto: str) -> str:
    """Tira acentos, pontuação e diferença entre maiúsculas e minúsculas."""
    sem_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sem_acentos.lower())
