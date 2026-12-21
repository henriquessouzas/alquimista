"""Motivos que mandam um documento para revisão."""

from dataclasses import dataclass
from enum import StrEnum


class Codigo(StrEnum):
    CAMPO_AUSENTE = "campo_ausente"
    VALOR_INVALIDO = "valor_invalido"
    VALOR_NAO_POSITIVO = "valor_nao_positivo"
    DATA_INVALIDA = "data_invalida"
    DATA_IMPROVAVEL = "data_improvavel"
    CPF_CNPJ_INVALIDO = "cpf_cnpj_invalido"
    LINHA_FORMATO_INVALIDO = "linha_formato_invalido"
    LINHA_DE_ARRECADACAO = "linha_de_arrecadacao"
    LINHA_DIGITO_INVALIDO = "linha_digito_invalido"
    LINHA_MOEDA_NAO_SUPORTADA = "linha_moeda_nao_suportada"
    LINHA_SEM_VALOR = "linha_sem_valor"
    LINHA_SEM_VENCIMENTO = "linha_sem_vencimento"
    VALOR_DIVERGENTE = "valor_divergente"
    EXTENSO_INVALIDO = "extenso_invalido"
    EXTENSO_DIVERGENTE = "extenso_divergente"
    VENCIMENTO_DIVERGENTE = "vencimento_divergente"
    POSSIVEL_DUPLICATA = "possivel_duplicata"


_MENSAGENS = {
    Codigo.CAMPO_AUSENTE: "Campo obrigatório não encontrado no documento.",
    Codigo.VALOR_INVALIDO: "O valor não está em um formato reconhecido.",
    Codigo.VALOR_NAO_POSITIVO: "O valor precisa ser maior que zero.",
    Codigo.DATA_INVALIDA: "A data não existe ou não está em um formato reconhecido.",
    Codigo.DATA_IMPROVAVEL: "A data está fora do período esperado.",
    Codigo.CPF_CNPJ_INVALIDO: "O CPF ou CNPJ não passa na conferência dos dígitos.",
    Codigo.LINHA_FORMATO_INVALIDO: "A linha digitável não tem 47 dígitos.",
    Codigo.LINHA_DE_ARRECADACAO: "Conta de consumo ou tributo: formato não suportado.",
    Codigo.LINHA_DIGITO_INVALIDO: "A linha digitável não passa na conferência dos dígitos.",
    Codigo.LINHA_MOEDA_NAO_SUPORTADA: "A linha digitável não está em reais.",
    Codigo.LINHA_SEM_VALOR: "A linha digitável não informa o valor para comparação.",
    Codigo.LINHA_SEM_VENCIMENTO: "A linha digitável não informa o vencimento para comparação.",
    Codigo.VALOR_DIVERGENTE: "O valor é diferente do valor da linha digitável.",
    Codigo.EXTENSO_INVALIDO: "O valor por extenso não foi reconhecido.",
    Codigo.EXTENSO_DIVERGENTE: "O valor por extenso é diferente do valor em números.",
    Codigo.VENCIMENTO_DIVERGENTE: "O vencimento é diferente do vencimento da linha digitável.",
    Codigo.POSSIVEL_DUPLICATA: "Já existe um documento com os mesmos dados principais.",
}


# Sem estes campos legíveis, o documento não serve para a exportação.
# Os outros motivos são avisos: depois de olhar o documento, a pessoa pode aprovar.
IMPEDEM_APROVACAO = frozenset(
    {
        Codigo.CAMPO_AUSENTE,
        Codigo.VALOR_INVALIDO,
        Codigo.VALOR_NAO_POSITIVO,
        Codigo.DATA_INVALIDA,
    }
)


@dataclass(frozen=True)
class Motivo:
    codigo: Codigo
    campo: str | None = None
    """Campo a destacar na revisão. `None` quando vale para o documento todo."""

    @property
    def mensagem(self) -> str:
        return _MENSAGENS[self.codigo]

    @property
    def impede_aprovacao(self) -> bool:
        return self.codigo in IMPEDEM_APROVACAO
