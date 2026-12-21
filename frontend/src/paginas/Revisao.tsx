import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, mensagemDeErro } from "../api";
import { Selo } from "../componentes/Selo";
import { Visualizador } from "../componentes/Visualizador";
import { enderecoDaLista, enderecoDoDocumento, SITUACAO_INICIAL } from "../rotas";
import { descreverCampo, formatarMomento, valorFinal } from "../textos";
import type { Conferencia, DocumentoCompleto, Motivo, Valores } from "../tipos";

// Espera a pessoa parar de digitar antes de conferir de novo.
const ESPERA_PARA_CONFERIR = 400;

export function Revisao({ id }: { id: string }) {
  const [documento, setDocumento] = useState<DocumentoCompleto | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let ativo = true;
    setDocumento(null);
    setErro(null);
    api
      .detalhar(id)
      .then((lido) => ativo && setDocumento(lido))
      .catch((falha: unknown) => ativo && setErro(mensagemDeErro(falha)));
    return () => {
      ativo = false;
    };
  }, [id]);

  return (
    <>
      <p>
        <a href={enderecoDaLista(SITUACAO_INICIAL)}>← Voltar para a lista</a>
      </p>
      {erro && <p className="aviso aviso-erro">{erro}</p>}
      {!documento && !erro && <p aria-live="polite">Carregando…</p>}
      {documento && (
        <div className="revisao">
          <Visualizador documento={documento} />
          <Painel key={documento.id} documento={documento} aoMudar={setDocumento} />
        </div>
      )}
    </>
  );
}

interface PainelProps {
  documento: DocumentoCompleto;
  aoMudar: (documento: DocumentoCompleto) => void;
}

function Painel({ documento, aoMudar }: PainelProps) {
  const editavel = documento.situacao === "em_revisao";
  const lidos = Object.fromEntries(documento.campos.map((c) => [c.nome, c.valor_extraido ?? ""]));
  const [valores, setValores] = useState<Valores>(() =>
    Object.fromEntries(documento.campos.map((c) => [c.nome, valorFinal(c)])),
  );
  const [conferencia, setConferencia] = useState<Conferencia>({
    motivos: documento.motivos,
    pode_aprovar: !documento.motivos.some((m) => m.impede_aprovacao),
  });
  const [conferindo, setConferindo] = useState(false);
  const [decidindo, setDecidindo] = useState(false);
  const [confirmarRejeicao, setConfirmarRejeicao] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const editou = useRef(false);

  // Cada mudança confere de novo. A conferência antiga é cancelada.
  useEffect(() => {
    if (!editavel || !editou.current) return;
    const cancelar = new AbortController();
    setConferindo(true);
    const espera = setTimeout(() => {
      api
        .conferir(documento.id, valores, cancelar.signal)
        .then((nova) => {
          setConferencia(nova);
          setConferindo(false);
        })
        .catch((falha: unknown) => {
          if (cancelar.signal.aborted) return;
          setErro(mensagemDeErro(falha));
          setConferindo(false);
        });
    }, ESPERA_PARA_CONFERIR);
    return () => {
      clearTimeout(espera);
      cancelar.abort();
    };
  }, [documento.id, editavel, valores]);

  function mudar(nome: string, valor: string) {
    editou.current = true;
    setErro(null);
    setValores((atuais) => ({ ...atuais, [nome]: valor }));
  }

  async function decidir(acao: () => Promise<DocumentoCompleto>) {
    setDecidindo(true);
    setErro(null);
    try {
      aoMudar(await acao());
      await irParaOProximo(documento.id);
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      const motivos = (falha as { motivos?: Motivo[] }).motivos;
      if (motivos?.length) setConferencia({ motivos, pode_aprovar: false });
    } finally {
      setDecidindo(false);
      setConfirmarRejeicao(false);
    }
  }

  function aprovar(evento: FormEvent) {
    evento.preventDefault();
    if (podeAprovar) void decidir(() => api.aprovar(documento.id, valores));
  }

  const gerais = conferencia.motivos.filter((m) => !m.campo || !(m.campo in valores));
  const podeAprovar = editavel && conferencia.pode_aprovar && !conferindo && !decidindo;

  return (
    <form className="painel" onSubmit={aprovar} aria-labelledby="titulo-revisao">
      <div className="painel-topo">
        <h2 id="titulo-revisao">Revisão</h2>
        <Selo situacao={documento.situacao} />
      </div>
      <Situacao documento={documento} />

      {gerais.length > 0 && (
        <ul className="motivos">
          {gerais.map((motivo) => (
            <li key={motivo.codigo} className={motivo.impede_aprovacao ? "impede" : "aviso"}>
              {motivo.mensagem}
            </li>
          ))}
        </ul>
      )}

      {documento.campos.map((campo) => (
        <CampoEditavel
          key={campo.nome}
          nome={campo.nome}
          valor={valores[campo.nome] ?? ""}
          lido={lidos[campo.nome] ?? ""}
          motivos={conferencia.motivos.filter((m) => m.campo === campo.nome)}
          editavel={editavel}
          aoMudar={mudar}
        />
      ))}

      <div aria-live="polite" className="estado">
        {erro && <p className="aviso aviso-erro">{erro}</p>}
        {editavel && conferindo && <p>Conferindo…</p>}
        {editavel && !conferindo && !conferencia.pode_aprovar && (
          <p>Corrija os campos marcados em vermelho para poder aprovar.</p>
        )}
      </div>

      {editavel && (
        <div className="acoes">
          <button type="submit" className="principal" disabled={!podeAprovar}>
            Aprovar
          </button>
          {confirmarRejeicao ? (
            <>
              <button
                type="button"
                className="perigo"
                disabled={decidindo}
                onClick={() => void decidir(() => api.rejeitar(documento.id))}
              >
                Confirmar rejeição
              </button>
              <button type="button" onClick={() => setConfirmarRejeicao(false)}>
                Cancelar
              </button>
            </>
          ) : (
            <button type="button" disabled={decidindo} onClick={() => setConfirmarRejeicao(true)}>
              Rejeitar
            </button>
          )}
        </div>
      )}
    </form>
  );
}

