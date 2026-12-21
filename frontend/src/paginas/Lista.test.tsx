import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import { Lista } from "./Lista";
import { documento, ID, OUTRO_ID, servidorFalso } from "../testes/servidor";

afterEach(cleanup);

describe("lista", () => {
  it("mostra os documentos da situação escolhida", async () => {
    const pedidos = servidorFalso({
      "GET /documentos": () => [documento({ valor: "1250.90" })],
    });
    render(<Lista situacao="em_revisao" />);

    const link = await screen.findByRole("link", { name: "recibo-01.pdf" });
    expect(link.getAttribute("href")).toBe(`#/documentos/${ID}`);
    expect(screen.getByText("R$ 1.250,90")).toBeTruthy();
    expect(screen.getByText("10/12/2026")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Em revisão" }).getAttribute("aria-current")).toBe(
      "page",
    );
    expect(pedidos[0]?.caminho).toBe("/documentos");
  });

  it("filtro Todos não manda situação", async () => {
    let busca = "";
    servidorFalso({
      "GET /documentos": ({ url }) => {
        busca = url.search;
        return [];
      },
    });
    render(<Lista situacao={null} />);
    expect(await screen.findByText("Nenhum documento aqui.")).toBeTruthy();
    expect(busca).not.toContain("situacao");
  });

  it("envia um arquivo e mostra o resultado", async () => {
    const usuario = userEvent.setup();
    const pedidos = servidorFalso({
      "GET /documentos": () => [],
      "POST /documentos": () => ({
        status: 201,
        corpo: { ja_enviado: false, documento: documento() },
      }),
    });
    render(<Lista situacao="em_revisao" />);
    const arquivo = new File(["%PDF-1.7"], "recibo.pdf", { type: "application/pdf" });
    await usuario.upload(screen.getByLabelText(/Enviar recibo/), arquivo);
    await usuario.click(screen.getByRole("button", { name: "Enviar" }));

    expect(await screen.findByText(/Resultado: em revisão/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Abrir o documento" }).getAttribute("href")).toBe(
      `#/documentos/${ID}`,
    );
    const envio = pedidos.find((p) => p.metodo === "POST");
    expect((envio?.corpo as FormData).get("arquivo")).toBe(arquivo);
  });

  it("avisa quando o arquivo é recusado", async () => {
    const usuario = userEvent.setup();
    servidorFalso({
      "GET /documentos": () => [],
      "POST /documentos": () => ({
        status: 415,
        corpo: {
          detail: { codigo: "tipo_nao_aceito", mensagem: "Envie um arquivo PDF, JPG ou PNG." },
        },
      }),
    });
    render(<Lista situacao="em_revisao" />);
    await usuario.upload(screen.getByLabelText(/Enviar recibo/), new File(["x"], "x.pdf"));
    await usuario.click(screen.getByRole("button", { name: "Enviar" }));
    expect(await screen.findByText("Envie um arquivo PDF, JPG ou PNG.")).toBeTruthy();
  });

  it("documento com erro pode ser lido de novo", async () => {
    const usuario = userEvent.setup();
    const comErro = documento({ id: OUTRO_ID, situacao: "erro", erro: "Limite de uso." });
    const pedidos = servidorFalso({
      "GET /documentos": () => [comErro],
      [`POST /documentos/${OUTRO_ID}/reprocessar`]: () =>
        documento({ id: OUTRO_ID, situacao: "aprovado" }),
    });
    render(<Lista situacao="erro" />);
    await usuario.click(await screen.findByRole("button", { name: "Tentar de novo" }));
    expect(await screen.findByText(/Documento lido de novo: aprovado/)).toBeTruthy();
    await waitFor(() => expect(pedidos.filter((p) => p.metodo === "GET")).toHaveLength(2));
  });

  it("tem o link da exportação", async () => {
    servidorFalso({ "GET /documentos": () => [] });
    render(<Lista situacao="aprovado" />);
    const exportar = await screen.findByRole("link", { name: "Exportar aprovados (CSV)" });
    expect(exportar.getAttribute("href")).toBe("/exportacao/aprovados.csv");
  });

  it("avisa quando o servidor está desligado", async () => {
    servidorFalso({});
    globalThis.fetch = (() => Promise.reject(new TypeError("falhou"))) as typeof fetch;
    render(<Lista situacao="em_revisao" />);
    expect(await screen.findByText(/Não foi possível falar com o servidor/)).toBeTruthy();
  });
});
