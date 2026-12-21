import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { cleanup } from "@testing-library/react";
import { Revisao } from "./Revisao";
import { campo, documento, FALTA_CNPJ, ID, OUTRO_ID, servidorFalso } from "../testes/servidor";

beforeEach(() => {
  window.location.hash = `#/documentos/${ID}`;
});
afterEach(cleanup);

function abrir(rotas = {}, doc = documento()) {
  const pedidos = servidorFalso({
    [`GET /documentos/${ID}`]: () => doc,
    [`POST /documentos/${ID}/conferir`]: ({ corpo }) => {
      const cnpj = (corpo as Record<string, string>)["cpf_cnpj"];
      return cnpj
        ? { motivos: [], pode_aprovar: true }
        : { motivos: [FALTA_CNPJ], pode_aprovar: false };
    },
    "GET /documentos": () => [{ ...doc, id: OUTRO_ID }],
    ...rotas,
  });
  render(<Revisao id={ID} />);
  return pedidos;
}

describe("revisão", () => {
  it("mostra o documento e os campos lidos pela IA", async () => {
    abrir();
    expect(await screen.findByLabelText("Emitente")).toHaveProperty("value", "Oficina Fictícia");
    expect(screen.getByAltText("Página 1 de 2 de recibo-01.pdf")).toHaveProperty(
      "src",
      expect.stringContaining(`/documentos/${ID}/paginas/1`),
    );
    expect(screen.getByAltText("Página 2 de 2 de recibo-01.pdf")).toBeTruthy();
  });

  it("marca o campo que impede aprovar e bloqueia a aprovação", async () => {
    abrir();
    const cnpj = await screen.findByLabelText("CPF ou CNPJ");
    expect(cnpj.getAttribute("aria-invalid")).toBe("true");
    expect(cnpj.getAttribute("aria-describedby")).toContain("campo-cpf_cnpj-motivos");
    expect(screen.getByText(FALTA_CNPJ.mensagem)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Aprovar" })).toHaveProperty("disabled", true);
  });

  it("confere de novo ao corrigir e aprova com os valores finais", async () => {
    const usuario = userEvent.setup();
    const pedidos = abrir({
      [`POST /documentos/${ID}/aprovar`]: () => documento({ situacao: "aprovado", motivos: [] }),
    });
    await usuario.type(await screen.findByLabelText("CPF ou CNPJ"), "12.ABC.345/01DE-35");

    const aprovar = screen.getByRole("button", { name: "Aprovar" });
    await waitFor(() => expect(aprovar).toHaveProperty("disabled", false));
    expect(screen.getByLabelText("CPF ou CNPJ").getAttribute("aria-invalid")).toBeNull();
    // Esperou a pessoa parar de digitar: não conferiu a cada letra.
    expect(pedidos.filter((p) => p.caminho.endsWith("/conferir")).length).toBeLessThan(4);

    await usuario.click(aprovar);
    await waitFor(() => expect(window.location.hash).toBe(`#/documentos/${OUTRO_ID}`));
    const aprovacao = pedidos.find((p) => p.caminho.endsWith("/aprovar"));
    expect(aprovacao?.corpo).toEqual({
      emitente: "Oficina Fictícia",
      cpf_cnpj: "12.ABC.345/01DE-35",
      data: "2026-12-10",
      valor_total: "350.00",
      valor_por_extenso: "",
      descricao: "Conserto de bicicleta",
    });
  });

  it("mostra o que a IA leu e permite desfazer a correção", async () => {
    const usuario = userEvent.setup();
    abrir();
    const descricao = await screen.findByLabelText("Descrição");
    await usuario.clear(descricao);
    await usuario.type(descricao, "Troca de pneu");
    expect(screen.getByText("Conserto de bicicleta")).toBeTruthy();

    await usuario.click(screen.getByRole("button", { name: "Desfazer a correção de Descrição" }));
    expect(descricao).toHaveProperty("value", "Conserto de bicicleta");
  });

  it("mostra os motivos quando a API recusa a aprovação", async () => {
    const usuario = userEvent.setup();
    const valorInvalido = {
      ...FALTA_CNPJ,
      codigo: "valor_invalido",
      campo: "valor_total",
      mensagem: "Valor ilegível.",
    };
    abrir({
      [`POST /documentos/${ID}/conferir`]: () => ({ motivos: [], pode_aprovar: true }),
      [`POST /documentos/${ID}/aprovar`]: () => ({
        status: 422,
        corpo: {
          detail: {
            mensagem: "Corrija os campos marcados antes de aprovar.",
            motivos: [valorInvalido],
          },
        },
      }),
    });
    await usuario.type(await screen.findByLabelText("CPF ou CNPJ"), "1");
    const aprovar = screen.getByRole("button", { name: "Aprovar" });
    await waitFor(() => expect(aprovar).toHaveProperty("disabled", false));
    await usuario.click(aprovar);

    expect(await screen.findByText("Corrija os campos marcados antes de aprovar.")).toBeTruthy();
    expect(screen.getByLabelText("Valor total").getAttribute("aria-invalid")).toBe("true");
    expect(window.location.hash).toBe(`#/documentos/${ID}`);
  });

  it("pede confirmação antes de rejeitar", async () => {
    const usuario = userEvent.setup();
    const pedidos = abrir({
      [`POST /documentos/${ID}/rejeitar`]: () => documento({ situacao: "rejeitado" }),
      "GET /documentos": () => [],
    });
    await usuario.click(await screen.findByRole("button", { name: "Rejeitar" }));
    expect(pedidos.some((p) => p.caminho.endsWith("/rejeitar"))).toBe(false);

    await usuario.click(screen.getByRole("button", { name: "Confirmar rejeição" }));
    await waitFor(() => expect(window.location.hash).toBe("#/?situacao=em_revisao"));
    expect(pedidos.some((p) => p.caminho.endsWith("/rejeitar"))).toBe(true);
  });

  it("documento já decidido aparece só para leitura", async () => {
    abrir(
      {},
      documento({
        situacao: "aprovado",
        revisado_em: "2026-12-20T15:30:00Z",
        motivos: [],
        tipo_mime: "image/png",
        paginas: 1,
        campos: [campo("cpf_cnpj", null, "12.ABC.345/01DE-35")],
      }),
    );
    const cnpj = await screen.findByLabelText("CPF ou CNPJ");
    expect(cnpj).toHaveProperty("readOnly", true);
    expect(cnpj).toHaveProperty("value", "12.ABC.345/01DE-35");
    expect(screen.getByText(/Aprovado por uma pessoa em 20\/12\/2026/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Aprovar" })).toBeNull();
    expect(screen.getByAltText("recibo-01.pdf")).toHaveProperty(
      "src",
      expect.stringContaining(`/documentos/${ID}/arquivo`),
    );
  });

  it("avisa quando o documento não existe", async () => {
    servidorFalso({});
    render(<Revisao id={ID} />);
    expect(await screen.findByText("não existe")).toBeTruthy();
  });
});
