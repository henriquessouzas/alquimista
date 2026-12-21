import type {
  Conferencia,
  DocumentoCompleto,
  DocumentoEnviado,
  DocumentoResumido,
  Motivo,
  Situacao,
  Valores,
} from "./tipos";

export class ErroDaApi extends Error {
  constructor(
    readonly status: number,
    mensagem: string,
    /** Motivos que impediram a aprovação, quando a API manda. */
    readonly motivos: Motivo[] = [],
  ) {
    super(mensagem);
  }
}

interface Pedido {
  metodo?: "GET" | "POST";
  json?: Valores;
  formulario?: FormData;
  sinal?: AbortSignal;
}

async function pedir<T>(caminho: string, pedido: Pedido = {}): Promise<T> {
  const cabecalhos: Record<string, string> = { Accept: "application/json" };
  let corpo: BodyInit | null = null;
  if (pedido.json) {
    cabecalhos["Content-Type"] = "application/json";
    corpo = JSON.stringify(pedido.json);
  } else if (pedido.formulario) {
    corpo = pedido.formulario; // o navegador põe o Content-Type com a fronteira
  }

  let resposta: Response;
  try {
    resposta = await fetch(caminho, {
      method: pedido.metodo ?? (corpo ? "POST" : "GET"),
      headers: cabecalhos,
      body: corpo,
      signal: pedido.sinal ?? null,
    });
  } catch (erro) {
    if (erro instanceof DOMException && erro.name === "AbortError") throw erro;
    throw new ErroDaApi(0, "Não foi possível falar com o servidor. Ele está ligado?");
  }
  if (!resposta.ok) {
    throw lerErro(resposta.status, await resposta.json().catch(() => null));
  }
  return (await resposta.json()) as T;
}

/** A API responde erros em formatos diferentes. Aqui tudo vira uma mensagem. */
export function lerErro(status: number, corpo: unknown): ErroDaApi {
  const detalhe = (corpo as { detail?: unknown } | null)?.detail;
  if (typeof detalhe === "string") return new ErroDaApi(status, detalhe);
  if (detalhe && typeof detalhe === "object" && "mensagem" in detalhe) {
    const { mensagem, motivos } = detalhe as { mensagem: string; motivos?: Motivo[] };
    return new ErroDaApi(status, mensagem, motivos ?? []);
  }
  if (status === 422) return new ErroDaApi(status, "Algum campo está em um formato inválido.");
  return new ErroDaApi(status, `O servidor respondeu com erro ${status}.`);
}

export const api = {
  listar(situacao: Situacao | null, pular = 0, limite = 50) {
    const busca = new URLSearchParams({ limite: String(limite), pular: String(pular) });
    if (situacao) busca.set("situacao", situacao);
    return pedir<DocumentoResumido[]>(`/documentos?${busca}`);
  },
  detalhar(id: string) {
    return pedir<DocumentoCompleto>(`/documentos/${id}`);
  },
  enviar(arquivo: File) {
    const formulario = new FormData();
    formulario.append("arquivo", arquivo);
    return pedir<DocumentoEnviado>("/documentos", { formulario });
  },
  conferir(id: string, valores: Valores, sinal?: AbortSignal) {
    return pedir<Conferencia>(`/documentos/${id}/conferir`, { json: valores, sinal });
  },
  aprovar(id: string, valores: Valores) {
    return pedir<DocumentoCompleto>(`/documentos/${id}/aprovar`, { json: valores });
  },
  rejeitar(id: string) {
    return pedir<DocumentoCompleto>(`/documentos/${id}/rejeitar`, { metodo: "POST" });
  },
  reprocessar(id: string) {
    return pedir<DocumentoCompleto>(`/documentos/${id}/reprocessar`, { metodo: "POST" });
  },
};

export const enderecos = {
  arquivo: (id: string) => `/documentos/${id}/arquivo`,
  pagina: (id: string, numero: number) => `/documentos/${id}/paginas/${numero}`,
  exportacao: "/exportacao/aprovados.csv",
};

export function mensagemDeErro(erro: unknown): string {
  return erro instanceof ErroDaApi ? erro.message : "Algo deu errado. Tente de novo.";
}
