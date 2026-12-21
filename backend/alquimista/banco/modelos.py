"""Tabelas do banco."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    LargeBinary,
    Numeric,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class SituacaoDocumento(StrEnum):
    PROCESSANDO = "processando"
    APROVADO = "aprovado"
    EM_REVISAO = "em_revisao"
    REJEITADO = "rejeitado"
    ERRO = "erro"


class Base(DeclarativeBase):
    type_annotation_map = {
        str: Text,
        datetime: DateTime(timezone=True),
        Decimal: Numeric(12, 2),
    }


class Documento(Base):
    __tablename__ = "documentos"
    __table_args__ = (
        CheckConstraint(
            "situacao IN ('processando', 'aprovado', 'em_revisao', 'rejeitado', 'erro')",
            name="documentos_situacao_valida",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tipo: Mapped[str]
    situacao: Mapped[str]
    erro: Mapped[str | None]
    enviado_em: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
    # Preenchido quando uma pessoa aprova ou rejeita. Vazio no aprovado automático.
    revisado_em: Mapped[datetime | None]

    nome_arquivo: Mapped[str]
    tipo_mime: Mapped[str]
    paginas: Mapped[int]
    hash_sha256: Mapped[str] = mapped_column(unique=True)
    # Só é lido do banco quando alguém pede o arquivo.
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)

    # Valor e data convertidos pelas regras. O texto original fica em `campos`.
    valor: Mapped[Decimal | None]
    data: Mapped[date | None]
    chave_de_duplicata: Mapped[str | None] = mapped_column(index=True)

    campos: Mapped[list["Campo"]] = relationship(order_by="Campo.ordem")
    motivos: Mapped[list["Motivo"]] = relationship(order_by="Motivo.id")


class Campo(Base):
    """Um campo do documento. O valor da IA nunca é substituído pela correção.

    `valor_corrigido`: `None` quando a pessoa não mudou nada e `""` quando ela apagou o campo.
    """

    __tablename__ = "campos"

    documento_id: Mapped[UUID] = mapped_column(
        ForeignKey("documentos.id", ondelete="CASCADE"), primary_key=True
    )
    nome: Mapped[str] = mapped_column(primary_key=True)
    ordem: Mapped[int]
    valor_extraido: Mapped[str | None]
    valor_corrigido: Mapped[str | None]

    @property
    def valor_final(self) -> str | None:
        if self.valor_corrigido is None:
            return self.valor_extraido
        return self.valor_corrigido or None


class Motivo(Base):
    __tablename__ = "motivos"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    documento_id: Mapped[UUID] = mapped_column(
        ForeignKey("documentos.id", ondelete="CASCADE"), index=True
    )
    codigo: Mapped[str]
    campo: Mapped[str | None]
