import { useEffect, useMemo, useState } from "react";
import Navigation from "./Navigation.jsx";

const catalogs = {
  spells: {
    title: "Feitiços",
    eyebrow: "COMPÊNDIO DO MESTRE",
    description: "Pesquise feitiços do SRD 5.1 e abra a referência completa na fonte.",
    endpoint: "/api/spells",
    source: "Open5e · SRD 5.1",
    sourceUrl: "https://api.open5e.com/v1/spells/?document__slug=wotc-srd",
    searchLabel: "Buscar feitiço",
    columns: [
      ["name", "Nome"],
      ["level", "Nível"],
      ["school", "Escola"],
      ["range", "Alcance"],
      ["casting_time", "Conjuração"],
      ["classes", "Classes"],
    ],
  },
  weapons: {
    title: "Armas",
    eyebrow: "COMPÊNDIO DO MESTRE",
    description: "A coluna indica qual modificador usar; o bônus total também depende da proficiência e da ficha.",
    endpoint: "/api/equipment/weapons",
    source: "D&D 5e API · regras de 2014",
    sourceUrl: "https://www.dnd5eapi.co/",
    searchLabel: "Buscar arma",
    columns: [
      ["name", "Nome"],
      ["attack_ability", "Atributo de ATQ"],
      ["category", "Categoria"],
      ["damage", "Dano"],
      ["range", "Alcance"],
      ["cost", "Custo"],
      ["weight", "Peso (lb)"],
    ],
  },
  shields: {
    title: "Escudos",
    eyebrow: "COMPÊNDIO DO MESTRE",
    description: "Consulte os dados básicos do escudo e abra a referência externa.",
    endpoint: "/api/equipment/shields",
    source: "D&D 5e API · regras de 2014",
    sourceUrl: "https://www.dnd5eapi.co/",
    searchLabel: "Buscar escudo",
    columns: [
      ["name", "Nome"],
      ["armor_class", "Bônus de CA"],
      ["cost", "Custo"],
      ["weight", "Peso (lb)"],
    ],
  },
};

function getCellValue(item, field) {
  if (field === "weight") return item.weight == null ? "—" : item.weight;
  if (field === "armor_class") return item.armor_class == null ? "—" : `+${item.armor_class}`;
  if (field === "range" && item.range == null) return "—";
  if (field === "properties" && item.properties?.length) return item.properties.join(", ");
  return item[field] || "—";
}

export default function ReferenceCatalogPage({
  kind,
  databaseStatus,
  statusText,
}) {
  const catalog = catalogs[kind];
  const [items, setItems] = useState([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");

    fetch(catalog.endpoint, { signal: controller.signal })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) {
          if (response.status === 404) {
            throw new Error(
              "O backend em execução ainda não tem esta rota. Pare e reinicie a API com `uvicorn main:app --reload`.",
            );
          }
          throw new Error(data.detail || "Não foi possível carregar o catálogo.");
        }
        return data;
      })
      .then((data) => {
        if (!controller.signal.aborted) setItems(data.results);
      })
      .catch((requestError) => {
        if (!controller.signal.aborted) setError(requestError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [catalog.endpoint]);

  const visibleItems = useMemo(() => {
    const term = query.trim().toLocaleLowerCase("pt-BR");
    const compare = new Intl.Collator("pt-BR").compare;
    return items
      .filter((item) => !term || Object.values(item)
        .flatMap((value) => Array.isArray(value) ? value : [value])
        .some((value) => String(value ?? "").toLocaleLowerCase("pt-BR").includes(term)))
      .sort((a, b) => compare(a.name, b.name));
  }, [items, query]);

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation activePage={kind} />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> {catalog.eyebrow}</p>
        <h1>{catalog.title}</h1>
        <p className="intro">{catalog.description}</p>
      </section>

      <section className="reference-catalog" aria-label={`Catálogo de ${catalog.title.toLocaleLowerCase("pt-BR")}`}>
        <label className="reference-search">
          {catalog.searchLabel}
          <input
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Digite para filtrar..."
            type="search"
            value={query}
          />
        </label>

        <div className="catalog-summary" aria-live="polite">
          <span>
            {loading ? "Carregando..." : `${visibleItems.length} de ${items.length} encontrados`}
          </span>
          <span>{catalog.source}</span>
        </div>

        {error && <p className="catalog-message error-message" role="alert">{error}</p>}
        {!error && !loading && visibleItems.length === 0 && (
          <p className="catalog-message">Nenhum item encontrado.</p>
        )}
        {visibleItems.length > 0 && (
          <div className="reference-table-wrap">
            <table className="reference-table">
              <thead>
                <tr>
                  {catalog.columns.map(([field, label]) => (
                    <th key={field} scope="col">{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visibleItems.map((item) => (
                  <tr key={item.name}>
                    {catalog.columns.map(([field]) => (
                      <td key={field}>
                        {field === "name" ? (
                          <a
                            className="reference-item-link"
                            href={item.url}
                            rel="noreferrer"
                            target="_blank"
                          >
                            {item.name}
                            <span aria-hidden="true"> ↗</span>
                          </a>
                        ) : getCellValue(item, field)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <p className="source-note">
        Dados de <a href={catalog.sourceUrl} rel="noreferrer" target="_blank">{catalog.source}</a>.
        Os nomes abrem a fonte externa em uma nova aba.
      </p>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
