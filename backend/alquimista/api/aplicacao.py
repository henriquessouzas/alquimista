"""Rotas da API. Documentação interativa em /docs."""

import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Annotated
from urllib.parse import quote
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session, sessionmaker, undefer

from alquimista.api.respostas import (
    DocumentoCompleto,
    DocumentoEnviado,
    DocumentoResumido,
    montar_documento,
)
from alquimista.banco.modelos import Documento, SituacaoDocumento
from alquimista.configuracao import Configuracao, ler_configuracao
from alquimista.documentos.arquivo import TAMANHO_MAXIMO, ArquivoRecusado, Recusa
from alquimista.documentos.processamento import (
    DocumentoNaoEncontrado,
    Processamento,
    ReprocessamentoRecusado,
)
from alquimista.extracao.contrato import ExtratorDocumento
from alquimista.extracao.falso import ExtratorFalso
from alquimista.extracao.gemini import ExtratorGemini, criar_cliente

_STATUS_DA_RECUSA = {
    Recusa.GRANDE_DEMAIS: status.HTTP_413_CONTENT_TOO_LARGE,
    Recusa.TIPO_NAO_ACEITO: status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
}


def hoje_no_brasil() -> date:
    # O contêiner usa outro fuso: à noite, "hoje" já seria amanhã.
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def iniciar() -> FastAPI:
    """Monta a aplicação com a configuração do ambiente."""
    _mostrar_registros()
    configuracao = ler_configuracao()
    engine = create_engine(configuracao.url_banco, pool_pre_ping=True)
    return criar_app(engine, escolher_extrator(configuracao))


def _mostrar_registros() -> None:
    """O uvicorn só mostra os próprios registros. Sem isto, os tokens de cada leitura somem."""
    registros = logging.getLogger("alquimista")
    if not registros.handlers:
        saida = logging.StreamHandler()
        saida.setFormatter(logging.Formatter("%(levelname)s:     %(name)s %(message)s"))
        registros.addHandler(saida)
        registros.setLevel(logging.INFO)


def escolher_extrator(configuracao: Configuracao) -> ExtratorDocumento:
    if configuracao.extrator == "falso":
        return ExtratorFalso(configuracao.pasta_avaliacao)
    if configuracao.extrator == "gemini":
        if not configuracao.chave_gemini:
            raise ValueError("Para usar EXTRATOR=gemini, coloque a chave em GEMINI_API_KEY.")
        return ExtratorGemini(criar_cliente(configuracao.chave_gemini), configuracao.modelo_gemini)
    raise ValueError(f"Extrator desconhecido: {configuracao.extrator}")


def criar_app(
    engine: Engine, extrator: ExtratorDocumento, hoje: Callable[[], date] = hoje_no_brasil
) -> FastAPI:
    sessoes = sessionmaker(engine)
    processamento = Processamento(sessoes, extrator, hoje)

    @asynccontextmanager
    async def ciclo_de_vida(_: FastAPI):
        processamento.marcar_interrompidos()
        yield
        engine.dispose()

    app = FastAPI(title="Alquimista", lifespan=ciclo_de_vida)

    @app.get("/saude")
    def saude() -> dict[str, str]:
        with sessoes() as sessao:
            sessao.execute(select(1))
        return {"situacao": "ok"}

    @app.post("/documentos", status_code=status.HTTP_201_CREATED)
    def enviar(arquivo: UploadFile, resposta: Response) -> DocumentoEnviado:
        # Lê um byte além do limite: basta para saber que passou.
        conteudo = arquivo.file.read(TAMANHO_MAXIMO + 1)
        try:
            documento_id, novo = processamento.receber(_nome_limpo(arquivo.filename), conteudo)
        except ArquivoRecusado as recusa:
            raise HTTPException(
                _STATUS_DA_RECUSA.get(recusa.motivo, status.HTTP_422_UNPROCESSABLE_CONTENT),
                {"codigo": recusa.motivo, "mensagem": str(recusa)},
            ) from None
        if not novo:
            resposta.status_code = status.HTTP_200_OK
        with sessoes() as sessao:
            documento = montar_documento(_buscar(sessao, documento_id))
        return DocumentoEnviado(ja_enviado=not novo, documento=documento)

    @app.get("/documentos")
    def listar(
        situacao: SituacaoDocumento | None = None,
        limite: Annotated[int, Query(ge=1, le=100)] = 50,
        pular: Annotated[int, Query(ge=0)] = 0,
    ) -> list[DocumentoResumido]:
        consulta = select(Documento).order_by(Documento.enviado_em.desc(), Documento.id)
        if situacao is not None:
            consulta = consulta.where(Documento.situacao == situacao)
        with sessoes() as sessao:
            documentos = sessao.scalars(consulta.limit(limite).offset(pular))
            return [DocumentoResumido.model_validate(documento) for documento in documentos]

    @app.get("/documentos/{documento_id}")
    def detalhar(documento_id: UUID) -> DocumentoCompleto:
        with sessoes() as sessao:
            return montar_documento(_buscar(sessao, documento_id))

    @app.get("/documentos/{documento_id}/arquivo")
    def baixar(documento_id: UUID) -> Response:
        with sessoes() as sessao:
            documento = _buscar(sessao, documento_id, undefer(Documento.conteudo))
            nome = quote(documento.nome_arquivo, safe="")
            return Response(
                documento.conteudo,
                media_type=documento.tipo_mime,
                headers={
                    "Content-Disposition": f"inline; filename*=UTF-8''{nome}",
                    # O navegador deve respeitar o tipo que conferimos.
                    "X-Content-Type-Options": "nosniff",
                },
            )

    @app.post("/documentos/{documento_id}/reprocessar")
    def reprocessar(documento_id: UUID) -> DocumentoCompleto:
        try:
            processamento.reprocessar(documento_id)
        except DocumentoNaoEncontrado:
            raise _nao_encontrado() from None
        except ReprocessamentoRecusado:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Só é possível reprocessar documentos com erro."
            ) from None
        with sessoes() as sessao:
            return montar_documento(_buscar(sessao, documento_id))

    return app


def _buscar(sessao: Session, documento_id: UUID, *opcoes) -> Documento:
    documento = sessao.get(Documento, documento_id, options=opcoes)
    if documento is None:
        raise _nao_encontrado()
    return documento


def _nao_encontrado() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Documento não encontrado.")


def _nome_limpo(nome: str | None) -> str:
    """Só o nome, sem pastas nem caracteres invisíveis."""
    ultimo = (nome or "").replace("\\", "/").rsplit("/", 1)[-1]
    limpo = "".join(caractere for caractere in ultimo if caractere.isprintable()).strip()
    return limpo[:200] or "sem-nome"
