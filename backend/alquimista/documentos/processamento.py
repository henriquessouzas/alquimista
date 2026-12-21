"""Caminho de um documento: recebe, extrai, confere com as regras e guarda."""

import hashlib
import logging
from collections.abc import Callable
from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from alquimista.banco.modelos import Campo, Documento, Motivo, SituacaoDocumento
from alquimista.documentos.arquivo import conferir_arquivo
from alquimista.documentos.campos import CamposRecibo
from alquimista.extracao.contrato import ExtratorDocumento, FalhaNaExtracao
from alquimista.regras.avaliacao import Avaliacao, avaliar_recibo
from alquimista.regras.motivos import Motivo as MotivoDaRegra

_log = logging.getLogger(__name__)


class DocumentoNaoEncontrado(Exception):
    pass


class ReprocessamentoRecusado(Exception):
    pass


class RevisaoRecusada(Exception):
    """Só um documento em revisão pode ser aprovado ou rejeitado por uma pessoa."""


class AprovacaoImpedida(Exception):
    def __init__(self, motivos: list[MotivoDaRegra]):
        super().__init__("Corrija os campos marcados antes de aprovar.")
        self.motivos = motivos


class Processamento:
    def __init__(
        self,
        sessoes: sessionmaker[Session],
        extrator: ExtratorDocumento,
        hoje: Callable[[], date],
    ):
        self._sessoes = sessoes
        self._extrator = extrator
        self._hoje = hoje

    def receber(self, nome_arquivo: str, conteudo: bytes) -> tuple[UUID, bool]:
        """Devolve o documento e se ele é novo. Pode levantar `ArquivoRecusado`."""
        arquivo = conferir_arquivo(conteudo)
        hash_sha256 = hashlib.sha256(conteudo).hexdigest()

        with self._sessoes.begin() as sessao:
            # Se o mesmo arquivo chegar duas vezes ao mesmo tempo, o banco aceita só um.
            novo_id = sessao.scalar(
                insert(Documento)
                .values(
                    id=uuid4(),
                    tipo="recibo",
                    situacao=SituacaoDocumento.PROCESSANDO,
                    nome_arquivo=nome_arquivo,
                    tipo_mime=arquivo.tipo_mime,
                    paginas=arquivo.paginas,
                    hash_sha256=hash_sha256,
                    conteudo=conteudo,
                )
                .on_conflict_do_nothing(index_elements=[Documento.hash_sha256])
                .returning(Documento.id)
            )
            if novo_id is None:
                existente = select(Documento.id).where(Documento.hash_sha256 == hash_sha256)
                return sessao.scalars(existente).one(), False

        self._processar(novo_id)
        return novo_id, True

    def reprocessar(self, documento_id: UUID) -> None:
        """Tenta de novo um documento que terminou em erro."""
        with self._sessoes.begin() as sessao:
            # Conferir e mudar no mesmo comando impede dois reprocessamentos juntos.
            mudou = sessao.scalar(
                update(Documento)
                .where(Documento.id == documento_id, Documento.situacao == SituacaoDocumento.ERRO)
                .values(situacao=SituacaoDocumento.PROCESSANDO, erro=None)
                .returning(Documento.id)
            )
            if mudou is None:
                if sessao.get(Documento, documento_id) is None:
                    raise DocumentoNaoEncontrado
                raise ReprocessamentoRecusado
        self._processar(documento_id)

    def conferir(self, documento_id: UUID, campos: CamposRecibo) -> Avaliacao:
        """Roda as regras nos campos corrigidos, sem salvar nada."""
        with self._sessoes() as sessao:
            if sessao.get(Documento, documento_id) is None:
                raise DocumentoNaoEncontrado
            return self._avaliar(sessao, _limpar(campos), ignorar=documento_id)

    def aprovar(self, documento_id: UUID, campos: CamposRecibo) -> None:
        """Aprovação de uma pessoa, com os valores finais de cada campo."""
        campos = _limpar(campos)
        with self._sessoes.begin() as sessao:
            documento = self._para_revisar(sessao, documento_id)
            avaliacao = self._avaliar(sessao, campos, ignorar=documento_id)
            impedem = [motivo for motivo in avaliacao.motivos if motivo.impede_aprovacao]
            if impedem:
                raise AprovacaoImpedida(impedem)

            for campo in documento.campos:
                final = getattr(campos, campo.nome)
                if final == campo.valor_extraido:
                    campo.valor_corrigido = None
                else:
                    campo.valor_corrigido = final or ""
            documento.situacao = SituacaoDocumento.APROVADO
            documento.valor = avaliacao.valor
            documento.data = avaliacao.data
            documento.chave_de_duplicata = avaliacao.chave_de_duplicata
            documento.revisado_em = func.now()

    def rejeitar(self, documento_id: UUID) -> None:
        with self._sessoes.begin() as sessao:
            documento = self._para_revisar(sessao, documento_id)
            documento.situacao = SituacaoDocumento.REJEITADO
            documento.revisado_em = func.now()

    def _para_revisar(self, sessao: Session, documento_id: UUID) -> Documento:
        # A trava da linha impede duas pessoas de decidirem o mesmo documento ao mesmo tempo.
        documento = sessao.get(Documento, documento_id, with_for_update=True)
        if documento is None:
            raise DocumentoNaoEncontrado
        if documento.situacao != SituacaoDocumento.EM_REVISAO:
            raise RevisaoRecusada
        return documento

    def marcar_interrompidos(self) -> None:
        """Ao ligar o sistema: libera o que parou no meio quando ele foi desligado."""
        with self._sessoes.begin() as sessao:
            sessao.execute(
                update(Documento)
                .where(Documento.situacao == SituacaoDocumento.PROCESSANDO)
                .values(situacao=SituacaoDocumento.ERRO, erro="O processamento foi interrompido.")
            )

    def _processar(self, documento_id: UUID) -> None:
        try:
            with self._sessoes() as sessao:
                conteudo, tipo_mime = sessao.execute(
                    select(Documento.conteudo, Documento.tipo_mime).where(
                        Documento.id == documento_id
                    )
                ).one()
            # A extração pode demorar, então acontece sem transação aberta no banco.
            campos = self._extrator.extrair(conteudo, tipo_mime)
            self._guardar_resultado(documento_id, campos)
        except FalhaNaExtracao as falha:
            self._guardar_erro(documento_id, str(falha))
        except Exception:
            _log.exception("Falha inesperada no documento %s", documento_id)
            self._guardar_erro(documento_id, "Falha inesperada ao processar o documento.")

    def _guardar_resultado(self, documento_id: UUID, campos: CamposRecibo) -> None:
        with self._sessoes.begin() as sessao:
            avaliacao = self._avaliar(sessao, campos)
            documento = sessao.get_one(Documento, documento_id)
            documento.situacao = avaliacao.situacao
            documento.valor = avaliacao.valor
            documento.data = avaliacao.data
            documento.chave_de_duplicata = avaliacao.chave_de_duplicata
            documento.campos = [
                Campo(nome=nome, ordem=ordem, valor_extraido=texto)
                for ordem, (nome, texto) in enumerate(campos)
            ]
            documento.motivos = [
                Motivo(codigo=motivo.codigo, campo=motivo.campo) for motivo in avaliacao.motivos
            ]

    def _avaliar(
        self, sessao: Session, campos: CamposRecibo, ignorar: UUID | None = None
    ) -> Avaliacao:
        avaliacao = avaliar_recibo(campos, self._hoje())
        chave = avaliacao.chave_de_duplicata
        if chave is None:
            return avaliacao

        # Dois recibos iguais ao mesmo tempo: o segundo espera o primeiro ser gravado.
        sessao.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(chave, 0))))
        iguais = select(Documento.id).where(
            Documento.chave_de_duplicata == chave,
            Documento.situacao != SituacaoDocumento.REJEITADO,
        )
        if ignorar is not None:
            # Na revisão, o documento não pode ser duplicata de si mesmo.
            iguais = iguais.where(Documento.id != ignorar)
        repetido = sessao.scalar(iguais.limit(1))
        if repetido is None:
            return avaliacao
        return avaliar_recibo(campos, self._hoje(), chaves_existentes={chave})

    def _guardar_erro(self, documento_id: UUID, mensagem: str) -> None:
        with self._sessoes.begin() as sessao:
            documento = sessao.get_one(Documento, documento_id)
            documento.situacao = SituacaoDocumento.ERRO
            documento.erro = mensagem


def _limpar(campos: CamposRecibo) -> CamposRecibo:
    """Tira espaços das pontas. Campo apagado na revisão vira `None`."""
    return CamposRecibo(**{nome: (texto or "").strip() or None for nome, texto in campos})
