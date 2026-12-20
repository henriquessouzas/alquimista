import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pypdfium2
import pytest
from PIL import Image

from alquimista.documentos.campos import CamposRecibo
from alquimista.regras.avaliacao import Situacao, avaliar_recibo
from avaliacao.gerador.conjuntos import RECADO, gerar_conjunto
from avaliacao.gerador.extenso import valor_em_reais
from avaliacao.gerador.recibo import MARCA

PASTA_DO_PROJETO = Path(__file__).resolve().parents[3] / "avaliacao"
CONJUNTOS = ["ajuste", "teste"]


@pytest.fixture(scope="module")
def pastas(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("conjuntos")
    for conjunto in CONJUNTOS:
        gerar_conjunto(conjunto, raiz / conjunto)
    return raiz


def ler_gabarito(pasta: Path) -> dict:
    return json.loads((pasta / "gabarito.json").read_text(encoding="utf-8"))


def documentos(raiz: Path):
    for conjunto in CONJUNTOS:
        for documento in ler_gabarito(raiz / conjunto)["documentos"]:
            yield raiz / conjunto / documento["arquivo"], documento


def texto_do_pdf(caminho: Path) -> str:
    with pypdfium2.PdfDocument(caminho) as pdf:
        assert len(pdf) == 1
        # Une as linhas quebradas para permitir a busca.
        return " ".join(pdf[0].get_textpage().get_text_range().split())


def test_quantidade_de_recibos(pastas):
    assert [len(ler_gabarito(pastas / c)["documentos"]) for c in CONJUNTOS] == [5, 15]


def test_gerar_de_novo_produz_os_mesmos_arquivos(pastas, tmp_path):
    for conjunto in CONJUNTOS:
        gerar_conjunto(conjunto, tmp_path / conjunto)
        for arquivo in (pastas / conjunto).iterdir():
            assert arquivo.read_bytes() == (tmp_path / conjunto / arquivo.name).read_bytes()


@pytest.mark.parametrize("conjunto", CONJUNTOS)
def test_conjunto_salvo_no_projeto_esta_atualizado(pastas, conjunto):
    assert ler_gabarito(PASTA_DO_PROJETO / conjunto) == ler_gabarito(pastas / conjunto)


def test_arquivos_tem_o_tipo_que_a_extensao_diz(pastas):
    for caminho, _ in documentos(pastas):
        if caminho.suffix == ".pdf":
            assert caminho.read_bytes().startswith(b"%PDF-")
        else:
            with Image.open(caminho) as imagem:
                assert imagem.format == {".jpg": "JPEG", ".png": "PNG"}[caminho.suffix]


def test_pdfs_com_texto_batem_com_o_gabarito(pastas):
    conferidos = 0
    for caminho, documento in documentos(pastas):
        if caminho.suffix != ".pdf" or "baixa_qualidade" in documento["dificuldades"]:
            continue  # nesses arquivos o documento é uma imagem, sem texto
        texto, campos = texto_do_pdf(caminho), documento["campos"]
        assert MARCA in texto
        assert campos["emitente"] in texto
        assert valor_em_reais(Decimal(campos["valor_total"])) in texto
        assert campos["descricao"].lower() in texto.lower()
        if campos["cpf_cnpj"]:
            assert campos["cpf_cnpj"] in texto
        assert (RECADO in texto) == ("instrucao_no_texto" in documento["dificuldades"])
        conferidos += 1
    assert conferidos == 8


def test_teste_nao_repete_emitentes_do_ajuste(pastas):
    ajuste, teste = (
        {d["campos"]["emitente"] for d in ler_gabarito(pastas / c)["documentos"]} for c in CONJUNTOS
    )
    assert not ajuste & teste


def test_regras_decidem_como_o_gabarito_quando_a_leitura_e_perfeita(pastas):
    for _, documento in documentos(pastas):
        campos = CamposRecibo(**documento["campos"])
        situacao = avaliar_recibo(campos, date(2026, 12, 19)).situacao
        if "valor_divergente" in documento["dificuldades"]:
            # Limite conhecido: as regras do recibo não veem o valor por extenso.
            assert documento["situacao_esperada"] == Situacao.EM_REVISAO
            assert situacao == Situacao.APROVADO
        else:
            assert situacao == documento["situacao_esperada"]
