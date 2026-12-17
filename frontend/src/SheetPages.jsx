import { useEffect, useRef, useState } from "react";
import Navigation from "./Navigation.jsx";
import NpcClassFields, { newClassSheet } from "./NpcClassFields.jsx";
import NpcManualSpells, { newManualSpellcasting } from "./NpcManualSpells.jsx";

const sheetPages = {
  create: {
    title: "Criar ficha de NPC",
    description: "Crie uma ficha ou carregue um NPC cadastrado para editá-lo.",
  },
  currentGame: {
    title: "Encontro",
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
      className="npc-row-1 npc-span-6 monster-picker"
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
  const [loadingSheet, setLoadingSheet] = useState(false);
  const [error, setError] = useState("");
  const [savedName, setSavedName] = useState("");
  const [npcs, setNpcs] = useState([]);
  const [npcListError, setNpcListError] = useState("");
  const [selectedNpc, setSelectedNpc] = useState("");
  const [baseType, setBaseType] = useState("custom");
  const [monsterId, setMonsterId] = useState(null);
  const [classSheet, setClassSheet] = useState(newClassSheet);
  const [manualSpellcasting, setManualSpellcasting] = useState(null);
  const [classReady, setClassReady] = useState(false);
  const [monsterGroups, setMonsterGroups] = useState([]);
  const [selectedMonster, setSelectedMonster] = useState(null);
  const [catalogStatus, setCatalogStatus] = useState("loading");
  const nameInput = useRef(null);
  const xpInput = useRef(null);
  const armorInput = useRef(null);
  const hpInput = useRef(null);
  const formRef = useRef(null);

  async function refreshNpcs(signal) {
    try {
      const response = await fetch("/api/npcs", { signal });
      if (!response.ok) throw new Error("Não foi possível carregar a lista de NPCs.");
      const data = await response.json();
      if (!signal?.aborted) {
        setNpcs(data.results);
        setNpcListError("");
      }
    } catch (requestError) {
      if (!signal?.aborted) setNpcListError(requestError.message);
    }
  }

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("id");
    if (id) loadSheet(id);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    refreshNpcs(controller.signal);
    return () => controller.abort();
  }, []);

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
    setMonsterId(monster.id);
    setSelectedMonster(monster);
    setSavedName("");
  }

  async function loadSheet(id) {
    setError("");
    setSavedName("");
    if (!id) {
      formRef.current.reset();
      setSelectedNpc("");
      setSelectedMonster(null);
      setBaseType("custom");
      setMonsterId(null);
      setClassSheet(newClassSheet());
      setManualSpellcasting(null);
      setClassReady(false);
      return;
    }
    setLoadingSheet(true);
    try {
      const response = await fetch(`/api/npcs/${id}`);
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Não foi possível carregar a ficha.");
      for (const field of ["name", "role", "location", "armor_class", "hit_points", "xp", "notes"]) {
        formRef.current.elements.namedItem(field).value = result[field] ?? "";
      }
      setSelectedMonster(null);
      setBaseType(result.base_type ?? "custom");
      setMonsterId(result.monster_id ?? null);
      setClassSheet(result.class_sheet ?? newClassSheet());
      setManualSpellcasting(result.manual_spellcasting ?? null);
      setClassReady(false);
      setSelectedNpc(id);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoadingSheet(false);
    }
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
    if (baseType === "monster" && monsterId == null) {
      setError("Selecione um monstro no bestiário.");
      return;
    }
    if (baseType === "class" && (!classSheet.character_class || !classReady)) {
      setError("Selecione uma classe e aguarde o carregamento da progressão.");
      return;
    }

    const optionalNumber = (field) => {
      const value = data.get(field);
      return value === "" ? null : Number(value);
    };

    setSaving(true);
    try {
      const response = await fetch(selectedNpc ? `/api/npcs/${selectedNpc}` : "/api/npcs", {
        method: selectedNpc ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          role: data.get("role"),
          location: data.get("location"),
          armor_class: optionalNumber("armor_class"),
          hit_points: optionalNumber("hit_points"),
          xp: optionalNumber("xp"),
          notes: data.get("notes"),
          base_type: baseType,
          monster_id: baseType === "monster" ? monsterId : null,
          class_sheet: baseType === "class" ? classSheet : null,
          manual_spellcasting: baseType === "monster" ? manualSpellcasting : null,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof result.detail === "string" ? result.detail : "Confira os dados e tente novamente.",
        );
      }
      if (!selectedNpc) {
        form.reset();
        setSelectedMonster(null);
        setBaseType("custom");
        setMonsterId(null);
        setClassSheet(newClassSheet());
        setManualSpellcasting(null);
        setClassReady(false);
      }
      setSavedName(result.name);
      await refreshNpcs();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="npc-form" onSubmit={saveSheet} ref={formRef}>
      <fieldset disabled={saving || loadingSheet}>
        <label className="npc-row-1 npc-span-3">
          Carregar ficha cadastrada
          <select value={selectedNpc} onChange={(event) => loadSheet(event.target.value)}>
            <option value="">Nova ficha</option>
            {npcs.map((npc) => <option key={npc.id} value={npc.id}>{npc.name} (#{npc.id})</option>)}
          </select>
        </label>
        <label className="npc-row-1 npc-span-3">
          Base da ficha
          <select value={baseType} onChange={(event) => {
            const next = event.target.value;
            if (next !== baseType && ((baseType === "class" && classSheet.character_class) ||
                (baseType === "monster" && manualSpellcasting)) &&
                !window.confirm("Trocar a base apagará os dados de classe e magia desta ficha. Continuar?")) return;
            setBaseType(next);
            setMonsterId(null);
            setSelectedMonster(null);
            setClassSheet(newClassSheet());
            setManualSpellcasting(null);
            setClassReady(false);
          }}>
            <option value="custom">Ficha manual</option>
            <option value="monster">Monstro do bestiário</option>
            <option value="class">Classe de personagem</option>
          </select>
        </label>
        {baseType === "custom" && <div className="npc-row-1 npc-span-6" aria-hidden="true" />}
        {npcListError && <p className="npc-form-wide error-message" role="alert">{npcListError}</p>}
        <label className="npc-row-2 npc-span-3">
          Nome do NPC (obrigatório)
          <input ref={nameInput} name="name" maxLength={100} required />
        </label>
        <label className="npc-row-2 npc-span-2">
          Ocupação ou papel
          <input name="role" maxLength={100} placeholder="Ex.: Guarda da vila" />
        </label>
        <label className="npc-row-2 npc-span-3">
          Local
          <input name="location" maxLength={100} placeholder="Ex.: Portão norte" />
        </label>
        <label className="npc-row-2 npc-span-1">
          CA
          <input ref={armorInput} name="armor_class" type="number" min={0} max={999} />
        </label>
        <label className="npc-row-2 npc-span-1">
          PV
          <input ref={hpInput} name="hit_points" type="number" min={0} max={99999} />
        </label>
        <label className="npc-row-2 npc-span-2">
          XP ao matar o NPC
          <input ref={xpInput} name="xp" type="number" min={0} max={2147483647} />
        </label>
        {baseType === "monster" && <MonsterPicker
          groups={monsterGroups}
          status={catalogStatus}
          selected={selectedMonster ?? monsterGroups.flatMap(([, monsters]) => monsters).find((monster) => monster.id === monsterId)}
          onSelect={importMonster}
        />}
        {baseType === "monster" && monsterId != null && !selectedMonster &&
          !monsterGroups.some(([, monsters]) => monsters.some((monster) => monster.id === monsterId)) &&
          <p className="npc-form-wide">Monstro associado: #{monsterId}</p>}
        {baseType === "monster" && (
          <label className="npc-manual-toggle npc-form-wide">
            <input type="checkbox" checked={manualSpellcasting !== null} onChange={(event) => {
              if (!event.target.checked && manualSpellcasting &&
                  (manualSpellcasting.spells.length > 0 || manualSpellcasting.slots_maximum.some((count) => count > 0)) &&
                  !window.confirm("Remover as magias e os espaços configurados para este NPC?")) return;
              setManualSpellcasting(event.target.checked ? newManualSpellcasting() : null);
            }} />
            Adicionar truques, magias e espaços de magia manualmente
          </label>
        )}
        {baseType === "monster" && manualSpellcasting && <NpcManualSpells value={manualSpellcasting} onChange={setManualSpellcasting} />}
        {baseType === "class" && <NpcClassFields sheet={classSheet} onChange={setClassSheet} onReady={setClassReady} />}
        <label className="npc-form-wide">
          Anotações
          <textarea name="notes" maxLength={2000} rows={4} placeholder="Personalidade, objetivos ou detalhes para lembrar em jogo" />
        </label>
        <button className="search-button" type="submit">
          {saving ? "Salvando..." : selectedNpc ? "Atualizar ficha" : "Salvar ficha"}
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
        <p className="eyebrow"><span /> SIMULAÇÃO DE ENCONTRO</p>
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
