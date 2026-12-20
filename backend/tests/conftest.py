import os

import pytest
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError

from alquimista.banco.migrar import migrar

URL_PADRAO = "postgresql+psycopg://alquimista:alquimista@localhost:5433/alquimista_teste"


@pytest.fixture(scope="session")
def banco_de_teste():
    """Cria o banco de teste do zero e aplica as migrações."""
    url = make_url(os.environ.get("URL_BANCO_TESTE", URL_PADRAO))
    # Trava de segurança: os testes apagam tudo.
    assert url.database and url.database.endswith("_teste")

    servidor = create_engine(
        url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 3},
    )
    try:
        with servidor.connect() as conexao:
            conexao.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
            conexao.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError:
        if "URL_BANCO_TESTE" in os.environ:
            raise  # o banco foi pedido, então a falta dele é uma falha
        pytest.skip("PostgreSQL desligado. Ligue com: docker compose up -d banco")
    finally:
        servidor.dispose()

    engine = create_engine(url)
    migrar(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def engine(banco_de_teste: Engine) -> Engine:
    """Banco vazio para cada teste."""
    with banco_de_teste.begin() as conexao:
        conexao.execute(text("TRUNCATE documentos CASCADE"))
    return banco_de_teste
