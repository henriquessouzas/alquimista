import { useState } from "react";
import { enderecos } from "../api";
import type { DocumentoCompleto } from "../tipos";

/** O documento como imagem. Páginas de PDF chegam já convertidas pelo servidor. */
export function Visualizador({ documento }: { documento: DocumentoCompleto }) {
  const [ampliado, setAmpliado] = useState(false);
  const pdf = documento.tipo_mime === "application/pdf";
  const imagens = pdf
    ? Array.from({ length: documento.paginas }, (_, i) => ({
        endereco: enderecos.pagina(documento.id, i + 1),
        descricao: `Página ${i + 1} de ${documento.paginas} de ${documento.nome_arquivo}`,
      }))
    : [{ endereco: enderecos.arquivo(documento.id), descricao: documento.nome_arquivo }];

  return (
    <section className="visualizador" aria-label="Documento enviado">
      <div className="visualizador-barra">
        <span>{documento.nome_arquivo}</span>
        <button type="button" onClick={() => setAmpliado(!ampliado)} aria-pressed={ampliado}>
          {ampliado ? "Ajustar à largura" : "Ampliar"}
        </button>
      </div>
      <div className={ampliado ? "folhas ampliado" : "folhas"} tabIndex={0}>
        {imagens.map((imagem) => (
          <img key={imagem.endereco} src={imagem.endereco} alt={imagem.descricao} />
        ))}
      </div>
    </section>
  );
}
