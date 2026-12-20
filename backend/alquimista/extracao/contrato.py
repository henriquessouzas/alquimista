"""O que todo extrator precisa oferecer. O resto do sistema só conhece isto."""

from typing import Protocol

from alquimista.documentos.campos import CamposRecibo


class FalhaNaExtracao(Exception):
    """O extrator não conseguiu ler o documento. A mensagem aparece para o usuário."""


class ExtratorDocumento(Protocol):
    def extrair(self, conteudo: bytes, tipo_mime: str) -> CamposRecibo:
        """Devolve os campos ou levanta `FalhaNaExtracao`."""
        ...
