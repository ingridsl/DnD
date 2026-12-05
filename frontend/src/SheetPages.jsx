import { useEffect, useRef, useState } from "react";
import Navigation from "./Navigation.jsx";

const sheetPages = {
  create: {
    title: "Criar ficha de NPC",
    description: "A criação de fichas de personagem será disponibilizada aqui em breve.",
  },
  currentGame: {
    title: "Fichas do jogo atual",
    description: "Aqui você poderá consultar e gerenciar as fichas da aventura atual.",
  },
};

async function loadBestiaryPage(page, signal) {
  const response = await fetch(
    `/api/monsters?page=${page}&page_size=100&sort_by=name_en&include_combat=true`,
    { signal },
  );
  if (!response.ok) throw new Error();
  return response.json();
}

function normalizeName(name) {
  return (name ?? "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

function MonsterPicker({ groups, status, selected, onSelect }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const button = useRef(null);
  const search = useRef(null);
  const term = normalizeName(query.trim());
  const matches = groups.map(([type, monsters]) => [
    type,
    monsters.filter(({ name_en, name_pt }) =>
      normalizeName(name_en).includes(term) || normalizeName(name_pt).includes(term),
    ),
  ]).filter(([, monsters]) => monsters.length);

  useEffect(() => {
    if (open) search.current?.focus();
  }, [open]);

  function close() {
    setOpen(false);
    button.current?.focus();
  }

  function choose(monster) {
    onSelect(monster);
    close();
  }

  const placeholder = {
    loading: "Carregando monstros...",
    ready: "Selecione um monstro",
    empty: "Nenhum monstro disponível",
    error: "Não foi possível carregar o Bestiário",
  }[status];

  return (
    <div
      className="npc-form-wide monster-picker"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) close();
      }}
    >
      <span id="monster-picker-label">Importar do Bestiário</span>
      <button
        aria-expanded={open}
        aria-controls={open ? "monster-picker-panel" : undefined}
        aria-labelledby="monster-picker-label monster-picker-value"
        disabled={status !== "ready"}
        onClick={() => {
          setQuery("");
          setOpen(!open);
        }}
        ref={button}
        type="button"
      >
        <span id="monster-picker-value">{selected?.label ?? placeholder}</span>
        <span aria-hidden="true">&#9662;</span>
      </button>
      {open && (
        <div className="monster-picker-panel" id="monster-picker-panel">
          <input
            aria-label="Buscar monstro pelo nome"
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter") return;
              event.preventDefault();
              if (matches.length) choose(matches[0][1][0]);
            }}
            placeholder="Nome em português ou inglês"
            ref={search}
            type="search"
            value={query}
          />
          <div className="monster-picker-results">
            {matches.length === 0 && <p role="status">Nenhum monstro encontrado.</p>}
            {matches.map(([type, monsters]) => (
              <section aria-label={type || "Sem tipo"} key={type}>
                <h3>{type || "Sem tipo"}</h3>
                {monsters.map((monster) => (
                  <button key={monster.id} onClick={() => choose(monster)} type="button">
                    {monster.label}
                  </button>
                ))}
              </section>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function NpcSheetForm() {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [savedName, setSavedName] = useState("");
  const [monsterGroups, setMonsterGroups] = useState([]);
  const [selectedMonster, setSelectedMonster] = useState(null);
  const [catalogStatus, setCatalogStatus] = useState("loading");
  const nameInput = useRef(null);
  const xpInput = useRef(null);
  const armorInput = useRef(null);
  const hpInput = useRef(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadMonsters() {
      try {
        const first = await loadBestiaryPage(1, controller.signal);
        const pageCount = Math.ceil(first.total / first.page_size);
        const rest = await Promise.all(Array.from(
          { length: Math.max(0, pageCount - 1) },
          (_, index) => loadBestiaryPage(index + 2, controller.signal),
        ));
        if (controller.signal.aborted) return;

        const groups = new Map();
        for (const monster of [first, ...rest].flatMap((page) => page.results)) {
          const type = monster.type?.trim() || "";
          if (!groups.has(type)) groups.set(type, []);
          groups.get(type).push({ ...monster, label: monster.name_pt || monster.name_en });
        }
        const compare = new Intl.Collator("pt-BR").compare;
        setMonsterGroups([...groups].sort(([a], [b]) => {
          if (!a) return 1;
          if (!b) return -1;
          return compare(a, b);
        }).map(([type, monsters]) => [
          type,
          monsters.sort((a, b) => compare(a.label, b.label)),
        ]));
        setCatalogStatus(groups.size ? "ready" : "empty");
      } catch {
        if (!controller.signal.aborted) setCatalogStatus("error");
      }
    }

    loadMonsters();
    return () => controller.abort();
  }, []);

  function importMonster(monster) {
    nameInput.current.value = monster.label;
    armorInput.current.value = monster.armor_class ?? "";
    hpInput.current.value = monster.hit_points ?? "";
    xpInput.current.value = monster.xp ?? "";
    setSelectedMonster(monster);
    setSavedName("");
  }

  async function saveSheet(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const name = data.get("name").trim();
    setError("");
    setSavedName("");

    if (!name) {
      setError("Informe o nome do NPC.");
      form.elements.namedItem("name").focus();
      return;
    }

    const optionalNumber = (field) => {
      const value = data.get(field);
      return value === "" ? null : Number(value);
    };

    setSaving(true);
    try {
      const response = await fetch("/api/npcs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          role: data.get("role"),
          location: data.get("location"),
          armor_class: optionalNumber("armor_class"),
          hit_points: optionalNumber("hit_points"),
          xp: optionalNumber("xp"),
          notes: data.get("notes"),
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === "string" ? result.detail : "Confira os dados e tente novamente.",
        );
      }
      form.reset();
      setSelectedMonster(null);
      setSavedName(result.name);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="npc-form" onSubmit={saveSheet}>
      <fieldset disabled={saving}>
        <MonsterPicker
          groups={monsterGroups}
          status={catalogStatus}
          selected={selectedMonster}
          onSelect={importMonster}
        />
        <label>
          Nome do NPC (obrigatório)
          <input ref={nameInput} name="name" maxLength={100} required />
        </label>
        <label>
          Ocupação ou papel
          <input name="role" maxLength={100} placeholder="Ex.: Guarda da vila" />
        </label>
        <label className="npc-form-wide">
          Local
          <input name="location" maxLength={100} placeholder="Ex.: Port?o norte" />
        </label>
        <label>
          Classe de armadura (CA)
          <input ref={armorInput} name="armor_class" type="number" min={0} max={999} />
        </label>
        <label>
          Pontos de vida (PV)
          <input ref={hpInput} name="hit_points" type="number" min={0} max={99999} />
        </label>
        <label className="npc-form-wide">
          Anotações
          <textarea name="notes" maxLength={2000} rows={4} placeholder="Personalidade, objetivos ou detalhes para lembrar em jogo" />
        </label>
        <label className="npc-form-wide">
          XP ao matar o NPC
          <input ref={xpInput} name="xp" type="number" min={0} max={2147483647} />
        </label>
        <button className="search-button" type="submit">
          {saving ? "Salvando?" : "Salvar ficha"}
        </button>
      </fieldset>
      {error && <p className="error-message" role="alert">{error}</p>}
      {savedName && <p role="status">Ficha de {savedName} salva.</p>}
    </form>
  );
}

export default function SheetPage({ mode, databaseStatus, statusText }) {
  const content = sheetPages[mode];

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> GERENCIAMENTO DE FICHA</p>
        <h1>{content.title}</h1>
        <p className="intro">{content.description}</p>
      </section>

      {mode === "create" && <NpcSheetForm />}

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
