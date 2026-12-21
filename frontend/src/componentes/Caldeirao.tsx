// Caldeirão em pixel art, desenhado aqui mesmo: cada letra é um pixel de uma cor.
const DESENHO = [
  "....b.....b.....",
  "..b...b..b...b..",
  ".....b....b.....",
  "..oooooooooooo..",
  ".oddddddddddddo.",
  ".oppppppppppppo.",
  "..kkkkkkkkkkkk..",
  ".kkkkkkkkkkkkkk.",
  ".kkkkkkkkkkkkkk.",
  ".kkkkkkkkkkkkkk.",
  "..kkkkkkkkkkkk..",
  "...kkkkkkkkkk...",
  "...k........k...",
];

const CORES: Record<string, string> = {
  o: "var(--ouro)",
  d: "var(--ouro-escuro)",
  p: "var(--pocao)",
  k: "var(--ferro)",
  b: "var(--bolha)",
};

export function Caldeirao({ tamanho = 40 }: { tamanho?: number }) {
  const largura = DESENHO[0]?.length ?? 0;
  return (
    <svg
      className="caldeirao"
      width={tamanho}
      height={(tamanho * DESENHO.length) / largura}
      viewBox={`0 0 ${largura} ${DESENHO.length}`}
      shapeRendering="crispEdges"
      aria-hidden="true"
    >
      {DESENHO.flatMap((linha, y) =>
        [...linha].map((pixel, x) =>
          pixel === "." ? null : (
            <rect
              key={`${x}-${y}`}
              x={x}
              y={y}
              width={1}
              height={1}
              fill={CORES[pixel]}
              className={pixel === "b" ? "bolha" : undefined}
            />
          ),
        ),
      )}
    </svg>
  );
}
