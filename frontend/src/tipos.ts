// Formato das respostas da API (backend/alquimista/api/respostas.py).

export type Situacao = "processando" | "aprovado" | "em_revisao" | "rejeitado" | "erro";

export interface DocumentoResumido {
  id: string;
  tipo: string;
  situacao: Situacao;
  nome_arquivo: string;
  enviado_em: string;
  revisado_em: string | null;
  valor: string | null;
  data: string | null;
}

export interface Campo {
  nome: string;
  valor_extraido: string | null;
  /** `null`: a pessoa não mudou nada. `""`: a pessoa apagou o campo. */
  valor_corrigido: string | null;
}

export interface Motivo {
  codigo: string;
  campo: string | null;
  mensagem: string;
  impede_aprovacao: boolean;
}

export interface DocumentoCompleto extends DocumentoResumido {
  erro: string | null;
  tipo_mime: string;
  paginas: number;
  campos: Campo[];
  motivos: Motivo[];
}

export interface DocumentoEnviado {
  ja_enviado: boolean;
  documento: DocumentoCompleto;
}

export interface Conferencia {
  motivos: Motivo[];
  pode_aprovar: boolean;
}

/** Valor final de cada campo, como a pessoa deixou na tela. */
export type Valores = Record<string, string>;