function Situacao({ documento }: { documento: DocumentoCompleto }) {
  if (documento.situacao === "em_revisao") {
    return (
      <p>Confira cada campo com o documento ao lado. O que você mudar fica salvo como correção.</p>
    );
  }
  if (documento.situacao === "erro") {
    return <p className="aviso aviso-erro">A leitura falhou: {documento.erro}</p>;
  }
  const quem = documento.revisado_em
    ? `por uma pessoa em ${formatarMomento(documento.revisado_em)}`
    : "pelas regras, sem revisão";
  if (documento.situacao === "processando") return <p>O documento ainda está sendo lido.</p>;
  return (
    <p>
      {documento.situacao === "aprovado" ? "Aprovado" : "Rejeitado"} {quem}.
    </p>
  );
}

interface CampoProps {
  nome: string;
  valor: string;
  lido: string;
  motivos: Motivo[];
  editavel: boolean;
  aoMudar: (nome: string, valor: string) => void;
}

function CampoEditavel({ nome, valor, lido, motivos, editavel, aoMudar }: CampoProps) {
  const { rotulo, dica, longo } = descreverCampo(nome);
  const id = `campo-${nome}`;
  const impede = motivos.some((m) => m.impede_aprovacao);
  const corrigido = valor !== lido;
  const descricoes = [
    motivos.length ? `${id}-motivos` : null,
    corrigido ? `${id}-lido` : null,
    dica ? `${id}-dica` : null,
  ].filter(Boolean);

  const propriedades = {
    id,
    value: valor,
    readOnly: !editavel,
    "aria-invalid": impede || undefined,
    "aria-describedby": descricoes.join(" ") || undefined,
    onChange: (evento: { target: { value: string } }) => aoMudar(nome, evento.target.value),
  };

  return (
    <div className={`campo${impede ? " campo-impede" : motivos.length ? " campo-aviso" : ""}`}>
      <label htmlFor={id}>{rotulo}</label>
      {longo ? <textarea rows={2} {...propriedades} /> : <input type="text" {...propriedades} />}
      {motivos.length > 0 && (
        <ul id={`${id}-motivos`} className="motivos-do-campo">
          {motivos.map((motivo) => (
            <li key={motivo.codigo}>{motivo.mensagem}</li>
          ))}
        </ul>
      )}
      {corrigido && (
        <p id={`${id}-lido`} className="lido">
          Lido pela IA: {lido ? <q>{lido}</q> : <em>vazio</em>}
          {editavel && (
            <button
              type="button"
              className="link"
              aria-label={`Desfazer a correção de ${rotulo}`}
              onClick={() => aoMudar(nome, lido)}
            >
              Desfazer
            </button>
          )}
        </p>
      )}
      {dica && editavel && (
        <p id={`${id}-dica`} className="dica">
          {dica}
        </p>
      )}
    </div>
  );
}

/** Depois de decidir, abre o próximo documento em revisão, ou volta para a lista. */
async function irParaOProximo(atual: string) {
  const pendentes = await api.listar("em_revisao", 0, 2).catch(() => []);
  const proximo = pendentes.find((d) => d.id !== atual);
  window.location.hash = proximo
    ? enderecoDoDocumento(proximo.id)
    : enderecoDaLista(SITUACAO_INICIAL);
}
