import { useEffect, useState } from "react";
import Navigation from "./Navigation.jsx";

const pageSize = 50;
const ndHelpText =
  "1 monstro com ND igual ao nível do grupo costuma ser um desafio moderado para 4 personagens descansados. O ND é uma referência: composição e tamanho do grupo, recursos, terreno e quantidade de monstros alteram a dificuldade. ND 1/2, 1/4 e 1/8 são abaixo de 1. XP é o valor da criatura; em encontros com vários monstros, considere também o multiplicador do Livro do Mestre.";

function getMissingFields(monster) {
  const fields = [];
  if (!monster.name_pt) fields.push("nome em português");
  if (!monster.type) fields.push("tipo");
  if (monster.cr == null) fields.push("ND");
  if (monster.xp == null) fields.push("XP");
  if (monster.page_en == null) fields.push("página em inglês");
  if (monster.page_pt == null) fields.push("página em português");
  return fields;
}

function EditableCell({ monster, field, label, value, options = [], onSave }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value == null ? "" : String(value));
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const isEmpty = value == null || value === "";

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setSaveError("");
    try {
      const savedValue = draft.trim() === "" ? null : (
        field === "type" || field === "name_en" || field === "name_pt"
          ? draft.trim() : Number(draft)
      );
      await onSave(monster.id, field, savedValue);
      setEditing(false);
    } catch (error) {
      setSaveError(error.message);
    } finally {
      setSaving(false);
    }
  }

  const inputProps = {
    "aria-label": label,
    className: `catalog-edit-input${["type", "name_en", "name_pt"].includes(field) ? "" : " numeric"}`,
    onChange: (event) => setDraft(event.target.value),
    value: draft,
  };

  return editing ? (
    <form className="cell-edit-form" onSubmit={save}>
      {field === "type" ? (
        <select {...inputProps}>
          <option value="">Selecione</option>
          {options.map((option) => <option key={option} value={option}>{option}</option>)}
        </select>
      ) : field === "name_en" || field === "name_pt" ? (
        <input {...inputProps} maxLength="200" required={field === "name_en"} type="text" />
      ) : (
        <input
          {...inputProps}
          max={field === "cr" ? "30" : undefined}
          min={field === "cr" || field === "xp" ? "0" : "1"}
          step={field === "cr" ? "0.125" : "1"}
          title={field === "cr" ? ndHelpText : undefined}
          type="number"
        />
      )}
      <button aria-label={`Salvar ${label}`} className="cell-action save" disabled={saving} type="submit">
        {saving ? "…" : "Salvar"}
      </button>
      <button
        aria-label={`Cancelar edição de ${label}`}
        className="cell-action cancel"
        disabled={saving}
        onClick={() => {
          setDraft(value == null ? "" : String(value));
          setEditing(false);
          setSaveError("");
        }}
        type="button"
      >
        Cancelar
      </button>
      {saveError && <span className="cell-save-error" role="alert">{saveError}</span>}
    </form>
  ) : (
    <span className={`editable-value${isEmpty ? " is-empty" : ""}`}>
      <span>{isEmpty ? "—" : value}</span>
      <button
        aria-label={`${isEmpty ? "Adicionar" : "Editar"} ${label}`}
        className="edit-pencil"
        onClick={() => {
          setDraft(value == null ? "" : String(value));
          setEditing(true);
          setSaveError("");
        }}
        title={`${isEmpty ? "Adicionar" : "Editar"} ${label}`}
        type="button"
      >
        ✎
      </button>
    </span>
  );
}

function MonsterRow({ monster, types, onSave, onDelete, deleting }) {
  const missingFields = getMissingFields(monster);
  const cells = [
    ["type", `Tipo de ${monster.name_en}`, monster.type, types],
    ["cr", `ND de ${monster.name_en}`, monster.cr],
    ["xp", `XP de ${monster.name_en}`, monster.xp],
    ["page_en", `Página em inglês de ${monster.name_en}`, monster.page_en],
    ["page_pt", `Página em português de ${monster.name_en}`, monster.page_pt],
  ];

  return (
    <tr>
      <td className="monster-name-cell">
        {missingFields.length > 0 && (
          <span
            aria-label={`Informações faltando: ${missingFields.join(", ")}`}
            className="missing-warning"
            role="img"
            title={`Informações faltando: ${missingFields.join(", ")}`}
          >
            !
          </span>
        )}
        <EditableCell field="name_en" label={`Nome em inglês de ${monster.name_en}`} monster={monster} onSave={onSave} value={monster.name_en} />
      </td>
      <td><EditableCell field="name_pt" label={`Nome em português de ${monster.name_en}`} monster={monster} onSave={onSave} value={monster.name_pt} /></td>
      <td>{monster.homebrew && <span aria-label="Homebrew" role="img">✓</span>}</td>
      {cells.map(([field, label, value, options]) => (
        <td key={field}>
          <EditableCell
            field={field}
            label={label}
            monster={monster}
            onSave={onSave}
            options={options}
            value={value}
          />
        </td>
      ))}
      <td>
        {monster.homebrew && (
          <button
            aria-label={`Excluir ${monster.name_en}`}
            className="icon-round monster-delete"
            disabled={deleting}
            onClick={() => onDelete(monster)}
            title={`Excluir ${monster.name_en}`}
            type="button"
          >
            <svg aria-hidden="true" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 7h16M10 4h4M6 7l1 13h10l1-13M10 10v7M14 10v7" />
            </svg>
          </button>
        )}
      </td>
    </tr>
  );
}

