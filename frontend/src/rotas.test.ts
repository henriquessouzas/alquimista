import { describe, expect, it } from "vitest";
import { lerRota } from "./rotas";

describe("rotas", () => {
  it.each([
    ["", { pagina: "lista", situacao: "em_revisao" }],
    ["#/", { pagina: "lista", situacao: "em_revisao" }],
    ["#/?situacao=aprovado", { pagina: "lista", situacao: "aprovado" }],
    ["#/?situacao=todos", { pagina: "lista", situacao: null }],
    ["#/?situacao=inventada", { pagina: "lista", situacao: "em_revisao" }],
    [
      "#/documentos/11111111-2222-3333-4444-555555555555",
      { pagina: "documento", id: "11111111-2222-3333-4444-555555555555" },
    ],
    ["#/documentos/../../etc", { pagina: "lista", situacao: "em_revisao" }],
  ])("%s", (hash, esperado) => {
    expect(lerRota(hash)).toEqual(esperado);
  });
});
