import { vi } from "vitest";
import type { Campo, DocumentoCompleto, Motivo } from "../tipos";

type Resposta = { status?: number; corpo: unknown };
type Rota = (pedido: { url: URL; corpo: unknown }) => Resposta | unknown;

/** Troca o fetch por respostas combinadas. Guarda cada pedido para o teste conferir. */
export function servidorFalso(rotas: Record<string, Rota>) {
  const pedidos: { metodo: string; caminho: string; corpo: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (endereco: string, opcoes: RequestInit = {}) => {
      const url = new URL(endereco, "http://teste");
      const metodo = opcoes.method ?? "GET";
      const corpo =
        typeof opcoes.body === "string" ? (JSON.parse(opcoes.body) as unknown) : opcoes.body;
      pedidos.push({ metodo, caminho: url.pathname, corpo });
      const rota = rotas[`${metodo} ${url.pathname}`];
      if (!rota) return new Response(JSON.stringify({ detail: "não existe" }), { status: 404 });
      const resultado = rota({ url, corpo });
      const { status = 200, corpo: resposta } =
        resultado && typeof resultado === "object" && "corpo" in resultado
          ? (resultado as Resposta)
          : { corpo: resultado };
      return new Response(JSON.stringify(resposta), { status });
    }),
  );
  return pedidos;
}

export const ID = "11111111-2222-3333-4444-555555555555";
export const OUTRO_ID = "66666666-7777-8888-9999-000000000000";

export function campo(
  nome: string,
  valor_extraido: string | null,
  valor_corrigido: string | null = null,
): Campo {
  return { nome, valor_extraido, valor_corrigido };
}

export const FALTA_CNPJ: Motivo = {
  codigo: "campo_ausente",
  campo: "cpf_cnpj",
  mensagem: "Campo obrigatório não encontrado no documento.",
  impede_aprovacao: true,
};

export function documento(mudancas: Partial<DocumentoCompleto> = {}): DocumentoCompleto {
  return {
    id: ID,
    tipo: "recibo",
    situacao: "em_revisao",
    nome_arquivo: "recibo-01.pdf",
    enviado_em: "2026-12-20T13:00:00Z",
    revisado_em: null,
    valor: "350.00",
    data: "2026-12-10",
    erro: null,
    tipo_mime: "application/pdf",
    paginas: 2,
    campos: [
      campo("emitente", "Oficina Fictícia"),
      campo("cpf_cnpj", null),
      campo("data", "2026-12-10"),
      campo("valor_total", "350.00"),
      campo("valor_por_extenso", null),
      campo("descricao", "Conserto de bicicleta"),
    ],
    motivos: [FALTA_CNPJ],
    ...mudancas,
  };
}
