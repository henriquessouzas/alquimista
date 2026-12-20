"""Formato das respostas da API."""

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
        motivos=[
            MotivoDeRevisao(
                codigo=motivo.codigo,
                campo=motivo.campo,
                mensagem=MotivoDaRegra(Codigo(motivo.codigo)).mensagem,
            )
            for motivo in documento.motivos
        ],
    )
