import { NOMES_DAS_SITUACOES } from "../textos";
import type { Situacao } from "../tipos";

export function Selo({ situacao }: { situacao: Situacao }) {
  return <span className={`selo selo-${situacao}`}>{NOMES_DAS_SITUACOES[situacao]}</span>;
}
