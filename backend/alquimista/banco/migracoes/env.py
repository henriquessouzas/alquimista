"""Usado pelo Alembic para aplicar as migrações."""

from alembic import context

from alquimista.banco.modelos import Base

conexao = context.config.attributes["conexao"]
context.configure(connection=conexao, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
