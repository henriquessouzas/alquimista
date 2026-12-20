"""Extrator com o Gemini, do Google.

A IA só copia os campos. Quem decide se o documento está certo são as regras.
"""

import base64
import logging
import time
from typing import TYPE_CHECKING, Any

from google import genai
from google.genai import types
from pydantic import ValidationError

from alquimista.documentos.campos import CamposRecibo
from alquimista.extracao import instrucoes
from alquimista.extracao.contrato import FalhaNaExtracao

if TYPE_CHECKING:
    import httpx2

_log = logging.getLogger(__name__)

ESPERA_MAXIMA = 90.0  # segundos por chamada

# Como cada tipo de arquivo entra na mensagem. "high" ajuda a ler letras pequenas.
_BLOCO = {"application/pdf": "document", "image/jpeg": "image", "image/png": "image"}
_RESOLUCAO = "high"
# "minimal" é o padrão deste modelo. A avaliação vai dizer se vale pensar mais.
_RACIOCINIO = "minimal"


def criar_cliente(chave: str, conexao: "httpx2.Client | None" = None) -> genai.Client:
    """Cliente do Google. Tenta até 3 vezes quando o serviço falha ou limita.

    `conexao` só é usada nos testes, para simular o Google sem internet.
    """
    return genai.Client(
        api_key=chave,
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=3), httpx_client=conexao
        ),
    )


class ExtratorGemini:
    def __init__(self, cliente: Any, modelo: str):
        self._cliente = cliente
        self._modelo = modelo

    def extrair(self, conteudo: bytes, tipo_mime: str) -> CamposRecibo:
        if tipo_mime not in _BLOCO:
            raise FalhaNaExtracao(f"Tipo de arquivo não suportado pela IA: {tipo_mime}.")

        inicio = time.monotonic()
        try:
            resposta = self._cliente.interactions.create(
                model=self._modelo,
                system_instruction=instrucoes.INSTRUCOES,
                input=[
                    {
                        "type": _BLOCO[tipo_mime],
                        "mime_type": tipo_mime,
                        "data": base64.b64encode(conteudo).decode("ascii"),
                        "resolution": _RESOLUCAO,
                    },
                    {"type": "text", "text": "Copie os campos deste recibo."},
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": instrucoes.FORMATO_DO_RECIBO,
                },
                generation_config={"thinking_level": _RACIOCINIO},
                store=False,  # não guardar a conversa no Google
                timeout=ESPERA_MAXIMA,
            )
        except Exception as erro:  # o bloco try só tem a chamada à biblioteca do Google
            raise FalhaNaExtracao(_explicar(erro)) from erro

        _registrar(self._modelo, resposta, time.monotonic() - inicio)
        if resposta.status != "completed":
            raise FalhaNaExtracao(f"A IA não terminou a leitura (situação: {resposta.status}).")
        try:
            return CamposRecibo.model_validate_json(resposta.output_text or "")
        except ValidationError:
            raise FalhaNaExtracao("A IA respondeu fora do formato esperado.") from None


def _explicar(erro: Exception) -> str:
    """Mensagem para o usuário. Nunca repete o erro inteiro, que pode trazer detalhes do pedido."""
    codigo = getattr(erro, "status_code", None)
    if codigo == 429:
        return "Limite de uso da IA atingido. Tente de novo mais tarde."
    if codigo in (400, 401, 403) and "key" in str(erro).lower():
        return "A chave da IA foi recusada. Confira GEMINI_API_KEY no arquivo .env."
    if codigo is None:
        return "Não foi possível falar com a IA. Confira a conexão com a internet."
    return f"A IA recusou o pedido (erro {codigo})."


def _registrar(modelo: str, resposta: Any, segundos: float) -> None:
    """Deixa no log o que a avaliação precisa medir: tokens e tempo."""
    uso = resposta.usage
    _log.info(
        "gemini modelo=%s instrucoes=%s situacao=%s entrada=%s saida=%s raciocinio=%s "
        "segundos=%.1f",
        modelo,
        instrucoes.VERSAO,
        resposta.status,
        getattr(uso, "total_input_tokens", None),
        getattr(uso, "total_output_tokens", None),
        getattr(uso, "total_thought_tokens", None),
        segundos,
    )
