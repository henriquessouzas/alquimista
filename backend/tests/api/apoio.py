"""Peças comuns aos testes da API."""

from datetime import date
from io import BytesIO

from PIL import Image

from alquimista.documentos.campos import CamposRecibo

HOJE = date(2026, 12, 19)
CAMPOS = {
    "emitente": "Oficina Fictícia",
    "cpf_cnpj": "12.ABC.345/01DE-35",
    "data": "2026-12-10",
    "valor_total": "350.00",
    "valor_por_extenso": None,
    "descricao": "Conserto de bicicleta",
}


class ExtratorProgramado:
    """Responde o que o teste mandar."""

    def __init__(self, resposta=None):
        self.resposta = resposta or CamposRecibo(**CAMPOS)

    def extrair(self, conteudo, tipo_mime):
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta


def imagem(cor: int = 0) -> bytes:
    saida = BytesIO()
    Image.new("RGB", (20, 20), (cor, 0, 0)).save(saida, "PNG")
    return saida.getvalue()


def enviar(cliente, conteudo=None, nome="recibo.png"):
    return cliente.post("/documentos", files={"arquivo": (nome, conteudo or imagem())})


def codigos(documento):
    return [motivo["codigo"] for motivo in documento["motivos"]]
