from io import BytesIO

import pytest
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from alquimista.documentos import arquivo
from alquimista.documentos.arquivo import ArquivoRecusado, Recusa, conferir_arquivo


def criar_pdf(paginas: int, senha: str | None = None) -> bytes:
    saida = BytesIO()
    tela = Canvas(saida, encrypt=senha)
    for _ in range(paginas):
        tela.drawString(50, 50, "teste")
        tela.showPage()
    tela.save()
    return saida.getvalue()


def criar_imagem(formato: str) -> bytes:
    saida = BytesIO()
    Image.effect_noise((200, 200), 50).convert("RGB").save(saida, formato)
    return saida.getvalue()


@pytest.mark.parametrize(
    ("conteudo", "tipo", "paginas"),
    [
        (criar_pdf(1), "application/pdf", 1),
        (criar_pdf(3), "application/pdf", 3),
        (criar_imagem("JPEG"), "image/jpeg", 1),
        (criar_imagem("PNG"), "image/png", 1),
    ],
    ids=["pdf", "pdf-de-3-paginas", "jpg", "png"],
)
def test_aceita_pdf_jpg_e_png(conteudo, tipo, paginas):
    conferido = conferir_arquivo(conteudo)
    assert (conferido.tipo_mime, conferido.paginas) == (tipo, paginas)


@pytest.mark.parametrize(
    ("conteudo", "motivo"),
    [
        (b"", Recusa.VAZIO),
        (b"%PDF-" + b"0" * arquivo.TAMANHO_MAXIMO, Recusa.GRANDE_DEMAIS),
        (b"<html>oi</html>", Recusa.TIPO_NAO_ACEITO),
        (criar_imagem("GIF"), Recusa.TIPO_NAO_ACEITO),
        (b"%PDF-1.7 isto nao e um pdf", Recusa.ILEGIVEL),
        (criar_pdf(1, senha="segredo"), Recusa.ILEGIVEL),
        (criar_imagem("JPEG")[:2000], Recusa.ILEGIVEL),
        (criar_imagem("PNG")[:2000], Recusa.ILEGIVEL),
        (criar_pdf(4), Recusa.PAGINAS_DEMAIS),
    ],
    # Sem isto, o pytest usaria o arquivo inteiro como nome do teste.
    ids=lambda valor: str(valor) if isinstance(valor, Recusa) else "arquivo",
)
def test_recusa_arquivo_com_problema(conteudo, motivo):
    with pytest.raises(ArquivoRecusado) as recusa:
        conferir_arquivo(conteudo)
    assert recusa.value.motivo == motivo


def test_recusa_imagem_com_pixels_demais(monkeypatch):
    monkeypatch.setattr(arquivo, "PIXELS_MAXIMOS", 200 * 200 - 1)
    with pytest.raises(ArquivoRecusado) as recusa:
        conferir_arquivo(criar_imagem("PNG"))
    assert recusa.value.motivo == Recusa.GRANDE_DEMAIS
