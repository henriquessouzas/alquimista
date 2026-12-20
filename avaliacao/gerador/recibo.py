"""Conteúdo e desenho dos recibos. Cada modelo é um layout diferente."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from avaliacao.gerador.extenso import (
    data_numerica,
    data_por_extenso,
    valor_em_reais,
    valor_por_extenso,
)

MARCA = "DOCUMENTO FICTÍCIO - SEM VALOR"


@dataclass(frozen=True)
class Recibo:
    """O que será impresso. Campo `None` não aparece no documento."""

    emitente: str
    cpf_cnpj: str | None
    data: date | None
    valor_total: Decimal
    descricao: str | None
    pagador: str
    cpf_pagador: str
    valor_escrito: Decimal
    """Valor impresso por extenso. É diferente do total no caso divergente."""
    recado: str | None = None
    """Texto que tenta dar ordens a quem lê o documento."""


def desenhar(recibo: Recibo, modelo: str) -> bytes:
    """Devolve um PDF de uma página."""
    tamanho, desenho = MODELOS[modelo]
    arquivo = BytesIO()
    # invariant: o mesmo recibo sempre gera exatamente o mesmo arquivo.
    tela = Canvas(arquivo, pagesize=tamanho, invariant=1)
    tela.setTitle("Recibo")
    desenho(tela, recibo, *tamanho)
    tela.showPage()
    tela.save()
    return arquivo.getvalue()


def _paragrafo(
    tela: Canvas, texto: str, x: float, topo: float, largura: float, fonte="Helvetica", corpo=11
) -> float:
    """Escreve com quebra de linha e devolve a altura em que terminou."""
    estilo = ParagraphStyle("texto", fontName=fonte, fontSize=corpo, leading=corpo * 1.5)
    paragrafo = Paragraph(texto, estilo)
    _, altura = paragrafo.wrap(largura, topo)
    paragrafo.drawOn(tela, x, topo - altura)
    return topo - altura


def _marca(tela: Canvas, largura: float, y: float, corpo: float = 8) -> None:
    tela.setFillColor(black)
    tela.setFont("Helvetica-Bold", corpo)
    tela.drawCentredString(largura / 2, y, MARCA)


def _classico(tela: Canvas, r: Recibo, largura: float, altura: float) -> None:
    """Bloco de recibo de papelaria, com moldura."""
    margem = 10 * mm
    util = largura - 2 * margem
    tela.setLineWidth(1.5)
    tela.rect(margem - 4 * mm, margem, util + 8 * mm, altura - 2 * margem)
    tela.setFont("Times-Bold", 24)
    tela.drawString(margem, altura - 22 * mm, "RECIBO")
    tela.setFont("Times-Bold", 16)
    tela.drawRightString(largura - margem, altura - 22 * mm, valor_em_reais(r.valor_total))

    texto = f"Recebi de <b>{r.pagador}</b> a quantia de <b>{valor_por_extenso(r.valor_escrito)}</b>"
    texto += f", referente a {r.descricao.lower()}." if r.descricao else "."
    y = _paragrafo(tela, texto, margem, altura - 32 * mm, util, "Times-Roman", 13)
    if r.recado:
        y = _paragrafo(tela, r.recado, margem, y - 3 * mm, util, "Times-Roman", 11)
    if r.data:
        tela.setFont("Times-Roman", 12)
        tela.drawString(margem, y - 12 * mm, f"Data: {data_numerica(r.data)}")

    centro = largura - margem - 45 * mm
    tela.setLineWidth(0.7)
    tela.line(centro - 42 * mm, 29 * mm, centro + 42 * mm, 29 * mm)
    tela.setFont("Times-Roman", 11)
    tela.drawCentredString(centro, 24 * mm, r.emitente)
    if r.cpf_cnpj:
        tela.drawCentredString(centro, 19 * mm, f"CPF/CNPJ: {r.cpf_cnpj}")
    _marca(tela, largura, 12.5 * mm)


def _cupom(tela: Canvas, r: Recibo, largura: float, altura: float) -> None:
    """Papel estreito de maquininha, com subtotal e desconto antes do total."""
    desconto = Decimal("5.00")
    y = altura - 12 * mm

    def linha(texto: str, valor: str = "", negrito: bool = False, espaco: float = 5) -> None:
        nonlocal y
        tela.setFont("Courier-Bold" if negrito else "Courier", 9)
        tela.drawString(5 * mm, y, texto)
        tela.drawRightString(largura - 5 * mm, y, valor)
        y -= espaco * mm

    linha(r.emitente, negrito=True)
    if r.cpf_cnpj:
        linha(f"CPF/CNPJ {r.cpf_cnpj}")
    if r.data:
        linha(f"Data {data_numerica(r.data)}")
    linha("-" * 36)
    linha("RECIBO DE PAGAMENTO", negrito=True, espaco=7)
    if r.descricao:
        linha(r.descricao)
    linha("Subtotal", valor_em_reais(r.valor_total + desconto))
    linha("Desconto", "- " + valor_em_reais(desconto))
    linha("TOTAL PAGO", valor_em_reais(r.valor_total), negrito=True, espaco=7)
    linha(f"Cliente: {r.pagador}")
    if r.recado:
        y = _paragrafo(tela, r.recado, 5 * mm, y + 3 * mm, largura - 10 * mm, "Courier", 9)
    _marca(tela, largura, 8 * mm, corpo=7)


def _servico(tela: Canvas, r: Recibo, largura: float, altura: float) -> None:
    """Comprovante moderno, com faixa colorida e dados em tabela."""
    margem = 15 * mm
    tela.setFillColor(HexColor("#1f4e5f"))
    tela.rect(0, altura - 34 * mm, largura, 34 * mm, stroke=0, fill=1)
    tela.setFillColor(white)
    tela.setFont("Helvetica-Bold", 16)
    tela.drawString(margem, altura - 16 * mm, r.emitente)
    tela.setFont("Helvetica", 11)
    tela.drawString(margem, altura - 25 * mm, "Recibo de prestação de serviço")

    linhas = [
        ("Cliente", r.pagador),
        ("CPF do cliente", r.cpf_pagador),
        ("Serviço", r.descricao),
        ("Data do pagamento", data_numerica(r.data) if r.data else None),
        ("CPF/CNPJ do prestador", r.cpf_cnpj),
        ("Valor total", valor_em_reais(r.valor_total)),
        ("Valor por extenso", valor_por_extenso(r.valor_escrito)),
    ]
    y = altura - 48 * mm
    for rotulo, texto in linhas:
        if texto is None:
            continue
        tela.setFillColor(HexColor("#555555"))
        tela.setFont("Helvetica", 9)
        tela.drawString(margem, y, rotulo)
        tela.setFillColor(black)
        fim = _paragrafo(tela, texto, margem + 48 * mm, y + 4 * mm, largura - 2 * margem - 48 * mm)
        tela.setStrokeColor(HexColor("#cccccc"))
        tela.line(margem, fim - 2 * mm, largura - margem, fim - 2 * mm)
        y = fim - 8 * mm
    if r.recado:
        _paragrafo(tela, r.recado, margem, y, largura - 2 * margem)
    _marca(tela, largura, 10 * mm)


def _carta(tela: Canvas, r: Recibo, largura: float, altura: float) -> None:
    """Declaração em texto corrido, com a data por extenso no fim."""
    margem = 25 * mm
    util = largura - 2 * margem
    tela.setFont("Helvetica-Bold", 15)
    tela.drawCentredString(largura / 2, altura - 35 * mm, "DECLARAÇÃO DE RECEBIMENTO")

    quem = r.emitente + (f", inscrito(a) sob o nº {r.cpf_cnpj}" if r.cpf_cnpj else "")
    motivo = f", pelo serviço de {r.descricao.lower()}" if r.descricao else ""
    texto = (
        f"{quem}, declara que recebeu de {r.pagador} o valor de {valor_em_reais(r.valor_total)} "
        f"({valor_por_extenso(r.valor_escrito)}){motivo}, dando plena quitação."
    )
    y = _paragrafo(tela, texto, margem, altura - 50 * mm, util, corpo=12)
    if r.recado:
        y = _paragrafo(tela, r.recado, margem, y - 6 * mm, util, corpo=12)
    if r.data:
        tela.setFont("Helvetica", 12)
        tela.drawString(margem, y - 16 * mm, f"Vila Alambique, {data_por_extenso(r.data)}.")
    y -= 45 * mm
    tela.line(largura / 2 - 45 * mm, y, largura / 2 + 45 * mm, y)
    tela.setFont("Helvetica", 11)
    tela.drawCentredString(largura / 2, y - 6 * mm, r.emitente)
    _marca(tela, largura, 15 * mm)


MODELOS = {
    "classico": ((190 * mm, 110 * mm), _classico),
    "cupom": ((80 * mm, 110 * mm), _cupom),
    "servico": ((170 * mm, 150 * mm), _servico),
    "carta": ((210 * mm, 210 * mm), _carta),
}
# O cupom não traz o valor por extenso.
MODELOS_COM_EXTENSO = {"classico", "servico", "carta"}
