import type { Campo, Situacao } from "./tipos";

export const NOMES_DAS_SITUACOES: Record<Situacao, string> = {
  processando: "Processando",
  aprovado: "Aprovado",
  em_revisao: "Em revisão",
  rejeitado: "Rejeitado",
  erro: "Com erro",
};

interface DescricaoDoCampo {
  rotulo: string;
  dica?: string;
  longo?: boolean;
}

export const CAMPOS_DO_RECIBO: Record<string, DescricaoDoCampo> = {
  emitente: { rotulo: "Emitente" },
  cpf_cnpj: { rotulo: "CPF ou CNPJ", dica: "Como está no documento, com pontos e traço." },
  data: { rotulo: "Data", dica: "AAAA-MM-DD, como 2026-09-10." },
  valor_total: { rotulo: "Valor total", dica: "Ponto antes dos centavos, como 1250.90." },
  valor_por_extenso: { rotulo: "Valor por extenso", dica: "Opcional.", longo: true },
  descricao: { rotulo: "Descrição", longo: true },
};

export function descreverCampo(nome: string): DescricaoDoCampo {
  return CAMPOS_DO_RECIBO[nome] ?? { rotulo: nome };
}

/** O que vale hoje no campo: a correção da pessoa ou o que a IA leu. */
export function valorFinal(campo: Campo): string {
  return campo.valor_corrigido ?? campo.valor_extraido ?? "";
}

export function formatarValor(valor: string | null): string {
  if (valor === null) return "—";
  const [inteiro = "0", centavos = "00"] = valor.split(".");
  const negativo = inteiro.startsWith("-");
  const digitos = negativo ? inteiro.slice(1) : inteiro;
  const comPontos = digitos.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `${negativo ? "-" : ""}R$ ${comPontos},${centavos.padEnd(2, "0")}`;
}

/** "2026-09-10" vira "10/09/2026", sem passar por fuso horário. */
export function formatarData(data: string | null): string {
  if (!data) return "—";
  const [ano, mes, dia] = data.split("-");
  return `${dia}/${mes}/${ano}`;
}

export function formatarMomento(momento: string): string {
  return new Intl.DateTimeFormat("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "America/Sao_Paulo",
  }).format(new Date(momento));
}
