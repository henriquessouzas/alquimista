import { Caldeirao } from "./componentes/Caldeirao";
import { Lista } from "./paginas/Lista";
import { Revisao } from "./paginas/Revisao";
import { enderecoDaLista, SITUACAO_INICIAL, useRota } from "./rotas";

export function App() {
  const rota = useRota();
  return (
    <>
      <a className="pular" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="cabecalho">
        <a href={enderecoDaLista(SITUACAO_INICIAL)} className="marca">
          <Caldeirao />
          <span>Alquimista</span>
        </a>
        <p>Recibos lidos por IA, conferidos por regras e revisados por pessoas.</p>
      </header>
      <main id="conteudo" tabIndex={-1}>
        {rota.pagina === "documento" ? (
          <Revisao id={rota.id} />
        ) : (
          <Lista situacao={rota.situacao} />
        )}
      </main>
    </>
  );
}
