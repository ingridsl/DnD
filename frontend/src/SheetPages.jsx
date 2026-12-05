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
    `/api/monsters?page=${page}&page_size=100&sort_by=name_en`,
    { signal },
  );
  if (!response.ok) throw new Error();
  return response.json();
}

function NpcSheetForm() {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [savedName, setSavedName] = useState("");
  const [monsterGroups, setMonsterGroups] = useState([]);
  const [monsterId, setMonsterId] = useState("");
  const [catalogStatus, setCatalogStatus] = useState("loading");
  const nameInput = useRef(null);
  const xpInput = useRef(null);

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

  function importMonster(event) {
    const monster = monsterGroups.flatMap(([, monsters]) => monsters)
      .find(({ id }) => String(id) === event.target.value);
    setMonsterId(event.target.value);
    if (!monster) return;

    nameInput.current.value = monster.label;
    xpInput.current.value = monster.xp ?? "";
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
      setMonsterId("");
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
        <label className="npc-form-wide">
          Importar do Bestiário
          <select disabled={catalogStatus !== "ready"} value={monsterId} onChange={importMonster}>
            <option value="">
              {{
                loading: "Carregando monstros...",
                ready: "Selecione um monstro",
                empty: "Nenhum monstro disponível",
                error: "Não foi possível carregar o Bestiário",
              }[catalogStatus]}
            </option>
            {monsterGroups.map(([type, monsters]) => (
              <optgroup key={type} label={type || "Sem tipo"}>
                {monsters.map((monster) => (
                  <option key={monster.id} value={monster.id}>{monster.label}</option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>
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
          <input name="armor_class" type="number" min={0} max={999} />
        </label>
        <label>
          Pontos de vida (PV)
          <input name="hit_points" type="number" min={0} max={99999} />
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
