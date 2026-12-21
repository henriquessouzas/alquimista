import { describe, expect, it } from "vitest";
import { lerErro } from "./api";
import { formatarData, formatarValor, valorFinal } from "./textos";

describe("formatação", () => {
  it.each([
    ["0.50", "R$ 0,50"],
    ["350.00", "R$ 350,00"],
    ["1250.9", "R$ 1.250,90"],
    ["1234567.89", "R$ 1.234.567,89"],
    [null, "—"],
  ])("valor %s", (valor, esperado) => {
    expect(formatarValor(valor)).toBe(esperado);
  });

  it("data sem fuso horário", () => {
    expect(formatarData("2026-01-01")).toBe("01/01/2026");
    expect(formatarData(null)).toBe("—");
  });

  it("valor final prefere a correção e respeita o campo apagado", () => {
    expect(valorFinal({ nome: "x", valor_extraido: "IA", valor_corrigido: null })).toBe("IA");
    expect(valorFinal({ nome: "x", valor_extraido: "IA", valor_corrigido: "Pessoa" })).toBe(
      "Pessoa",
    );
    expect(valorFinal({ nome: "x", valor_extraido: "IA", valor_corrigido: "" })).toBe("");
  });
});

describe("erros da API", () => {
  it("lê os formatos que a API usa", () => {
    expect(lerErro(404, { detail: "Documento não encontrado." }).message).toBe(
      "Documento não encontrado.",
    );
    expect(lerErro(422, { detail: { mensagem: "Corrija.", motivos: [] } }).message).toBe(
      "Corrija.",
    );
    expect(lerErro(422, { detail: [{ loc: ["body"] }] }).message).toBe(
      "Algum campo está em um formato inválido.",
    );
    expect(lerErro(500, null).message).toBe("O servidor respondeu com erro 500.");
  });
});
