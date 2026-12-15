import { useEffect, useState } from "react";

export default function MonsterTypeChart() {
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/monster-type-counts", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("Não foi possível carregar os tipos de monstros.");
        return response.json();
      })
      .then((data) => setResults(data.results))
      .catch(() => {
        if (!controller.signal.aborted) setError("Não foi possível carregar os tipos de monstros.");
      });
    return () => controller.abort();
  }, []);

  const total = results?.reduce((sum, item) => sum + item.count, 0) ?? 0;
  let position = 0;
  const slices = (results || []).map((item, index) => {
    const start = position;
    position += item.count / total * 100;
    return { ...item, color: `hsl(${index * 137.508 % 360} 58% 64%)`, start, end: position };
  });
  const gradient = slices.map((slice) => `${slice.color} ${slice.start}% ${slice.end}%`).join(", ");

  return (
    <section className="tools-section" aria-labelledby="monster-types-chart-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">SEU BESTIÁRIO</p>
          <h2 id="monster-types-chart-title">Monstros por tipo</h2>
        </div>
      </div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {!error && results === null && <p role="status">Carregando monstros...</p>}
      {!error && results !== null && total === 0 && <p>Nenhum monstro cadastrado.</p>}
      {!error && total > 0 && (
        <div className="monster-chart">
          <div className="monster-chart-pie" role="img" aria-label={`Distribuição de ${total} monstros por tipo. Consulte a legenda para os detalhes.`} style={{ background: `conic-gradient(${gradient})` }} />
          <div>
            <p className="monster-chart-total">{total} monstros no bestiário</p>
            <ul className="monster-chart-legend">
              {slices.map((slice) => (
                <li key={slice.type ?? "__sem_tipo__"}>
                  <span className="monster-chart-swatch" style={{ backgroundColor: slice.color }} aria-hidden="true" />
                  <span>{slice.type || "Sem tipo"}</span>
                  <strong>{slice.count} ({(slice.count / total * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%)</strong>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}
