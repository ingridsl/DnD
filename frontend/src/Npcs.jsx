import { useEffect, useMemo, useState } from "react";
import Navigation from "./Navigation.jsx";

const pageSize = 50;
const collator = new Intl.Collator("pt-BR", { numeric: true });
const classLabels = {
  barbarian: "Bárbaro", bard: "Bardo", cleric: "Clérigo", druid: "Druida", fighter: "Guerreiro",
  monk: "Monge", paladin: "Paladino", ranger: "Patrulheiro", rogue: "Ladino",
  sorcerer: "Feiticeiro", warlock: "Bruxo", wizard: "Mago",
};
const emptyForm = {
  q: "", base: "", adventure: "", ac_min: "", ac_max: "", hp_min: "", hp_max: "", xp_min: "", xp_max: "",
};

const sideInfo = { ally: ["🛡", "Aventureiros"], enemy: ["⚔", "Inimigos"] };

function sideSymbols(sides) {
  return ["ally", "enemy"].filter((side) => sides.includes(side)).map((side) => sideInfo[side][0]).join(" ");
}

function sideTitle(sides) {
  return ["ally", "enemy"].filter((side) => sides.includes(side)).map((side) => sideInfo[side][1]).join(" e ");
}

function npcSides(npc) {
  return [...new Set(npc.adventures.flatMap((adventure) => adventure.sides))];
}

function baseText(npc) {
  if (npc.base_type === "monster") {
    return npc.monster_name ? `Monstro: ${npc.monster_name}` : `Monstro #${npc.monster_id ?? "?"}`;
  }
  if (npc.base_type === "class") {
    const name = classLabels[npc.character_class] ?? npc.character_class ?? "";
    return `Classe: ${name}${npc.class_level ? ` ${npc.class_level}` : ""}`.trim();
  }
  return "Ficha manual";
}

function inRange(value, min, max) {
  if (min === "" && max === "") return true;
  if (value == null) return false;
  return (min === "" || value >= Number(min)) && (max === "" || value <= Number(max));
}

function SortHeader({ field, label, sort, onSort }) {
  const isActive = sort.field === field;
  return (
    <th
      aria-sort={isActive ? (sort.direction === "asc" ? "ascending" : "descending") : undefined}
      scope="col"
    >
      <button className="sortable-header" onClick={() => onSort(field)} type="button">
        {label}
        <span aria-hidden="true">
          {isActive ? (sort.direction === "asc" ? "▲" : "▼") : "↕"}
        </span>
      </button>
    </th>
  );
}

function sortValue(npc, field) {
  if (field === "base") return baseText(npc);
  if (field === "adventures") return npc.adventures.length;
  return npc[field];
}

