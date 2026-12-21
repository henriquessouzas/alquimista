"""Formato das respostas da API."""

from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from alquimista.banco.modelos import Documento, SituacaoDocumento
from alquimista.regras.motivos import Codigo
from alquimista.regras.motivos import Motivo as MotivoDaRegra


class DocumentoResumido(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tipo: str
    situacao: SituacaoDocumento
    nome_arquivo: str
    enviado_em: datetime
    revisado_em: datetime | None
    valor: Decimal | None
    data: date | None


class CampoDoDocumento(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nome: str
    valor_extraido: str | None
    valor_corrigido: str | None


class MotivoDeRevisao(BaseModel):
    codigo: Codigo
    campo: str | None
    mensagem: str
    impede_aprovacao: bool


class Conferencia(BaseModel):
    """Resultado das regras nos campos corrigidos, antes de aprovar."""

    motivos: list[MotivoDeRevisao]
    pode_aprovar: bool


class DocumentoCompleto(DocumentoResumido):
    erro: str | None
    tipo_mime: str
    paginas: int
    campos: list[CampoDoDocumento]
    motivos: list[MotivoDeRevisao]


class DocumentoEnviado(BaseModel):
    ja_enviado: bool
    documento: DocumentoCompleto


def montar_documento(documento: Documento) -> DocumentoCompleto:
    resumo = DocumentoResumido.model_validate(documento)
    return DocumentoCompleto(
        **resumo.model_dump(),
        erro=documento.erro,
        tipo_mime=documento.tipo_mime,
        paginas=documento.paginas,
        campos=[CampoDoDocumento.model_validate(campo) for campo in documento.campos],
        motivos=montar_motivos(
            MotivoDaRegra(Codigo(motivo.codigo), motivo.campo) for motivo in documento.motivos
        ),
    )


def montar_motivos(motivos: Iterable[MotivoDaRegra]) -> list[MotivoDeRevisao]:
    return [
        MotivoDeRevisao(
            codigo=motivo.codigo,
            campo=motivo.campo,
            mensagem=motivo.mensagem,
            impede_aprovacao=motivo.impede_aprovacao,
        )
        for motivo in motivos
    ]
