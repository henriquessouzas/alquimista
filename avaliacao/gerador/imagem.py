"""Transforma o PDF em foto ou digitalização e salva no formato pedido."""

import time
from io import BytesIO
from random import Random

import pypdfium2
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

_PONTOS_POR_POLEGADA = 150
_DATA_FIXA = time.gmtime(0)  # evita que o PDF mude a cada execução


def pdf_para_imagem(pdf: bytes) -> Image.Image:
    with pypdfium2.PdfDocument(pdf) as documento:
        return documento[0].render(scale=_PONTOS_POR_POLEGADA / 72).to_pil().convert("RGB")


def entortar(imagem: Image.Image, sorteio: Random) -> Image.Image:
    """Simula uma foto: mesa ao fundo, papel girado, perspectiva e sombra."""
    mesa = (104, 82, 62)
    folga = int(max(imagem.size) * 0.08)
    foto = ImageOps.expand(imagem, border=folga, fill=mesa)
    angulo = sorteio.uniform(4, 9) * sorteio.choice([-1, 1])
    foto = foto.rotate(angulo, Image.Resampling.BICUBIC, expand=True, fillcolor=mesa)

    # Os cantos de origem ficam fora da foto, em distâncias diferentes.
    largura, altura = foto.size
    dx = [sorteio.uniform(0, 0.06) * largura for _ in range(4)]
    dy = [sorteio.uniform(0, 0.06) * altura for _ in range(4)]
    cantos = (
        *(-dx[0], -dy[0]),  # superior esquerdo
        *(-dx[1], altura + dy[1]),  # inferior esquerdo
        *(largura + dx[2], altura + dy[2]),  # inferior direito
        *(largura + dx[3], -dy[3]),  # superior direito
    )
    foto = foto.transform(
        foto.size, Image.Transform.QUAD, cantos, Image.Resampling.BICUBIC, fillcolor=mesa
    )

    # A sombra escurece um lado da foto em até 45%.
    sombra = Image.linear_gradient("L").rotate(sorteio.choice([0, 90, 180, 270]))
    sombra = sombra.point(lambda tom: 140 + tom * 115 // 255).resize(foto.size)
    escura = Image.new("RGB", foto.size)
    return Image.composite(foto, escura, sombra)


def piorar(imagem: Image.Image) -> Image.Image:
    """Simula pouca resolução, foco ruim e contraste baixo."""
    original = imagem.size
    pequena = imagem.resize((original[0] * 45 // 100, original[1] * 45 // 100))
    borrada = pequena.resize(original).filter(ImageFilter.GaussianBlur(1.2))
    return ImageEnhance.Contrast(borrada).enhance(0.55)


def salvar_imagem(imagem: Image.Image, formato: str, qualidade: int) -> bytes:
    arquivo = BytesIO()
    if formato == "pdf":  # como um documento digitalizado
        imagem.save(
            arquivo,
            "PDF",
            resolution=_PONTOS_POR_POLEGADA,
            quality=qualidade,
            creationDate=_DATA_FIXA,
            modDate=_DATA_FIXA,
        )
    elif formato == "jpg":
        imagem.save(arquivo, "JPEG", quality=qualidade)
    else:
        imagem.save(arquivo, "PNG", optimize=True)
    return arquivo.getvalue()
