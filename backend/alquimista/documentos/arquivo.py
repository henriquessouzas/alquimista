"""Conferência do arquivo enviado: tipo real, tamanho e número de páginas."""

from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO
from threading import Lock

import pypdfium2
from PIL import Image

TAMANHO_MAXIMO = 10 * 1024 * 1024
PAGINAS_MAXIMAS = 3
PIXELS_MAXIMOS = 40_000_000

# O PDFium não pode ser usado por duas requisições ao mesmo tempo.
_USO_DO_PDFIUM = Lock()


class Recusa(StrEnum):
    VAZIO = "arquivo_vazio"
    GRANDE_DEMAIS = "arquivo_grande_demais"
    TIPO_NAO_ACEITO = "tipo_nao_aceito"
    ILEGIVEL = "arquivo_ilegivel"
    PAGINAS_DEMAIS = "paginas_demais"


_MENSAGENS = {
    Recusa.VAZIO: "O arquivo está vazio.",
    Recusa.GRANDE_DEMAIS: "O arquivo passa do limite de 10 MB ou de 40 megapixels.",
    Recusa.TIPO_NAO_ACEITO: "Envie um arquivo PDF, JPG ou PNG.",
    Recusa.ILEGIVEL: "O arquivo está corrompido ou protegido por senha.",
    Recusa.PAGINAS_DEMAIS: f"O PDF passa do limite de {PAGINAS_MAXIMAS} páginas.",
}


class ArquivoRecusado(Exception):
    def __init__(self, motivo: Recusa):
        super().__init__(_MENSAGENS[motivo])
        self.motivo = motivo


@dataclass(frozen=True)
class ArquivoConferido:
    tipo_mime: str
    paginas: int


def conferir_arquivo(conteudo: bytes) -> ArquivoConferido:
    """Olha o conteúdo, e não a extensão, que pode estar errada ou ser falsa."""
    if not conteudo:
        raise ArquivoRecusado(Recusa.VAZIO)
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ArquivoRecusado(Recusa.GRANDE_DEMAIS)

    # Cada tipo de arquivo começa sempre com os mesmos bytes.
    if conteudo.startswith(b"%PDF-"):
        return ArquivoConferido("application/pdf", _contar_paginas(conteudo))
    if conteudo.startswith(b"\xff\xd8\xff"):
        _conferir_imagem(conteudo, "JPEG")
        return ArquivoConferido("image/jpeg", 1)
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        _conferir_imagem(conteudo, "PNG")
        return ArquivoConferido("image/png", 1)
    raise ArquivoRecusado(Recusa.TIPO_NAO_ACEITO)


def _contar_paginas(conteudo: bytes) -> int:
    try:
        with _USO_DO_PDFIUM, pypdfium2.PdfDocument(conteudo) as pdf:
            paginas = len(pdf)
    except pypdfium2.PdfiumError:
        raise ArquivoRecusado(Recusa.ILEGIVEL) from None
    if paginas == 0:
        raise ArquivoRecusado(Recusa.ILEGIVEL)
    if paginas > PAGINAS_MAXIMAS:
        raise ArquivoRecusado(Recusa.PAGINAS_DEMAIS)
    return paginas


def _conferir_imagem(conteudo: bytes, formato: str) -> None:
    try:
        with Image.open(BytesIO(conteudo), formats=[formato]) as imagem:
            # Antes de abrir por inteiro: um arquivo pequeno pode virar uma imagem enorme.
            if imagem.width * imagem.height > PIXELS_MAXIMOS:
                raise ArquivoRecusado(Recusa.GRANDE_DEMAIS)
            imagem.load()
    except Image.DecompressionBombError:
        raise ArquivoRecusado(Recusa.GRANDE_DEMAIS) from None
    except (OSError, SyntaxError, ValueError):
        raise ArquivoRecusado(Recusa.ILEGIVEL) from None


def desenhar_pagina(conteudo: bytes, pagina: int) -> bytes:
    """Uma página do PDF como PNG. Assim o navegador nunca abre o PDF enviado."""
    with _USO_DO_PDFIUM, pypdfium2.PdfDocument(conteudo) as pdf:
        if not 1 <= pagina <= len(pdf):
            raise IndexError(pagina)
        imagem = pdf[pagina - 1].render(scale=2).to_pil()
    saida = BytesIO()
    imagem.save(saida, "PNG", optimize=True)
    return saida.getvalue()
