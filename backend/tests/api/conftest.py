import pytest
from api.apoio import HOJE
from fastapi.testclient import TestClient

from alquimista.api.aplicacao import criar_app


@pytest.fixture
def abrir(engine):
    """Cria um cliente da API com o extrator escolhido."""
    abertos = []

    def _abrir(extrator):
        cliente = TestClient(criar_app(engine, extrator, hoje=lambda: HOJE))
        abertos.append(cliente)
        return cliente.__enter__()

    yield _abrir
    for cliente in abertos:
        cliente.__exit__(None, None, None)
