import { useEffect, useState } from "react";
import Navigation from "./Navigation.jsx";

export default function AdventuresPage({ databaseStatus, statusText }) {
  const [adventures, setAdventures] = useState([]);
  const [encounters, setEncounters] = useState([]);
  const [id, setId] = useState("");
  const [name, setName] = useState("");
  const [level, setLevel] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [listError, setListError] = useState("");
  const [encounterError, setEncounterError] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [encountersLoading, setEncountersLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    async function load(url, onSuccess, onError) {
      try {
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (!controller.signal.aborted) onSuccess(data.results);
      } catch {
        if (!controller.signal.aborted) onError();
      }
    }
    load("/api/adventures", setAdventures, () => setListError("Não foi possível carregar as aventuras."));
    load("/api/encounters", (items) => {
      setEncounters(items);
      setEncountersLoading(false);
    }, () => {
      setEncounterError("Não foi possível carregar os encontros associados.");
      setEncountersLoading(false);
    });
    return () => controller.abort();
  }, []);

  function selectAdventure(value) {
    const adventure = adventures.find((item) => String(item.id) === value);
    setId(value);
    setName(adventure?.name || "");
    setLevel(adventure?.recommended_level == null ? "" : String(adventure.recommended_level));
    setDescription(adventure?.description || "");
    setError("");
    setMessage("");
  }

  async function saveAdventure(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (!name.trim()) {
      setError("Informe o nome da aventura.");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch(id ? `/api/adventures/${id}` : "/api/adventures", {
        method: id ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(), recommended_level: level === "" ? null : Number(level), description,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Confira os dados da aventura.");
      setAdventures((current) => [...current.filter((item) => item.id !== data.id), data]
        .sort((a, b) => a.name.localeCompare(b.name, "pt-BR")));
      setId(String(data.id));
      setName(data.name);
      setMessage("Aventura salva.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteAdventure() {
    const adventure = adventures.find((item) => String(item.id) === id);
    if (!adventure || !window.confirm(
      `Excluir a aventura "${adventure.name}" e todos os encontros associados? Esta ação não pode ser desfeita.`,
    )) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const response = await fetch(`/api/adventures/${id}`, { method: "DELETE" });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Não foi possível excluir a aventura.");
      setAdventures((current) => current.filter((item) => String(item.id) !== id));
      setEncounters((current) => current.filter((item) => String(item.adventure_id) !== id));
      selectAdventure("");
      setMessage("Aventura e encontros associados excluídos.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  const associatedEncounters = encounters.filter((encounter) => String(encounter.adventure_id) === id);

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation activePage="adventures" />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />{statusText}
        </div>
      </header>
      <section className="monster-heading">
        <p className="eyebrow"><span /> ORGANIZAÇÃO DA CAMPANHA</p>
        <h1>Aventuras</h1>
        <p className="intro">Crie aventuras e acompanhe seus encontros.</p>
      </section>
      <div className="encounter-layout">
        <section className="encounter-panel">
          <h2>Criar ou editar aventura</h2>
          <label>Selecionar aventura para editar
            <select value={id} disabled={busy} onChange={(event) => selectAdventure(event.target.value)}>
              <option value="">Nova aventura</option>
              {adventures.map((adventure) => <option key={adventure.id} value={adventure.id}>{adventure.name}</option>)}
            </select>
          </label>
          {listError && <p className="error-message" role="alert">{listError}</p>}
          <form className="adventure-form" onSubmit={saveAdventure}>
            <label>Nome da aventura
              <input maxLength="100" required value={name} onChange={(event) => setName(event.target.value)} />
            </label>
            <label>Nível recomendado de início (opcional)
              <input type="number" min="1" max="20" step="1" value={level} onChange={(event) => setLevel(event.target.value)} />
            </label>
            <label>Descrição (opcional)
              <textarea maxLength="10000" value={description} onChange={(event) => setDescription(event.target.value)} />
            </label>
            <div className="encounter-save-actions">
              <button type="submit" className="search-button" disabled={busy}>Salvar aventura</button>
              <button type="button" className="cell-action cancel" disabled={busy} onClick={() => selectAdventure("")}>Nova aventura</button>
              {id && <button type="button" className="cell-action adventure-delete" disabled={busy} onClick={deleteAdventure}>Excluir aventura</button>}
            </div>
          </form>
          {error && <p className="error-message" role="alert">{error}</p>}
          {message && <p role="status">{message}</p>}
        </section>
        <section className="encounter-panel">
          <h2>Encontros associados</h2>
          {!id && <p>Salve ou selecione uma aventura para ver seus encontros.</p>}
          {id && encountersLoading && <p role="status">Carregando encontros...</p>}
          {id && encounterError && <p className="error-message" role="alert">{encounterError}</p>}
          {id && !encountersLoading && !encounterError && (
            associatedEncounters.length ? (
              <ul>
                {associatedEncounters.map((encounter) => (
                  <li key={encounter.id}>
                    <a href={`/fichas/partida?encounter_id=${encounter.id}`}>{encounter.name}</a>
                  </li>
                ))}
              </ul>
            ) : <p>Nenhum encontro associado a esta aventura.</p>
          )}
          {id && <a href={`/fichas/partida?adventure_id=${id}`}>Criar novo encontro nesta aventura</a>}
        </section>
      </div>
      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