export default function NpcsPage({ databaseStatus, statusText }) {
  const [form, setForm] = useState(emptyForm);
  const [filters, setFilters] = useState(emptyForm);
  const [sort, setSort] = useState({ field: "name", direction: "asc" });
  const [page, setPage] = useState(1);
  const [npcs, setNpcs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/npc-catalog", { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Não foi possível carregar os NPCs do banco.");
        return response.json();
      })
      .then((data) => setNpcs(data.results))
      .catch((requestError) => {
        if (!controller.signal.aborted) setError(requestError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  const adventureOptions = useMemo(() => {
    const byId = new Map();
    npcs.forEach((npc) => npc.adventures.forEach((adventure) => byId.set(String(adventure.id), adventure.name)));
    return [...byId].sort((a, b) => collator.compare(a[1], b[1]));
  }, [npcs]);

  const filtered = useMemo(() => {
    const term = filters.q.trim().toLowerCase();
    const rows = npcs.filter((npc) =>
      npc.name.toLowerCase().includes(term) &&
      (!filters.base || npc.base_type === filters.base) &&
      (!filters.adventure || (filters.adventure === "none"
        ? npc.adventures.length === 0
        : npc.adventures.some((adventure) => String(adventure.id) === filters.adventure))) &&
      inRange(npc.armor_class, filters.ac_min, filters.ac_max) &&
      inRange(npc.hit_points, filters.hp_min, filters.hp_max) &&
      inRange(npc.xp, filters.xp_min, filters.xp_max));
    const direction = sort.direction === "asc" ? 1 : -1;
    return rows.sort((a, b) => {
      const left = sortValue(a, sort.field);
      const right = sortValue(b, sort.field);
      if (left == null || left === "") return right == null || right === "" ? 0 : 1;
      if (right == null || right === "") return -1;
      const result = typeof left === "number" && typeof right === "number"
        ? left - right : collator.compare(String(left), String(right));
      return result * direction || collator.compare(a.name, b.name) || a.id - b.id;
    });
  }, [npcs, filters, sort]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, pageCount);
  const visible = filtered.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  function updateForm(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  function submitSearch(event) {
    event.preventDefault();
    setPage(1);
    setFilters(form);
  }

  function sortBy(field) {
    setPage(1);
    setSort((current) => ({
      field,
      direction: current.field === field && current.direction === "asc" ? "desc" : "asc",
    }));
  }

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation activePage="npcs" />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> AVENTURA</p>
        <h1>NPCs</h1>
        <p className="intro">
          Encontre NPCs por nome, base, aventura, CA, PV ou experiência.
        </p>
      </section>

      <section className="monster-catalog" aria-label="Catálogo de NPCs">
        <form className="monster-filters" onSubmit={submitSearch}>
          <label className="filter-search">
            Nome do NPC
            <input name="q" onChange={updateForm} placeholder="Ex.: Guarda" value={form.q} />
          </label>
          <label>
            Base
            <select name="base" onChange={updateForm} value={form.base}>
              <option value="">Todas as bases</option>
              <option value="custom">Ficha manual</option>
              <option value="monster">Monstro</option>
              <option value="class">Classe</option>
            </select>
          </label>
          <label>
            Aventura
            <select name="adventure" onChange={updateForm} value={form.adventure}>
              <option value="">Todas as aventuras</option>
              <option value="none">Sem aventura</option>
              {adventureOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </label>
          <label>
            CA mínima
            <input min="0" name="ac_min" onChange={updateForm} type="number" value={form.ac_min} />
          </label>
          <label>
            CA máxima
            <input min="0" name="ac_max" onChange={updateForm} type="number" value={form.ac_max} />
          </label>
          <label>
            PV mínimo
            <input min="0" name="hp_min" onChange={updateForm} type="number" value={form.hp_min} />
          </label>
          <label>
            PV máximo
            <input min="0" name="hp_max" onChange={updateForm} type="number" value={form.hp_max} />
          </label>
          <label>
            XP mínimo
            <input min="0" name="xp_min" onChange={updateForm} type="number" value={form.xp_min} />
          </label>
          <label>
            XP máximo
            <input min="0" name="xp_max" onChange={updateForm} type="number" value={form.xp_max} />
          </label>
          <button className="search-button" type="submit">Buscar NPCs</button>
        </form>

        <div className="catalog-summary" aria-live="polite">
          <span>{loading ? "Buscando..." : `${filtered.length} NPCs encontrados`}</span>
          <a href="/fichas/criar">Criar NPC</a>
        </div>

        {error && <p className="catalog-message error-message" role="alert">{error}</p>}
        {!error && !loading && filtered.length === 0 && (
          <p className="catalog-message">Nenhum NPC encontrado.</p>
        )}

        {visible.length > 0 && (
          <div className="monster-table-wrap">
            <table className="monster-table">
              <thead>
                <tr>
                  <SortHeader field="name" label="Nome" onSort={sortBy} sort={sort} />
                  <SortHeader field="base" label="Base" onSort={sortBy} sort={sort} />
                  <SortHeader field="adventures" label="Aventuras" onSort={sortBy} sort={sort} />
                  <th scope="col">Lado</th>
                  <SortHeader field="armor_class" label="CA" onSort={sortBy} sort={sort} />
                  <SortHeader field="hit_points" label="PV" onSort={sortBy} sort={sort} />
                  <SortHeader field="xp" label="XP" onSort={sortBy} sort={sort} />
                  <th scope="col">Ações</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((npc) => (
                  <tr key={npc.id}>
                    <td>{npc.name}</td>
                    <td>{baseText(npc)}</td>
                    <td>
                      {npc.adventures.length === 0 ? "—" : (
                        <span className="nd-help" tabIndex={0}>
                          <strong>{npc.adventures.length}</strong>
                          <span className="nd-tooltip" role="tooltip">
                            {npc.adventures.map((adventure) => (
                              <span key={adventure.id}>{sideSymbols(adventure.sides)} {adventure.name}<br /></span>
                            ))}
                          </span>
                        </span>
                      )}
                    </td>
                    <td>
                      {npc.adventures.length === 0 ? "—" : (
                        <span title={sideTitle(npcSides(npc))} aria-label={sideTitle(npcSides(npc))}>
                          {sideSymbols(npcSides(npc))}
                        </span>
                      )}
                    </td>
                    <td>{npc.armor_class ?? "—"}</td>
                    <td>{npc.hit_points ?? "—"}</td>
                    <td>{npc.xp ?? "—"}</td>
                    <td><a href={`/fichas/criar?id=${npc.id}`}>Abrir ficha</a></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="catalog-pagination">
          <button disabled={currentPage <= 1 || loading} onClick={() => setPage(currentPage - 1)} type="button">
            Anterior
          </button>
          <span>Página {currentPage} de {pageCount}</span>
          <button disabled={currentPage >= pageCount || loading} onClick={() => setPage(currentPage + 1)} type="button">
            Próxima
          </button>
        </div>
      </section>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
