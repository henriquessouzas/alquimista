import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { api, enderecos, mensagemDeErro as mensagem } from "../api";
import { Selo } from "../componentes/Selo";
import { enderecoDaLista, enderecoDoDocumento } from "../rotas";
import { formatarData, formatarMomento, formatarValor, NOMES_DAS_SITUACOES } from "../textos";
import type { DocumentoResumido, Situacao } from "../tipos";

const POR_PAGINA = 50;
const FILTROS: (Situacao | null)[] = ["em_revisao", "aprovado", "rejeitado", "erro", null];

type Aviso = { tipo: "ok" | "erro"; texto: string; id?: string } | null;

export function Lista({ situacao }: { situacao: Situacao | null }) {
  const [documentos, setDocumentos] = useState<DocumentoResumido[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [haMais, setHaMais] = useState(false);
  const [aviso, setAviso] = useState<Aviso>(null);

  const carregar = useCallback(
    async (pular: number) => {
      setCarregando(true);
      try {
        const pagina = await api.listar(situacao, pular, POR_PAGINA);
        setDocumentos((atuais) => (pular === 0 ? pagina : [...atuais, ...pagina]));
        setHaMais(pagina.length === POR_PAGINA);
      } catch (erro) {
        setAviso({ tipo: "erro", texto: mensagem(erro) });
      } finally {
        setCarregando(false);
      }
    },
    [situacao],
  );

  useEffect(() => {
    void carregar(0);
  }, [carregar]);

  async function reprocessar(id: string) {
    try {
      const documento = await api.reprocessar(id);
      setAviso({
        tipo: documento.situacao === "erro" ? "erro" : "ok",
        texto:
          documento.situacao === "erro"
            ? `Falhou de novo: ${documento.erro}`
            : `Documento lido de novo: ${NOMES_DAS_SITUACOES[documento.situacao].toLowerCase()}.`,
        id,
      });
      await carregar(0);
    } catch (erro) {
      setAviso({ tipo: "erro", texto: mensagem(erro) });
    }
  }

  return (
    <>
      <Envio
        aoEnviar={(novoAviso) => {
          setAviso(novoAviso);
          void carregar(0);
        }}
      />

      <div aria-live="polite">
        {aviso && (
          <p className={`aviso aviso-${aviso.tipo}`}>
            {aviso.texto}{" "}
            {aviso.id && <a href={enderecoDoDocumento(aviso.id)}>Abrir o documento</a>}
          </p>
        )}
      </div>

      <section aria-labelledby="titulo-lista">
        <div className="lista-topo">
          <h2 id="titulo-lista">Documentos</h2>
          <a className="botao" href={enderecos.exportacao} download>
            Exportar aprovados (CSV)
          </a>
        </div>

        <nav aria-label="Filtrar por situação" className="filtros">
          {FILTROS.map((filtro) => (
            <a
              key={filtro ?? "todos"}
              href={enderecoDaLista(filtro)}
              aria-current={filtro === situacao ? "page" : undefined}
            >
              {filtro ? NOMES_DAS_SITUACOES[filtro] : "Todos"}
            </a>
          ))}
        </nav>

        {documentos.length === 0 && !carregando ? (
          <p className="vazio">Nenhum documento aqui.</p>
        ) : (
          <table>
            <caption className="so-leitor">
              Documentos{" "}
              {situacao ? NOMES_DAS_SITUACOES[situacao].toLowerCase() : "de todas as situações"}
            </caption>
            <thead>
              <tr>
                <th scope="col">Arquivo</th>
                <th scope="col">Enviado em</th>
                <th scope="col">Situação</th>
                <th scope="col" className="numero">
                  Valor
                </th>
                <th scope="col">Data</th>
                <th scope="col">
                  <span className="so-leitor">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {documentos.map((documento) => (
                <tr key={documento.id}>
                  <td>
                    <a href={enderecoDoDocumento(documento.id)}>{documento.nome_arquivo}</a>
                  </td>
                  <td>{formatarMomento(documento.enviado_em)}</td>
                  <td>
                    <Selo situacao={documento.situacao} />
                  </td>
                  <td className="numero">{formatarValor(documento.valor)}</td>
                  <td>{formatarData(documento.data)}</td>
                  <td>
                    {documento.situacao === "erro" && (
                      <button type="button" onClick={() => void reprocessar(documento.id)}>
                        Tentar de novo
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {carregando && <p aria-live="polite">Carregando…</p>}
        {haMais && !carregando && (
          <button type="button" onClick={() => void carregar(documentos.length)}>
            Carregar mais
          </button>
        )}
      </section>
    </>
  );
}

function Envio({ aoEnviar }: { aoEnviar: (aviso: Aviso) => void }) {
  const campo = useRef<HTMLInputElement>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    const arquivo = campo.current?.files?.[0];
    if (!arquivo) {
      aoEnviar({ tipo: "erro", texto: "Escolha um arquivo antes de enviar." });
      return;
    }
    setEnviando(true);
    try {
      const { ja_enviado, documento } = await api.enviar(arquivo);
      const resultado =
        documento.situacao === "erro"
          ? `A leitura falhou: ${documento.erro}`
          : `Resultado: ${NOMES_DAS_SITUACOES[documento.situacao].toLowerCase()}.`;
      aoEnviar({
        tipo: documento.situacao === "erro" ? "erro" : "ok",
        texto: ja_enviado ? `Este arquivo já tinha sido enviado. ${resultado}` : resultado,
        id: documento.id,
      });
      if (campo.current) campo.current.value = "";
    } catch (erro) {
      aoEnviar({ tipo: "erro", texto: mensagem(erro) });
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form className="envio" onSubmit={(evento) => void enviar(evento)}>
      <label htmlFor="arquivo">Enviar recibo (PDF, JPG ou PNG, até 10 MB)</label>
      <div className="envio-linha">
        <input
          ref={campo}
          id="arquivo"
          type="file"
          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
        />
        <button type="submit" className="principal" disabled={enviando}>
          {enviando ? "Lendo o documento…" : "Enviar"}
        </button>
      </div>
    </form>
  );
}
