"""Pessoas, empresas e números inventados."""

from dataclasses import dataclass
from random import Random

from alquimista.regras.cpf_cnpj import completar_verificadores


@dataclass(frozen=True)
class Negocio:
    nome: str
    descricao: str
    preco_minimo: int
    preco_maximo: int
    pessoa_fisica: bool = False


# Cada negócio aparece em um só documento. Assim, o conjunto de teste não
# repete nenhum emitente visto durante o ajuste do prompt.
NEGOCIOS = {
    "ajuste": [
        Negocio("Oficina Pedal Encantado Ltda.", "Conserto de bicicleta", 80, 450),
        Negocio("Papelaria Pergaminho Azul", "Impressão de apostilas", 30, 200),
        Negocio("Jacinto Brasalume", "Pintura de portão", 250, 900, pessoa_fisica=True),
        Negocio("Estúdio Grifo Sonoro Ltda.", "Aula de violão", 90, 320),
        Negocio("Jardinagem Raiz de Mandrágora", "Poda de árvores", 150, 780),
    ],
    "teste": [
        Negocio("Marcenaria Carvalho Rúnico Ltda.", "Montagem de estante", 300, 1900),
        Negocio("Lavanderia Bolha de Cristal", "Lavagem de cortinas", 60, 280),
        Negocio("Odalina Ventoforte", "Costura de uniforme", 70, 350, pessoa_fisica=True),
        Negocio("Chaveiro Sete Segredos Ltda.", "Troca de fechadura", 90, 420),
        Negocio("Assistência Coruja Mecânica", "Reparo de notebook", 180, 1200),
        Negocio("Buffet Caldeirão Dourado Ltda.", "Almoço para evento", 900, 4800),
        Negocio("Gráfica Tinta de Dragão", "Impressão de cartazes", 120, 640),
        Negocio("Belarmino Pedraluz", "Instalação elétrica", 200, 1500, pessoa_fisica=True),
        Negocio("Pet Shop Pata de Quimera Ltda.", "Banho e tosa", 60, 190),
        Negocio("Vidraçaria Espelho da Lua", "Troca de vidro de janela", 140, 760),
        Negocio("Escola Torre do Saber Ltda.", "Curso de redação", 250, 1100),
        Negocio("Transportes Tapete Veloz Ltda.", "Frete de móveis", 280, 1700),
        Negocio("Clínica Elixir Sereno Ltda.", "Consulta de nutrição", 150, 480),
        Negocio("Filomena Estrelaguia", "Aula particular de inglês", 80, 360, pessoa_fisica=True),
        Negocio("Borracharia Roda da Fortuna", "Troca de pneus", 220, 1600),
    ],
}

PAGADORES = [
    "Aurélio Montenevoa",
    "Benedita Solverde",
    "Cássio Pontedouro",
    "Dalva Riomanso",
    "Eustáquio Campobelo",
    "Firmina Altaneira",
]


def gerar_cpf(sorteio: Random) -> str:
    base = "".join(sorteio.choices("0123456789", k=9))
    c = completar_verificadores(base)
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"


def gerar_cnpj(sorteio: Random, alfanumerico: bool) -> str:
    # Sem I e O, que até uma pessoa confundiria com 1 e 0.
    caracteres = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ" if alfanumerico else "0123456789"
    raiz = "".join(sorteio.choices(caracteres, k=8))
    # Filial 9000 em diante: diminui muito a chance de coincidir com um CNPJ real.
    filial = str(sorteio.randint(9000, 9999))
    c = completar_verificadores(raiz + filial)
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"
