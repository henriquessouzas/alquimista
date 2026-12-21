"""Guarda quando uma pessoa aprovou ou rejeitou o documento."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.add_column("documentos", sa.Column("revisado_em", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("documentos", "revisado_em")
