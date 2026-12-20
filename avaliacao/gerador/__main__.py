"""Uso, na raiz do projeto: python -m avaliacao.gerador"""

from pathlib import Path

from avaliacao.gerador.conjuntos import PLANOS, gerar_conjunto

PASTA = Path(__file__).resolve().parents[1]

for conjunto, planos in PLANOS.items():
    gerar_conjunto(conjunto, PASTA / conjunto)
    print(f"{conjunto}: {len(planos)} recibos em {PASTA / conjunto}")
