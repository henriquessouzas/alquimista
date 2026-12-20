"""Cria as tabelas de documentos, campos e motivos."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "documentos",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("tipo", sa.Text, nullable=False),
        sa.Column("situacao", sa.Text, nullable=False),
        sa.Column("erro", sa.Text),
        sa.Column(
            "enviado_em",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("nome_arquivo", sa.Text, nullable=False),
        sa.Column("tipo_mime", sa.Text, nullable=False),
        sa.Column("paginas", sa.Integer, nullable=False),
        sa.Column("hash_sha256", sa.Text, nullable=False, unique=True),
        sa.Column("conteudo", sa.LargeBinary, nullable=False),
        sa.Column("valor", sa.Numeric(12, 2)),
        sa.Column("data", sa.Date),
        sa.Column("chave_de_duplicata", sa.Text),
        sa.CheckConstraint(
            "situacao IN ('processando', 'aprovado', 'em_revisao', 'rejeitado', 'erro')",
            name="documentos_situacao_valida",
        ),
    )
    op.create_index("ix_documentos_enviado_em", "documentos", ["enviado_em"])
    op.create_index("ix_documentos_chave_de_duplicata", "documentos", ["chave_de_duplicata"])

    op.create_table(
        "campos",
        sa.Column(
            "documento_id",
            sa.Uuid,
            sa.ForeignKey("documentos.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("nome", sa.Text, primary_key=True),
        sa.Column("ordem", sa.Integer, nullable=False),
        sa.Column("valor_extraido", sa.Text),
        sa.Column("valor_corrigido", sa.Text),
    )

    op.create_table(
        "motivos",
        sa.Column("id", sa.Integer, sa.Identity(always=True), primary_key=True),
        sa.Column(
            "documento_id",
            sa.Uuid,
            sa.ForeignKey("documentos.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("codigo", sa.Text, nullable=False),
        sa.Column("campo", sa.Text),
    )
    op.create_index("ix_motivos_documento_id", "motivos", ["documento_id"])


def downgrade() -> None:
    op.drop_table("motivos")
    op.drop_table("campos")
    op.drop_table("documentos")