function buildUrl(filters, page, sort) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    sort_by: sort.field,
    sort_direction: sort.direction,
  });
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== "") params.set(key, value);
  });
  return `/api/monsters?${params.toString()}`;
}

function SortHeader({ field, label, sort, onSort, children }) {
  const isActive = sort.field === field;

  return (
    <th
      aria-sort={isActive ? (sort.direction === "asc" ? "ascending" : "descending") : undefined}
      scope="col"
    >
      <button className="sortable-header" onClick={() => onSort(field)} type="button">
        {children || label}
        <span aria-hidden="true">
          {isActive ? (sort.direction === "asc" ? "▲" : "▼") : "↕"}
        </span>
      </button>
    </th>
  );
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
  const [sort, setSort] = useState({ field: "name_en", direction: "asc" });
  const [page, setPage] = useState(1);
  const [catalog, setCatalog] = useState({ results: [], total: 0, page: 1 });
  const [types, setTypes] = useState([]);
  const [typeError, setTypeError] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [incompleteTotal, setIncompleteTotal] = useState(null);
  const [incompleteError, setIncompleteError] = useState("");
  const [newMonster, setNewMonster] = useState({ name_en: "", name_pt: "", homebrew: false });
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");
  const [createSuccess, setCreateSuccess] = useState("");
  const [revision, setRevision] = useState(0);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    fetch("/api/monster-types")
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Não foi possível carregar os tipos.");
        setTypes(data.results);
      })
      .catch((requestError) => setTypeError(requestError.message));
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    fetch(buildUrl(filters, page, sort))
      .then(async (response) => {
        if (!response.ok) {
          throw new Error("Não foi possível carregar os monstros do banco.");
        }
        return response.json();
      })
      .then((data) => {
        if (!active) return;
        const lastPage = Math.max(1, Math.ceil(data.total / pageSize));
        if (page > lastPage) {
          setPage(lastPage);
          return;
        }
        setCatalog(data);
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
  }, [filters, page, sort, revision]);

  useEffect(() => {
    let active = true;
    setIncompleteTotal(null);
    setIncompleteError("");

    fetch("/api/monsters?incomplete_only=true&page=1&page_size=1")
      .then(async (response) => {
        if (!response.ok) throw new Error("Não foi possível contar os monstros incompletos.");
        const data = await response.json();
        if (!Number.isSafeInteger(data.total) || data.total < 0) {
          throw new Error("A contagem de monstros incompletos é inválida.");
        }
        if (active) setIncompleteTotal(data.total);
      })
      .catch((requestError) => {
        if (active) setIncompleteError(requestError.message);
      });

    return () => {
      active = false;
    };
  }, [revision]);

  function updateForm(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  function submitSearch(event) {
    event.preventDefault();
    setPage(1);
    setFilters((current) => ({
      ...form,
      incomplete_only: current.incomplete_only ?? "",
      homebrew_only: current.homebrew_only ?? "",
    }));
  }

  function toggleIncompleteOnly(event) {
    const incompleteOnly = event.target.checked ? "true" : "";
    setPage(1);
    setFilters((current) => ({ ...current, incomplete_only: incompleteOnly }));
  }

  function toggleHomebrewOnly(event) {
    const homebrewOnly = event.target.checked ? "true" : "";
    setPage(1);
    setFilters((current) => ({ ...current, homebrew_only: homebrewOnly }));
  }

  async function createMonster(event) {
    event.preventDefault();
    setCreating(true);
    setCreateError("");
    setCreateSuccess("");
    try {
      const response = await fetch("/api/monsters", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newMonster),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Confira os dados do monstro.");
      setNewMonster({ name_en: "", name_pt: "", homebrew: false });
      setCreateSuccess("Monstro cadastrado. Ajuste os filtros para encontrá-lo.");
      setPage(1);
      setRevision((current) => current + 1);
    } catch (requestError) {
      setCreateError(requestError.message);
    } finally {
      setCreating(false);
    }
  }

  function sortBy(field) {
    setPage(1);
    setSort((current) => ({
      field,
      direction: current.field === field && current.direction === "asc" ? "desc" : "asc",
    }));
  }

  async function saveMonster(monsterId, field, value) {
    const response = await fetch(`/api/monsters/${monsterId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ [field]: value }),
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(typeof body.detail === "string" ? body.detail : "Confira o valor informado.");
    }

    setCatalog((current) => ({
      ...current,
      results: current.results.map((monster) =>
        monster.id === monsterId ? { ...monster, [field]: value } : monster,
      ),
    }));
    setRevision((current) => current + 1);
  }

  async function deleteMonster(monster) {
    if (!window.confirm(
      `Excluir "${monster.name_pt || monster.name_en}" do bestiário? Esta ação não pode ser desfeita. ` +
      "Encontros e fichas existentes podem manter referências ao monstro excluído.",
    )) return;
    setDeleting(true);
    setDeleteError("");
    try {
      const response = await fetch(`/api/monsters/${monster.id}`, { method: "DELETE" });
      const body = await response.json();
      if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Não foi possível excluir o monstro.");
      setCatalog((current) => ({
        ...current,
        results: current.results.filter((item) => item.id !== monster.id),
        total: Math.max(0, current.total - 1),
      }));
      setRevision((current) => current + 1);
    } catch (requestError) {
      setDeleteError(requestError.message);
    } finally {
      setDeleting(false);
    }
  }

  const pageCount = Math.max(1, Math.ceil(catalog.total / pageSize));

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation activePage="monsters" />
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
        <form className="monster-create" onSubmit={createMonster}>
          <label>
            Nome em inglês
            <input maxLength="200" onChange={(event) => setNewMonster({ ...newMonster, name_en: event.target.value })} required value={newMonster.name_en} />
          </label>
          <label>
            Nome em português (opcional)
            <input maxLength="200" onChange={(event) => setNewMonster({ ...newMonster, name_pt: event.target.value })} value={newMonster.name_pt} />
          </label>
          <label className="monster-create-homebrew">
            <input checked={newMonster.homebrew} onChange={(event) => setNewMonster({ ...newMonster, homebrew: event.target.checked })} type="checkbox" />
            Homebrew
          </label>
          <button className="search-button" disabled={creating} type="submit">{creating ? "Adicionando..." : "Adicionar monstro"}</button>
        </form>
        {createError && <p className="catalog-message error-message" role="alert">{createError}</p>}
        {createSuccess && <p className="catalog-message type-success" role="status">{createSuccess}</p>}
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
            <select
              name="type"
              onChange={updateForm}
              value={form.type}
            >
              <option value="">Todos os tipos</option>
              {types.map((type) => <option key={type} value={type}>{type}</option>)}
            </select>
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
          <div className="monster-filter-checks">
            <label className="filter-incomplete">
              <input
                checked={Boolean(filters.incomplete_only)}
                onChange={toggleIncompleteOnly}
                type="checkbox"
              />
              Mostrar só incompletos
            </label>
            <label className="filter-incomplete">
              <input
                checked={Boolean(filters.homebrew_only)}
                onChange={toggleHomebrewOnly}
                type="checkbox"
              />
              Mostrar só homebrew
            </label>
          </div>
        </form>

        <div className="catalog-summary" aria-live="polite">
          <span>{loading ? "Buscando..." : `${catalog.total} criaturas encontradas`}</span>
          {incompleteError ? (
            <span className="error-message" role="alert">{incompleteError}</span>
          ) : (
            <span>
              {incompleteTotal === null ? "Contando incompletos..." : `Incompletos no bestiário: ${incompleteTotal}`}
            </span>
          )}
          <span>SRD 5.1 + índice bilíngue</span>
        </div>

        {error && <p className="catalog-message error-message">{error}</p>}
        {typeError && <p className="catalog-message error-message">{typeError}</p>}
        {deleteError && <p className="catalog-message error-message" role="alert">{deleteError}</p>}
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
                  <SortHeader field="name_en" label="Nome (EN)" onSort={sortBy} sort={sort} />
                  <SortHeader field="name_pt" label="Nome (PT)" onSort={sortBy} sort={sort} />
                  <th scope="col">Homebrew</th>
                  <SortHeader field="type" label="Tipo" onSort={sortBy} sort={sort} />
                  <SortHeader field="cr" label="ND" onSort={sortBy} sort={sort}>
                    <span className="nd-help" title={ndHelpText}>
                      ND <span aria-hidden="true">ⓘ</span>
                      <span className="nd-tooltip" role="tooltip">
                        <strong>1 monstro</strong> com ND igual ao nível do grupo costuma ser um desafio moderado para <strong>4 personagens</strong> descansados.
                        <br /><br />
                        O ND é uma referência: composição e tamanho do grupo, recursos, terreno e quantidade de monstros alteram a dificuldade. ND 1/2, 1/4 e 1/8 são abaixo de 1.
                      </span>
                    </span>
                  </SortHeader>
                  <SortHeader field="xp" label="XP" onSort={sortBy} sort={sort} />
                  <SortHeader field="page_en" label="Livro (EN)" onSort={sortBy} sort={sort} />
                  <SortHeader field="page_pt" label="Livro (PT)" onSort={sortBy} sort={sort} />
                  <th scope="col">Ações</th>
                </tr>
              </thead>
              <tbody>
                {catalog.results.map((monster) => (
                  <MonsterRow key={monster.id} monster={monster} onSave={saveMonster} onDelete={deleteMonster} deleting={deleting} types={types} />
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
