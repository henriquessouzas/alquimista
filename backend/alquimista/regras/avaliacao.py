"""Junta as regras e decide: aprovado ou em revisão."""

from collections.abc import Container
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from alquimista.documentos.campos import CamposBoleto, CamposExtraidos, CamposRecibo
from alquimista.regras.cpf_cnpj import cpf_cnpj_valido
from alquimista.regras.duplicata import chave_de_duplicata
from alquimista.regras.extenso import ler_valor_por_extenso
from alquimista.regras.leitura import ler_data, ler_valor
from alquimista.regras.linha_digitavel import LinhaDigitavelInvalida, ler_linha_digitavel
from alquimista.regras.motivos import Codigo, Motivo

# Escolha do projeto: fora deste período, uma pessoa confere a data.
ANOS_ACEITOS = 5

CAMPOS_OPCIONAIS = {"valor_por_extenso"}


class Situacao(StrEnum):
    APROVADO = "aprovado"
    EM_REVISAO = "em_revisao"


@dataclass(frozen=True)
class Avaliacao:
    motivos: tuple[Motivo, ...]
    valor: Decimal | None
    data: date | None
    """Data do recibo ou vencimento do boleto."""
    chave_de_duplicata: str | None

    @property
    def situacao(self) -> Situacao:
        """Só aprova quando nenhuma regra encontrou problema."""
        return Situacao.EM_REVISAO if self.motivos else Situacao.APROVADO


def avaliar_recibo(
    campos: CamposRecibo, hoje: date, chaves_existentes: Container[str] = frozenset()
) -> Avaliacao:
    motivos = _campos_ausentes(campos)
    motivos += _conferir_cpf_cnpj(campos.cpf_cnpj)
    valor = _conferir_valor(campos.valor_total, "valor_total", motivos)
    motivos += _conferir_extenso(campos.valor_por_extenso, valor)
    # Um recibo comprova algo que já aconteceu, então não pode ser do futuro.
    data = _conferir_data(campos.data, "data", _somar_anos(hoje, -ANOS_ACEITOS), hoje, motivos)

    chave = chave_de_duplicata("recibo", campos.emitente, campos.cpf_cnpj, valor, data)
    return _concluir(motivos, valor, data, chave, chaves_existentes)


def avaliar_boleto(
    campos: CamposBoleto, hoje: date, chaves_existentes: Container[str] = frozenset()
) -> Avaliacao:
    motivos = _campos_ausentes(campos)
    motivos += _conferir_cpf_cnpj(campos.cpf_cnpj)
    valor = _conferir_valor(campos.valor, "valor", motivos)
    vencimento = _conferir_data(
        campos.vencimento,
        "vencimento",
        _somar_anos(hoje, -ANOS_ACEITOS),
        _somar_anos(hoje, ANOS_ACEITOS),
        motivos,
    )
    motivos += _conferir_linha_digitavel(campos.linha_digitavel, valor, vencimento)

    chave = chave_de_duplicata(
        "boleto", campos.beneficiario, campos.cpf_cnpj, valor, vencimento, campos.numero_documento
    )
    return _concluir(motivos, valor, vencimento, chave, chaves_existentes)


def _concluir(
    motivos: list[Motivo],
    valor: Decimal | None,
    data: date | None,
    chave: str | None,
    chaves_existentes: Container[str],
) -> Avaliacao:
    if chave is not None and chave in chaves_existentes:
        motivos = [*motivos, Motivo(Codigo.POSSIVEL_DUPLICATA)]
    return Avaliacao(tuple(motivos), valor, data, chave)


def _vazio(texto: str | None) -> bool:
    return texto is None or not texto.strip()


def _campos_ausentes(campos: CamposExtraidos) -> list[Motivo]:
    return [
        Motivo(Codigo.CAMPO_AUSENTE, nome)
        for nome, texto in campos
        if _vazio(texto) and nome not in CAMPOS_OPCIONAIS
    ]


# As conferências abaixo ignoram campo vazio: ele já foi apontado como ausente.


def _conferir_cpf_cnpj(texto: str | None) -> list[Motivo]:
    if _vazio(texto) or cpf_cnpj_valido(texto):
        return []
    return [Motivo(Codigo.CPF_CNPJ_INVALIDO, "cpf_cnpj")]


def _conferir_valor(texto: str | None, campo: str, motivos: list[Motivo]) -> Decimal | None:
    if _vazio(texto):
        return None
    valor = ler_valor(texto)
    if valor is None:
        motivos.append(Motivo(Codigo.VALOR_INVALIDO, campo))
    elif valor <= 0:
        motivos.append(Motivo(Codigo.VALOR_NAO_POSITIVO, campo))
    return valor


def _conferir_extenso(texto: str | None, valor: Decimal | None) -> list[Motivo]:
    if _vazio(texto):
        return []
    valor_escrito = ler_valor_por_extenso(texto)
    if valor_escrito is None:
        return [Motivo(Codigo.EXTENSO_INVALIDO, "valor_por_extenso")]
    if valor is not None and valor != valor_escrito:
        return [Motivo(Codigo.EXTENSO_DIVERGENTE, "valor_por_extenso")]
    return []


def _conferir_data(
    texto: str | None, campo: str, inicio: date, fim: date, motivos: list[Motivo]
) -> date | None:
    if _vazio(texto):
        return None
    data = ler_data(texto)
    if data is None:
        motivos.append(Motivo(Codigo.DATA_INVALIDA, campo))
    elif not inicio <= data <= fim:
        motivos.append(Motivo(Codigo.DATA_IMPROVAVEL, campo))
    return data


def _conferir_linha_digitavel(
    texto: str | None, valor: Decimal | None, vencimento: date | None
) -> list[Motivo]:
    if _vazio(texto):
        return []
    try:
        linha = ler_linha_digitavel(texto)
    except LinhaDigitavelInvalida as erro:
        # Não dá para confiar no valor e no vencimento de uma linha errada.
        return [Motivo(erro.codigo, "linha_digitavel")]

    motivos = []
    if linha.valor is None:
        motivos.append(Motivo(Codigo.LINHA_SEM_VALOR, "linha_digitavel"))
    elif valor is not None and valor != linha.valor:
        motivos.append(Motivo(Codigo.VALOR_DIVERGENTE, "valor"))

    if not linha.vencimentos_possiveis:
        motivos.append(Motivo(Codigo.LINHA_SEM_VENCIMENTO, "linha_digitavel"))
    elif vencimento is not None and vencimento not in linha.vencimentos_possiveis:
        motivos.append(Motivo(Codigo.VENCIMENTO_DIVERGENTE, "vencimento"))
    return motivos


def _somar_anos(data: date, anos: int) -> date:
    try:
        return data.replace(year=data.year + anos)
    except ValueError:  # 29 de fevereiro em ano que não é bissexto
        return data.replace(year=data.year + anos, day=28)
