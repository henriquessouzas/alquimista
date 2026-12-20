"""Caminho completo: envio, extração, regras e banco. Usa PostgreSQL de verdade."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from alquimista.api.aplicacao import criar_app
from alquimista.banco.modelos import Base
from alquimista.documentos.campos import CamposRecibo
from alquimista.extracao.contrato import FalhaNaExtracao
from alquimista.extracao.falso import ExtratorFalso

AVALIACAO = Path(__file__).resolve().parents[3] / "avaliacao"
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


@pytest.fixture
def abrir(engine):
    """Cria um cliente da API com o extrator escolhido."""
    abertos = []

    def _abrir(extrator):
        cliente = TestClient(criar_app(engine, extrator, hoje=lambda: HOJE))
        abertos.append(cliente)
        return cliente.__enter__()

    yield _abrir
    for cliente in abertos:
        cliente.__exit__(None, None, None)


def imagem(cor: int = 0) -> bytes:
    saida = BytesIO()
    Image.new("RGB", (20, 20), (cor, 0, 0)).save(saida, "PNG")
    return saida.getvalue()


def enviar(cliente, conteudo=None, nome="recibo.png"):
    return cliente.post("/documentos", files={"arquivo": (nome, conteudo or imagem())})


def codigos(documento):
    return [motivo["codigo"] for motivo in documento["motivos"]]


def test_tabelas_do_codigo_iguais_as_da_migracao(engine):
    with engine.connect() as conexao:
        assert compare_metadata(MigrationContext.configure(conexao), Base.metadata) == []


def test_recibos_ficticios_terminam_como_o_gabarito(abrir):
    cliente = abrir(ExtratorFalso(AVALIACAO))
    total = 0
    for conjunto in ("ajuste", "teste"):
        pasta = AVALIACAO / conjunto
        gabarito = json.loads((pasta / "gabarito.json").read_text(encoding="utf-8"))
        for esperado in gabarito["documentos"]:
            resposta = enviar(cliente, (pasta / esperado["arquivo"]).read_bytes())
            assert resposta.status_code == 201
            documento = resposta.json()["documento"]
            assert documento["situacao"] == esperado["situacao_esperada"]
            extraidos = {c["nome"]: c["valor_extraido"] for c in documento["campos"]}
            assert extraidos == esperado["campos"]
            assert all(c["valor_corrigido"] is None for c in documento["campos"])
            total += 1
    assert total == 20


def test_mesmo_arquivo_devolve_o_documento_que_ja_existe(abrir):
    cliente = abrir(ExtratorProgramado())
    primeiro, segundo = enviar(cliente), enviar(cliente, nome="outro-nome.png")
    assert (primeiro.status_code, segundo.status_code) == (201, 200)
    assert segundo.json()["ja_enviado"] is True
    assert segundo.json()["documento"] == primeiro.json()["documento"]
    assert len(cliente.get("/documentos").json()) == 1


def test_mesmo_arquivo_enviado_ao_mesmo_tempo_entra_uma_vez(abrir):
    cliente = abrir(ExtratorProgramado())
    with ThreadPoolExecutor(8) as tarefas:
        respostas = list(tarefas.map(lambda _: enviar(cliente), range(8)))
    assert sorted(r.status_code for r in respostas) == [200] * 7 + [201]
    assert len({r.json()["documento"]["id"] for r in respostas}) == 1


def test_recibo_repetido_em_outro_arquivo_vai_para_revisao(abrir):
    cliente = abrir(ExtratorProgramado())
    assert enviar(cliente, imagem(1)).json()["documento"]["situacao"] == "aprovado"
    segundo = enviar(cliente, imagem(2)).json()["documento"]
    assert segundo["situacao"] == "em_revisao"
    assert codigos(segundo) == ["possivel_duplicata"]


def test_recibos_iguais_ao_mesmo_tempo_aprovam_so_um(abrir):
    cliente = abrir(ExtratorProgramado())
    with ThreadPoolExecutor(8) as tarefas:
        respostas = list(tarefas.map(lambda n: enviar(cliente, imagem(n)), range(8)))
    situacoes = sorted(r.json()["documento"]["situacao"] for r in respostas)
    assert situacoes == ["aprovado"] + ["em_revisao"] * 7


def test_falha_da_extracao_vira_erro_e_pode_ser_reprocessada(abrir):
    extrator = ExtratorProgramado(FalhaNaExtracao("O serviço não respondeu."))
    cliente = abrir(extrator)
    documento = enviar(cliente).json()["documento"]
    assert (documento["situacao"], documento["erro"]) == ("erro", "O serviço não respondeu.")

    extrator.resposta = CamposRecibo(**CAMPOS)
    de_novo = cliente.post(f"/documentos/{documento['id']}/reprocessar")
    assert de_novo.status_code == 200
    assert (de_novo.json()["situacao"], de_novo.json()["erro"]) == ("aprovado", None)
    # Documento que já terminou não é processado outra vez.
    assert cliente.post(f"/documentos/{documento['id']}/reprocessar").status_code == 409


def test_falha_inesperada_nao_mostra_detalhes_internos(abrir):
    cliente = abrir(ExtratorProgramado(RuntimeError("chave-secreta")))
    resposta = enviar(cliente)
    assert resposta.json()["documento"]["situacao"] == "erro"
    assert "chave-secreta" not in resposta.text


def test_texto_que_o_banco_nao_aceita_vira_erro(abrir):
    campos = CamposRecibo(**(CAMPOS | {"descricao": "com\x00nulo"}))
    documento = enviar(abrir(ExtratorProgramado(campos))).json()["documento"]
    assert documento["situacao"] == "erro"
    assert documento["campos"] == []


def test_documento_interrompido_vira_erro_ao_ligar(abrir, engine):
    documento = enviar(abrir(ExtratorProgramado())).json()["documento"]
    with engine.begin() as conexao:
        conexao.execute(text("UPDATE documentos SET situacao = 'processando'"))
    cliente = abrir(ExtratorProgramado())
    assert cliente.get(f"/documentos/{documento['id']}").json()["situacao"] == "erro"


def test_lista_filtra_por_situacao(abrir):
    cliente = abrir(ExtratorProgramado())
    enviar(cliente, imagem(1))
    enviar(cliente, imagem(2))
    assert len(cliente.get("/documentos").json()) == 2
    (aprovado,) = cliente.get("/documentos", params={"situacao": "aprovado"}).json()
    assert (aprovado["valor"], aprovado["data"]) == ("350.00", "2026-12-10")


def test_arquivo_volta_igual_e_com_o_tipo_conferido(abrir):
    cliente = abrir(ExtratorProgramado())
    documento = enviar(cliente, nome="../pasta/não é.html").json()["documento"]
    assert documento["nome_arquivo"] == "não é.html"
    resposta = cliente.get(f"/documentos/{documento['id']}/arquivo")
    assert resposta.content == imagem()
    assert resposta.headers["content-type"] == "image/png"
    assert resposta.headers["x-content-type-options"] == "nosniff"


def test_arquivo_recusado_nao_e_guardado(abrir):
    cliente = abrir(ExtratorProgramado())
    resposta = enviar(cliente, b"texto", nome="recibo.pdf")
    assert resposta.status_code == 415
    assert resposta.json()["detail"]["codigo"] == "tipo_nao_aceito"
    assert cliente.get("/documentos").json() == []


def test_documento_que_nao_existe(abrir):
    cliente = abrir(ExtratorProgramado())
    assert cliente.get(f"/documentos/{uuid4()}").status_code == 404
    assert cliente.get(f"/documentos/{uuid4()}/arquivo").status_code == 404
    assert cliente.post(f"/documentos/{uuid4()}/reprocessar").status_code == 404
