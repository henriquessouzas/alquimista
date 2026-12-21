"""Rotas da API. Documentação interativa em /docs."""

import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import quote
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Response, UploadFile, status
from fastapi import Path as Path_
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session, selectinload, sessionmaker, undefer

from alquimista.api.respostas import (
    Conferencia,
    DocumentoCompleto,
    DocumentoEnviado,
    DocumentoResumido,
    montar_documento,
    montar_motivos,
)
from alquimista.banco.modelos import Documento, SituacaoDocumento
from alquimista.configuracao import Configuracao, ler_configuracao
from alquimista.documentos.arquivo import (
    TAMANHO_MAXIMO,
    ArquivoRecusado,
    Recusa,
    desenhar_pagina,
)
from alquimista.documentos.campos import CamposRecibo
from alquimista.documentos.exportacao import gerar_csv
from alquimista.documentos.processamento import (
    AprovacaoImpedida,
    DocumentoNaoEncontrado,
    Processamento,
    ReprocessamentoRecusado,
    RevisaoRecusada,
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
    return criar_app(engine, escolher_extrator(configuracao), pasta_tela=configuracao.pasta_tela)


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
    engine: Engine,
    extrator: ExtratorDocumento,
    hoje: Callable[[], date] = hoje_no_brasil,
    pasta_tela: Path | None = None,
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

    @app.get("/documentos/{documento_id}/paginas/{pagina}")
    def ver_pagina(documento_id: UUID, pagina: Annotated[int, Path_(ge=1)]) -> Response:
        """Página do PDF em PNG. Imagens enviadas já podem ser vistas em /arquivo."""
        with sessoes() as sessao:
            documento = _buscar(sessao, documento_id, undefer(Documento.conteudo))
            if documento.tipo_mime != "application/pdf" or pagina > documento.paginas:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Página não encontrada.")
            conteudo = documento.conteudo
        return Response(
            desenhar_pagina(conteudo, pagina),
            media_type="image/png",
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"},
        )

    @app.post("/documentos/{documento_id}/conferir")
    def conferir(documento_id: UUID, campos: CamposRecibo) -> Conferencia:
        """Roda as regras nos campos corrigidos, sem salvar. A tela usa enquanto a pessoa edita."""
        try:
            avaliacao = processamento.conferir(documento_id, campos)
        except DocumentoNaoEncontrado:
            raise _nao_encontrado() from None
        motivos = montar_motivos(avaliacao.motivos)
        return Conferencia(
            motivos=motivos, pode_aprovar=not any(m.impede_aprovacao for m in motivos)
        )

    @app.post("/documentos/{documento_id}/aprovar")
    def aprovar(documento_id: UUID, campos: CamposRecibo) -> DocumentoCompleto:
        """Aprovação de uma pessoa. Recebe o valor final de todos os campos."""
        try:
            processamento.aprovar(documento_id, campos)
        except DocumentoNaoEncontrado:
            raise _nao_encontrado() from None
        except RevisaoRecusada:
            raise _so_em_revisao() from None
        except AprovacaoImpedida as impedida:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                {
                    "mensagem": str(impedida),
                    "motivos": [m.model_dump() for m in montar_motivos(impedida.motivos)],
                },
            ) from None
        with sessoes() as sessao:
            return montar_documento(_buscar(sessao, documento_id))

    @app.post("/documentos/{documento_id}/rejeitar")
    def rejeitar(documento_id: UUID) -> DocumentoCompleto:
        try:
            processamento.rejeitar(documento_id)
        except DocumentoNaoEncontrado:
            raise _nao_encontrado() from None
        except RevisaoRecusada:
            raise _so_em_revisao() from None
        with sessoes() as sessao:
            return montar_documento(_buscar(sessao, documento_id))

    @app.get("/exportacao/aprovados.csv")
    def exportar() -> Response:
        consulta = (
            select(Documento)
            .where(Documento.situacao == SituacaoDocumento.APROVADO)
            .options(selectinload(Documento.campos))
            .order_by(Documento.data, Documento.enviado_em)
        )
        with sessoes() as sessao:
            texto = gerar_csv(sessao.scalars(consulta))
        return Response(
            texto.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="alquimista-aprovados.csv"'},
        )

    if pasta_tela is not None:
        # Por último: as rotas da API têm prioridade sobre os arquivos da tela.
        app.mount("/", StaticFiles(directory=pasta_tela, html=True), name="tela")

    return app


def _buscar(sessao: Session, documento_id: UUID, *opcoes) -> Documento:
    documento = sessao.get(Documento, documento_id, options=opcoes)
    if documento is None:
        raise _nao_encontrado()
    return documento


def _so_em_revisao() -> HTTPException:
    return HTTPException(
        status.HTTP_409_CONFLICT, "Só é possível aprovar ou rejeitar documentos em revisão."
    )


def _nao_encontrado() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Documento não encontrado.")


def _nome_limpo(nome: str | None) -> str:
    """Só o nome, sem pastas nem caracteres invisíveis."""
    ultimo = (nome or "").replace("\\", "/").rsplit("/", 1)[-1]
    limpo = "".join(caractere for caractere in ultimo if caractere.isprintable()).strip()
    return limpo[:200] or "sem-nome"
