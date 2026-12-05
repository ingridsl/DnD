import { useEffect, useState } from "react";

export default function MonsterTypesPage({ databaseStatus, statusText }) {
  const [types, setTypes] = useState([]);
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetch("/api/monster-types")
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Não foi possível carregar os tipos.");
        setTypes(data.results);
      })
      .catch((requestError) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  async function addType(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const response = await fetch("/api/monster-types", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Não foi possível adicionar o tipo.");
      setTypes((current) => [...current, data.name].sort((a, b) => a.localeCompare(b)));
      setName("");
      setSuccess(`Tipo "${data.name}" adicionado.`);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <nav className="main-nav" aria-label="Navegação principal">
          <a href="/">Início</a>
          <a href="/monstros">Monstros</a>
          <a href="/tipos" aria-current="page">Tipos</a>
          <a href="/atributos">Atributos</a>
        </nav>
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> CONFIGURAÇÃO DO BESTIÁRIO</p>
        <h1>Tipos de criatura</h1>
        <p className="intro">Cadastre os tipos que poderão ser selecionados nos monstros.</p>
      </section>

      <section className="type-management" aria-label="Gerenciar tipos de criatura">
        <form className="type-add-form" onSubmit={addType}>
          <label htmlFor="monster-type-name">Novo tipo</label>
          <input
            id="monster-type-name"
            maxLength="100"
            onChange={(event) => setName(event.target.value)}
            placeholder="Ex.: Monstruosidade"
            required
            value={name}
          />
          <button className="search-button" disabled={saving} type="submit">
            {saving ? "Adicionando..." : "Adicionar tipo"}
          </button>
        </form>

        {error && <p className="catalog-message error-message" role="alert">{error}</p>}
        {success && <p className="catalog-message type-success" role="status">{success}</p>}
        <div className="catalog-summary">
          <span>{loading ? "Carregando..." : `${types.length} tipos cadastrados`}</span>
          <a href="/monstros">Voltar ao bestiário</a>
        </div>
        <ul className="type-list">
          {types.map((type) => <li key={type}>{type}</li>)}
        </ul>
      </section>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
