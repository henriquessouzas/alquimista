"""Formato fixo dos campos extraídos de um documento.

Tudo é texto, inclusive valor e data. Assim, um valor ilegível como
"2026-02-31" chega até as regras e vira motivo de revisão, em vez de
derrubar o processamento. Também garante que nenhum `float` entre no sistema.

Formatos esperados: data "AAAA-MM-DD" e valor "1250.90".
Campo que não aparece no documento vem como `None`.
"""

from pydantic import BaseModel, ConfigDict


class CamposExtraidos(BaseModel):
    # strict: recusa número no lugar de texto. forbid: recusa campo inventado.
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class CamposRecibo(CamposExtraidos):
    emitente: str | None
    cpf_cnpj: str | None
    data: str | None
    valor_total: str | None
    valor_por_extenso: str | None
    """Como está escrito: "cem reais". Opcional, pois nem todo recibo traz."""
    descricao: str | None


class CamposBoleto(CamposExtraidos):
    beneficiario: str | None
    cpf_cnpj: str | None
    pagador: str | None
    vencimento: str | None
    valor: str | None
    numero_documento: str | None
    linha_digitavel: str | None
