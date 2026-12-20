"""Deixa o banco na versão mais nova. Uso: python -m alquimista.banco.migrar"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine

from alquimista.configuracao import ler_configuracao


def migrar(engine: Engine) -> None:
    alembic = Config()
    alembic.set_main_option("script_location", str(Path(__file__).parent / "migracoes"))
    with engine.begin() as conexao:
        alembic.attributes["conexao"] = conexao
        command.upgrade(alembic, "head")


if __name__ == "__main__":
    migrar(create_engine(ler_configuracao().url_banco))
    print("Banco atualizado.")
