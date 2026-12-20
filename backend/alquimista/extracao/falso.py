"""Extrator sem IA: reconhece os documentos fictícios e devolve o gabarito."""

import hashlib
import json
from pathlib import Path

from alquimista.documentos.campos import CamposRecibo
from alquimista.extracao.contrato import FalhaNaExtracao


class ExtratorFalso:
    def __init__(self, pasta_avaliacao: Path):
        self._respostas: dict[str, CamposRecibo] = {}
        for gabarito in sorted(pasta_avaliacao.glob("*/gabarito.json")):
            for documento in json.loads(gabarito.read_text(encoding="utf-8"))["documentos"]:
                conteudo = (gabarito.parent / documento["arquivo"]).read_bytes()
                self._respostas[_hash(conteudo)] = CamposRecibo(**documento["campos"])

    def extrair(self, conteudo: bytes, tipo_mime: str) -> CamposRecibo:
        try:
            return self._respostas[_hash(conteudo)]
        except KeyError:
            raise FalhaNaExtracao(
                "O extrator falso só conhece os documentos da pasta avaliacao."
            ) from None


def _hash(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()
