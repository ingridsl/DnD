import { useEffect, useState } from "react";

const pageSize = 50;

function buildUrl(filters, page) {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== "") params.set(key, value);
  });
  return `/api/monsters?${params.toString()}`;
}

export default function MonstersPage({ databaseStatus, statusText }) {
  const [form, setForm] = useState({
    q: "",
    type: "",
    cr_min: "",
    cr_max: "",
    xp_min: "",
    xp_max: "",
  });
  const [filters, setFilters] = useState({});
  const [page, setPage] = useState(1);
  const [catalog, setCatalog] = useState({ results: [], total: 0, page: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    fetch(buildUrl(filters, page))
      .then(async (response) => {
        if (!response.ok) {
          throw new Error("Não foi possível carregar os monstros do banco.");
        }
        return response.json();
      })
      .then((data) => {
        if (active) setCatalog(data);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [filters, page]);

  function updateForm(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  function submitSearch(event) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...form });
  }

  const pageCount = Math.max(1, Math.ceil(catalog.total / pageSize));

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <nav className="main-nav" aria-label="Navegação principal">
          <a href="/" className="nav-home">Início</a>
          <a href="/monstros" aria-current="page">Monstros</a>
        </nav>
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> COMPÊNDIO DO MESTRE</p>
        <h1>Bestiário</h1>
        <p className="intro">
          Encontre criaturas por nome, tipo, nível de desafio ou experiência.
        </p>
      </section>

      <section className="monster-catalog" aria-label="Catálogo de monstros">
        <form className="monster-filters" onSubmit={submitSearch}>
          <label className="filter-search">
            Nome em português ou inglês
            <input
              name="q"
              onChange={updateForm}
              placeholder="Ex.: Aboleth"
              value={form.q}
            />
          </label>
          <label>
            Tipo
            <input
              name="type"
              onChange={updateForm}
              placeholder="Ex.: dragão"
              value={form.type}
            />
          </label>
          <label>
            ND mínimo
            <input min="0" name="cr_min" onChange={updateForm} step="0.125" type="number" value={form.cr_min} />
          </label>
          <label>
            ND máximo
            <input min="0" name="cr_max" onChange={updateForm} step="0.125" type="number" value={form.cr_max} />
          </label>
          <label>
            XP mínimo
            <input min="0" name="xp_min" onChange={updateForm} type="number" value={form.xp_min} />
          </label>
          <label>
            XP máximo
            <input min="0" name="xp_max" onChange={updateForm} type="number" value={form.xp_max} />
          </label>
          <button className="search-button" type="submit">Buscar monstros</button>
        </form>

        <div className="catalog-summary" aria-live="polite">
          <span>{loading ? "Buscando..." : `${catalog.total} criaturas encontradas`}</span>
          <span>SRD 5.1 + índice bilíngue</span>
        </div>

        {error && <p className="catalog-message error-message">{error}</p>}
        {!error && !loading && catalog.total === 0 && (
          <p className="catalog-message">
            Nenhum monstro encontrado. O catálogo começa com dados abertos do SRD 5.1;
            nomes em português e páginas impressas ainda precisam ser validados.
          </p>
        )}

        {catalog.results.length > 0 && (
          <div className="monster-table-wrap">
            <table className="monster-table">
              <thead>
                <tr>
                  <th scope="col">Nome (EN)</th>
                  <th scope="col">Nome (PT)</th>
                  <th scope="col">Tipo</th>
                  <th scope="col">ND</th>
                  <th scope="col">XP</th>
                  <th scope="col">Livro (EN)</th>
                  <th scope="col">Livro (PT)</th>
                </tr>
              </thead>
              <tbody>
                {catalog.results.map((monster) => (
                  <tr key={monster.id}>
                    <td>{monster.name_en}</td>
                    <td>{monster.name_pt || "—"}</td>
                    <td>{monster.type || "—"}</td>
                    <td>{monster.cr ?? "—"}</td>
                    <td>{monster.xp == null ? "—" : monster.xp.toLocaleString("pt-BR")}</td>
                    <td>{monster.page_en || "—"}</td>
                    <td>{monster.page_pt || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="catalog-pagination">
          <button
            disabled={page <= 1 || loading}
            onClick={() => setPage(page - 1)}
            type="button"
          >
            Anterior
          </button>
          <span>Página {page} de {pageCount}</span>
          <button
            disabled={page >= pageCount || loading}
            onClick={() => setPage(page + 1)}
            type="button"
          >
            Próxima
          </button>
        </div>
      </section>

      <p className="source-note">
        Base do <a href="https://api.open5e.com/v1/monsters/?document__slug=wotc-srd" target="_blank" rel="noreferrer">SRD 5.1 via Open5e</a>,
        enriquecida com pares legíveis do índice compilado pelo usuário. O SRD é parcial; nomes e páginas
        não confirmados permanecem vazios.
      </p>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
