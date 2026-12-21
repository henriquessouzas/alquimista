import { useEffect, useState } from "react";
import type { Situacao } from "./tipos";
import { NOMES_DAS_SITUACOES } from "./textos";

// Rotas no "#" do endereço: o servidor só precisa entregar um index.html.
export type Rota =
  { pagina: "lista"; situacao: Situacao | null } | { pagina: "documento"; id: string };

export const SITUACAO_INICIAL: Situacao = "em_revisao";

export function lerRota(hash: string): Rota {
  const caminho = hash.replace(/^#/, "") || "/";
  const documento = /^\/documentos\/([0-9a-f-]{36})$/i.exec(caminho);
  if (documento?.[1]) return { pagina: "documento", id: documento[1] };

  const [, busca = ""] = caminho.split("?");
  const pedida = new URLSearchParams(busca).get("situacao");
  if (pedida === "todos") return { pagina: "lista", situacao: null };
  if (pedida && pedida in NOMES_DAS_SITUACOES) {
    return { pagina: "lista", situacao: pedida as Situacao };
  }
  return { pagina: "lista", situacao: SITUACAO_INICIAL };
}

export function enderecoDaLista(situacao: Situacao | null): string {
  return `#/?situacao=${situacao ?? "todos"}`;
}

export function enderecoDoDocumento(id: string): string {
  return `#/documentos/${id}`;
}

export function useRota(): Rota {
  const [rota, setRota] = useState(() => lerRota(window.location.hash));
  useEffect(() => {
    const mudou = () => setRota(lerRota(window.location.hash));
    window.addEventListener("hashchange", mudou);
    return () => window.removeEventListener("hashchange", mudou);
  }, []);
  return rota;
}
