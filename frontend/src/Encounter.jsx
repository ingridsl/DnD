import { useEffect, useRef, useState } from "react";
import Navigation from "./Navigation.jsx";
import { calculateEncounter } from "./encounterCalculation.js";
import EncounterNpcSpells from "./EncounterNpcSpells.jsx";
import { synchronizeEnemyXp } from "./encounterCatalog.js";

const sourceUrl = "https://www.dndbeyond.com/sources/dnd/basic-rules-2014/building-combat-encounters";
const formatNumber = new Intl.NumberFormat("pt-BR").format;

const difficultyFaces = {
  "Abaixo de fácil": "M8 10h.01M16 10h.01M8.5 14h7c-.2 2.4-1.6 3.8-3.5 3.8s-3.3-1.4-3.5-3.8Z",
  "Fácil": "M8 10h.01M16 10h.01M8 14c1 2 3 3 4 3s3-1 4-3",
  "Médio": "M8 10h.01M16 10h.01M9 16h6",
  "Difícil": "M7 8l2 1M17 8l-2 1M8 11h.01M16 11h.01M8 17c1-2 3-3 4-3s3 1 4 3",
  "Mortal": "M7 8l2 1M17 8l-2 1M8 11h.01M16 11h.01M10 16a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
};

function DifficultyFace({ difficulty }) {
  return (
    <svg aria-hidden="true" className="encounter-face" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" />
      <path d={difficultyFaces[difficulty]} />
    </svg>
  );
}

async function loadJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error("Não foi possível carregar os dados. Confira a API e o banco.");
  return response.json();
}

async function loadMonsters(signal) {
  const first = await loadJson("/api/monsters?page=1&page_size=100&sort_by=name_en", signal);
  const pages = Math.ceil(first.total / first.page_size);
  const remaining = await Promise.all(Array.from(
    { length: Math.max(0, pages - 1) },
    (_, index) => loadJson(`/api/monsters?page=${index + 2}&page_size=100&sort_by=name_en`, signal),
  ));
  return [first, ...remaining].flatMap((page) => page.results);
}

function formatCr(cr) {
  if (cr == null) return "não informado";
  return { 0.125: "1/8", 0.25: "1/4", 0.5: "1/2" }[cr] ?? String(cr);
}

function MonsterReference({ monsterId, monsters, status }) {
  if (monsterId == null) return null;
  if (status === "loading") return <p role="status">Carregando monstro de origem...</p>;
  if (status === "error") return <p className="error-message" role="alert">Não foi possível carregar o monstro de origem.</p>;
  const monster = monsters.find((item) => item.id === monsterId);
  if (!monster) return <p>Monstro de origem #{monsterId} não está mais disponível no bestiário.</p>;
  return (
    <p>Monstro de origem: {monster.name_pt || monster.name_en} · ND {formatCr(monster.cr)} · Livro: PT {monster.page_pt ?? "não informado"} · EN {monster.page_en ?? "não informado"}</p>
  );
}

function EyeIcon({ open }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z" />
      <circle cx="12" cy="12" r="3" />
      {!open && <path d="M1 1l22 22" />}
    </svg>
  );
}

function SpellArrow({ name, open, panelId, onToggle }) {
  return (
    <button className="icon-round" type="button" aria-expanded={open} aria-controls={panelId}
      aria-label={`${open ? "Ocultar" : "Mostrar"} magias de ${name}`} title={`${open ? "Ocultar" : "Mostrar"} magias`}
      onClick={onToggle}>
      <span aria-hidden="true">{open ? "▲" : "▼"}</span>
    </button>
  );
}

function spellPanelId(cardKey) {
  return `spells-${String(cardKey).replace(/[^\w-]/g, "-")}`;
}

function CatalogPicker({ label, items, status, onAdd }) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState("");
  const normalize = (value) => value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const term = normalize(query.trim());
  const matches = items.filter((item) =>
    normalize(`${item.name_pt || ""} ${item.name_en || item.name || ""}`).includes(term),
  );
  const selection = matches.find((item) => String(item.id) === selected);

  return (
    <div className="encounter-picker">
      <label>
        Buscar {label.toLowerCase()}
        <input type="search" value={query} onChange={(event) => {
          setQuery(event.target.value);
          setSelected("");
        }} placeholder="Nome" />
      </label>
      <label>
        Selecionar {label.toLowerCase()}
        <select value={selected} onChange={(event) => setSelected(event.target.value)} disabled={status !== "ready"}>
          <option value="">
            {status === "loading" ? "Carregando..." : status === "error" ? "Catálogo indisponível" : "Selecione"}
          </option>
          {matches.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name_pt ? `${item.name_pt} (${item.name_en})` : item.name_en || item.name}
              {item.xp == null ? " — XP não informado" : ` — ${formatNumber(item.xp)} XP`}
            </option>
          ))}
        </select>
      </label>
      <button className="search-button" type="button" disabled={!selection} onClick={() => {
        onAdd(selection);
        setSelected("");
      }}>
        Adicionar {label.toLowerCase()}
      </button>
      {status === "ready" && items.length === 0 && <p>Nenhum {label.toLowerCase()} cadastrado.</p>}
      {status === "ready" && items.length > 0 && matches.length === 0 && <p>Nenhum resultado para a busca.</p>}
    </div>
  );
}

export default function EncounterPage({ databaseStatus, statusText }) {
  const initialParams = useRef(new URLSearchParams(window.location.search));
  const initialEncounterId = initialParams.current.get("encounter_id");
  const initialAdventureId = initialParams.current.get("adventure_id");
  const [playerCount, setPlayerCount] = useState("4");
  const [playerLevel, setPlayerLevel] = useState("1");
  const [monsters, setMonsters] = useState([]);
  const [npcs, setNpcs] = useState([]);
  const [monsterStatus, setMonsterStatus] = useState("loading");
  const [npcStatus, setNpcStatus] = useState("loading");
  const [enemies, setEnemies] = useState([]);
  const [allies, setAllies] = useState([]);
  const [encounters, setEncounters] = useState([]);
  const [encounterId, setEncounterId] = useState("");
  const [encounterName, setEncounterName] = useState("");
  const [adventures, setAdventures] = useState([]);
  const [adventureId, setAdventureId] = useState("");
  const [savedAdventureId, setSavedAdventureId] = useState("");
  const [adventureListError, setAdventureListError] = useState("");
  const [adventuresLoading, setAdventuresLoading] = useState(true);
  const [initialEncounterLoading, setInitialEncounterLoading] = useState(Boolean(initialEncounterId));
  const [encounterError, setEncounterError] = useState("");
  const [listError, setListError] = useState("");
  const [saveMessage, setSaveMessage] = useState("");
  const [savedSnapshot, setSavedSnapshot] = useState("");
  const [busy, setBusy] = useState(false);
  const [generation, setGeneration] = useState(0);
  const [loadingNpcs, setLoadingNpcs] = useState({});
  const [openSpells, setOpenSpells] = useState({});
  function toggleSpells(cardKey) {
    setOpenSpells((current) => ({ ...current, [cardKey]: !current[cardKey] }));
  }
  const [summaryExpanded, setSummaryExpanded] = useState(true);
  const [autoSaveTick, setAutoSaveTick] = useState(0);
  const saveQueue = useRef(Promise.resolve());
  const nextKey = useRef(0);

  useEffect(() => {
    if (autoSaveTick === 0 || !encounterId) return;
    const payloadData = {
      name: encounterName.trim(),
      data: { playerCount, playerLevel, allies, enemies },
    };
    const payload = JSON.stringify(payloadData);
    saveQueue.current = saveQueue.current.then(async () => {
      const response = await fetch(`/api/encounters/${encounterId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: payload,
      });
      if (!response.ok) throw new Error("Não foi possível salvar o uso das magias.");
      setSavedSnapshot(JSON.stringify({
        ...payloadData, adventure_id: savedAdventureId ? Number(savedAdventureId) : null,
      }));
    }).catch((error) => setEncounterError(error.message));
    // Dispara somente quando um espaço de magia é marcado pelo usuário.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoSaveTick]);

  useEffect(() => {
    const controller = new AbortController();
    const monstersRequest = loadMonsters(controller.signal);
    const npcsRequest = loadJson("/api/npcs", controller.signal);
    monstersRequest
      .then((items) => { if (!controller.signal.aborted) { setMonsters(items); setMonsterStatus("ready"); } })
      .catch(() => { if (!controller.signal.aborted) setMonsterStatus("error"); });
    npcsRequest
      .then((data) => { if (!controller.signal.aborted) { setNpcs(data.results); setNpcStatus("ready"); } })
      .catch(() => { if (!controller.signal.aborted) setNpcStatus("error"); });
    loadJson("/api/encounters", controller.signal)
      .then((data) => { if (!controller.signal.aborted) setEncounters(data.results); })
      .catch(() => { if (!controller.signal.aborted) setListError("Não foi possível carregar a lista de encontros."); });
    loadJson("/api/adventures", controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setAdventures(data.results);
        if (initialAdventureId && !initialEncounterId) {
          if (data.results.some((item) => String(item.id) === initialAdventureId)) {
            setAdventureId(initialAdventureId);
          } else {
            setEncounterError("A aventura solicitada não foi encontrada. Selecione outra aventura.");
          }
        }
      })
      .catch(() => { if (!controller.signal.aborted) setAdventureListError("Não foi possível carregar as aventuras."); })
      .finally(() => { if (!controller.signal.aborted) setAdventuresLoading(false); });
    if (initialEncounterId) {
      if (!/^[1-9]\d*$/.test(initialEncounterId)) {
        setEncounterError("Identificador de encontro inválido.");
        setInitialEncounterLoading(false);
      } else {
        Promise.all([
          loadJson(`/api/encounters/${initialEncounterId}`, controller.signal),
          monstersRequest,
          npcsRequest,
        ])
          .then(([saved, currentMonsters, currentNpcs]) => {
            if (!controller.signal.aborted) applyEncounter(saved, currentMonsters, currentNpcs.results);
          })
          .catch(() => { if (!controller.signal.aborted) setEncounterError("Não foi possível carregar o encontro solicitado."); })
          .finally(() => { if (!controller.signal.aborted) setInitialEncounterLoading(false); });
      }
    }
    return () => controller.abort();
  }, []);

  function addEnemy(item, kind) {
    const key = nextKey.current++;
    setEnemies((current) => [...current, {
      key,
      name: item.name_pt || item.name_en || item.name,
      kind,
      id: item.id,
      pageEn: item.page_en,
      pagePt: item.page_pt,
      xp: item.xp == null ? "" : String(item.xp),
      quantity: "1",
      countForMultiplier: true,
      usedSlots: {},
    }]);
  }

  function updateEnemy(key, field, value, persist = false) {
    setEnemies((current) => current.map((enemy) => enemy.key === key ? { ...enemy, [field]: value } : enemy));
    if (persist) setAutoSaveTick((value) => value + 1);
  }

  function addAlly(item) {
    const key = nextKey.current++;
    setAllies((current) => [...current, {
      key,
      id: item.id,
      name: item.name,
      level: "",
      autoFillLevel: true,
      usedSlots: {},
    }]);
  }

  function updateAlly(key, field, value, persist = false) {
    setAllies((current) => current.map((ally) => ally.key === key ? { ...ally, [field]: value } : ally));
    if (persist) setAutoSaveTick((value) => value + 1);
  }

  function setNpcLoading(key, loading) {
    setLoadingNpcs((current) => {
      const next = { ...current };
      if (loading) next[key] = true;
      else delete next[key];
      return next;
    });
  }

  function applyEncounter(saved, currentMonsters, currentNpcs) {
    setEncounterId(String(saved.id));
    setEncounterName(saved.name);
    setAdventureId(saved.adventure_id == null ? "" : String(saved.adventure_id));
    setSavedAdventureId(saved.adventure_id == null ? "" : String(saved.adventure_id));
    setPlayerCount(saved.data.playerCount);
    setPlayerLevel(saved.data.playerLevel);
    setAllies(saved.data.allies);
    setEnemies(synchronizeEnemyXp(saved.data.enemies, currentMonsters, currentNpcs));
    nextKey.current = Math.max(-1, ...saved.data.allies.map((ally) => ally.key),
      ...saved.data.enemies.map((enemy) => enemy.key)) + 1;
    setGeneration((value) => value + 1);
  }

  async function selectEncounter(id) {
    if ((encounterName || adventureId || allies.length || enemies.length || playerCount !== "4" || playerLevel !== "1") &&
      !window.confirm("As alterações não salvas serão perdidas. Continuar?")) return;
    setEncounterError("");
    setSaveMessage("");
    if (!id) {
      setEncounterId("");
      setEncounterName("");
      setAdventureId("");
      setSavedAdventureId("");
      setPlayerCount("4");
      setPlayerLevel("1");
      setAllies([]);
      setEnemies([]);
      nextKey.current = 0;
      setGeneration((value) => value + 1);
      return;
    }
    setBusy(true);
    try {
      const [saved, currentMonsters, currentNpcs] = await Promise.all([
        loadJson(`/api/encounters/${id}`),
        loadMonsters(),
        loadJson("/api/npcs"),
      ]);
      setMonsters(currentMonsters);
      setNpcs(currentNpcs.results);
      setMonsterStatus("ready");
      setNpcStatus("ready");
      applyEncounter(saved, currentMonsters, currentNpcs.results);
    } catch (error) {
      setEncounterError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveEncounter(event) {
    event.preventDefault();
    setEncounterError("");
    setSaveMessage("");
    if (!encounterName.trim()) {
      setEncounterError("Informe um nome para o encontro.");
      return;
    }
    setBusy(true);
    try {
      const payload = JSON.stringify({
        name: encounterName.trim(),
        data: { playerCount, playerLevel, allies, enemies },
        adventure_id: adventureId ? Number(adventureId) : null,
      });
      const response = await fetch(encounterId ? `/api/encounters/${encounterId}` : "/api/encounters", {
        method: encounterId ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
      });
      if (!response.ok) {
        const body = await response.json();
        throw new Error(typeof body.detail === "string" ? body.detail : "Não foi possível salvar o encontro. Confira os dados.");
      }
      const saved = await response.json();
      setEncounterId(String(saved.id));
      setEncounterName(saved.name);
      setSavedAdventureId(saved.adventure_id == null ? "" : String(saved.adventure_id));
      setEncounters((current) => [...current.filter((item) => item.id !== saved.id), saved]
        .sort((a, b) => a.name.localeCompare(b.name, "pt-BR")));
      setSavedSnapshot(payload);
      setSaveMessage("Encontro salvo.");
    } catch (error) {
      setEncounterError(error.message);
    } finally {
      setBusy(false);
    }
  }

  const parseNumber = (value) => value === "" ? NaN : Number(value);
  const players = { quantity: parseNumber(playerCount), level: parseNumber(playerLevel) };
  const allyLevels = allies.map((ally) => parseNumber(ally.level));
  const enemyValues = enemies.map((enemy) => ({
    xp: enemy.xp === "" ? NaN : Number(enemy.xp),
    quantity: enemy.quantity === "" ? NaN : Number(enemy.quantity),
    countForMultiplier: enemy.countForMultiplier,
  }));
  let result;
  let validationError = "";
  try {
    result = calculateEncounter(players, allyLevels, enemyValues);
  } catch (error) {
    validationError = error.message;
  }
  const difficultyNames = ["Fácil", "Médio", "Difícil", "Mortal"];
  const currentSnapshot = JSON.stringify({
    name: encounterName.trim(),
    data: { playerCount, playerLevel, allies, enemies },
    adventure_id: adventureId ? Number(adventureId) : null,
  });

  if (initialEncounterLoading) {
    return <main className="page-shell"><p role="status">Carregando encontro...</p></main>;
  }

  return (
    <main className={`page-shell monsters-shell${enemies.length ? " encounter-with-summary" : ""}`}>
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation activePage="encounter" />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />{statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> SIMULAÇÃO DE ENCONTRO</p>
        <h1>Encontro</h1>
        <p className="intro">Avalie o combate com as regras de D&amp;D 5e de 2014.</p>
      </section>

      <div className="encounter-layout">
        <section className="encounter-panel">
          <h2>Encontros salvos</h2>
          <label>Carregar encontro
            <select value={encounterId} disabled={busy || monsterStatus === "loading" || npcStatus === "loading"} onChange={(event) => selectEncounter(event.target.value)}>
              <option value="">Novo encontro</option>
              {encounters.filter((encounter) => !adventures.some((adventure) => adventure.id === encounter.adventure_id)).map((encounter) => (
                <option key={encounter.id} value={encounter.id}>{encounter.name}</option>
              ))}
              {adventures.map((adventure) => {
                const grouped = encounters.filter((encounter) => encounter.adventure_id === adventure.id);
                return grouped.length > 0 && (
                  <optgroup key={adventure.id} label={adventure.name}>
                    {grouped.map((encounter) => <option key={encounter.id} value={encounter.id}>{encounter.name}</option>)}
                  </optgroup>
                );
              })}
            </select>
          </label>
          {listError && <p className="error-message" role="alert">{listError}</p>}
          {adventureListError && <p className="error-message" role="alert">{adventureListError}</p>}
          <form onSubmit={saveEncounter}>
            <label>Nome do encontro
              <input maxLength="100" value={encounterName} onChange={(event) => setEncounterName(event.target.value)} />
            </label>
            <label>Aventura do encontro
              <select value={adventureId} disabled={adventuresLoading || !!adventureListError} onChange={(event) => setAdventureId(event.target.value)}>
                <option value="">Sem aventura</option>
                {adventureId && !adventures.some((adventure) => String(adventure.id) === adventureId) && (
                  <option value={adventureId}>Aventura indisponível</option>
                )}
                {adventures.map((adventure) => <option key={adventure.id} value={adventure.id}>{adventure.name}</option>)}
              </select>
            </label>
            <p><a href="/aventuras">Criar ou editar aventuras</a></p>
            <div className="encounter-save-actions">
              <button type="submit" className="search-button" disabled={busy || adventuresLoading || (!!initialAdventureId && !initialEncounterId && !!adventureListError) || Object.keys(loadingNpcs).length > 0}>Salvar encontro</button>
              <button type="button" className="cell-action cancel" disabled={busy}
                onClick={() => selectEncounter("")}>Novo encontro</button>
            </div>
          </form>
          {Object.keys(loadingNpcs).length > 0 && <p role="status">Carregando fichas dos NPCs antes de salvar...</p>}
          {encounterError && <p className="error-message" role="alert">{encounterError}</p>}
          {saveMessage && currentSnapshot === savedSnapshot && <p role="status">{saveMessage}</p>}
        </section>

        <section className="encounter-panel">
          <h2>Aventureiros</h2>
          <p>Informe a quantidade de jogadores e o nível compartilhado dos personagens.</p>
          <div className="encounter-row">
            <label>Quantidade de jogadores
              <input type="number" min="1" step="1" value={playerCount}
                onChange={(event) => setPlayerCount(event.target.value)} />
            </label>
            <label>Nível dos jogadores
              <input type="number" min="1" max="20" step="1" value={playerLevel}
                onChange={(event) => setPlayerLevel(event.target.value)} />
            </label>
          </div>
        </section>

        <section className="encounter-panel">
          <h2>Monstros</h2>
          <CatalogPicker label="Monstro" items={monsters} status={monsterStatus} onAdd={(item) => addEnemy(item, "Monstro")} />
          {monsterStatus === "error" && <p className="error-message" role="alert">Não foi possível carregar o bestiário.</p>}
        </section>

        <section className="encounter-panel">
          <h2>NPCs</h2>
          <p>Escolha o lado e selecione um NPC cadastrado em <a href="/fichas/criar">Criar NPC</a>.</p>
          <NpcPicker items={npcs} status={npcStatus} onAddAlly={addAlly} onAddEnemy={(item) => addEnemy(item, "NPC")} />
          {npcStatus === "error" && <p className="error-message" role="alert">Não foi possível carregar os NPCs.</p>}
          {allies.length > 0 && <h3>Aliados</h3>}
          {allies.map((ally) => {
            const cardKey = `${generation}-${ally.key}`;
            const panelId = spellPanelId(cardKey);
            const npc = npcs.find((item) => item.id === ally.id);
            return (
              <div className="encounter-enemy" key={cardKey}>
                <div className="encounter-row">
                  <SpellArrow name={ally.name} open={!!openSpells[cardKey]} panelId={panelId} onToggle={() => toggleSpells(cardKey)} />
                  <strong>{ally.name}</strong>
                  <label>Nível equivalente (1 a 20)
                    <input type="number" min="1" max="20" step="1" value={ally.level}
                      onChange={(event) => setAllies((current) => current.map((item) =>
                        item.key === ally.key ? { ...item, level: event.target.value, autoFillLevel: false } : item))}
                    />
                  </label>
                  <button className="icon-round" type="button" aria-label={`Remover aliado ${ally.name}`}
                    onClick={() => setAllies((current) => current.filter((item) => item.key !== ally.key))}><span aria-hidden="true">×</span></button>
                </div>
                {npcStatus === "ready" && !npc && <p>Cadastro deste NPC não está mais disponível.</p>}
                <MonsterReference monsterId={npc?.monster_id} monsters={monsters} status={monsterStatus} />
                <div id={panelId} hidden={!openSpells[cardKey]}>
                  <EncounterNpcSpells npcId={ally.id} quantity="1" participant="aliado"
                    usedSlots={ally.usedSlots} onUsedSlotsChange={(slots, persist) => updateAlly(ally.key, "usedSlots", slots, persist)}
                    onLoadingChange={(loading) => setNpcLoading(cardKey, loading)}
                    onClassLevel={(level) => setAllies((current) => current.map((item) =>
                      item.key === ally.key && item.autoFillLevel
                        ? { ...item, level: String(level), autoFillLevel: false } : item))}
                  />
                </div>
              </div>
            );
          })}
          {allies.length > 0 && <p>O nível equivalente é uma estimativa definida pelo mestre.</p>}
        </section>

        <section className="encounter-panel encounter-enemies-panel">
          <h2>Inimigos</h2>
          <p>O XP pode ser ajustado nesta simulação. Ao carregar o encontro, ele volta ao valor atual do cadastro.</p>
          {!enemies.length && <p>Adicione monstros ou NPCs inimigos.</p>}
          <div className="encounter-enemies">
          {enemies.map((enemy) => {
            const cardKey = `${generation}-${enemy.key}`;
            const panelId = spellPanelId(cardKey);
            const monster = enemy.kind === "Monstro" ? monsters.find((item) => item.id === enemy.id) : null;
            const npc = enemy.kind === "NPC" ? npcs.find((item) => item.id === enemy.id) : null;
            return (
              <div className="encounter-enemy" key={cardKey}>
                <div className="encounter-row">
                  {enemy.kind === "NPC" && (
                    <SpellArrow name={enemy.name} open={!!openSpells[cardKey]} panelId={panelId} onToggle={() => toggleSpells(cardKey)} />
                  )}
                  <strong>{enemy.name} <small>({enemy.kind})</small></strong>
                  <label className="encounter-compact">Quantidade
                    <input type="number" min="1" step="1" value={enemy.quantity}
                      onChange={(event) => updateEnemy(enemy.key, "quantity", event.target.value)} />
                  </label>
                  <label className="encounter-compact">XP por inimigo
                    <input type="number" min="0" step="1" value={enemy.xp}
                      onChange={(event) => updateEnemy(enemy.key, "xp", event.target.value)} />
                  </label>
                  <button className="icon-round" type="button" aria-label={`Remover inimigo ${enemy.name}`}
                    onClick={() => setEnemies((current) => current.filter((item) => item.key !== enemy.key))}><span aria-hidden="true">×</span></button>
                </div>
                {enemy.kind === "Monstro" && (
                  monster ? (
                    <p>ND {formatCr(monster.cr)} · Livro: PT {monster.page_pt ?? "não informado"} · EN {monster.page_en ?? "não informado"}</p>
                  ) : (
                    <p>{monsterStatus === "ready" ? "Monstro indisponível no bestiário. " : ""}Livro: PT {enemy.pagePt ?? "não informado"} · EN {enemy.pageEn ?? "não informado"}</p>
                  )
                )}
                {enemy.kind === "NPC" && npcStatus === "ready" && !npc && <p>Cadastro deste NPC não está mais disponível.</p>}
                {enemy.kind === "NPC" && <MonsterReference monsterId={npc?.monster_id} monsters={monsters} status={monsterStatus} />}
                <label className="encounter-checkbox">
                  <input type="checkbox" checked={enemy.countForMultiplier}
                    onChange={(event) => updateEnemy(enemy.key, "countForMultiplier", event.target.checked)} />
                  Contar para o multiplicador de inimigos
                </label>
                {enemy.kind === "NPC" && (
                  <div id={panelId} hidden={!openSpells[cardKey]}>
                    <EncounterNpcSpells npcId={enemy.id} quantity={enemy.quantity}
                      usedSlots={enemy.usedSlots} onUsedSlotsChange={(slots, persist) => updateEnemy(enemy.key, "usedSlots", slots, persist)}
                      onLoadingChange={(loading) => setNpcLoading(cardKey, loading)} />
                  </div>
                )}
              </div>
            );
          })}
          </div>
          {enemies.length > 0 && <p>O mestre pode desmarcar inimigos muito mais fracos que não contribuam significativamente para a dificuldade. Seu XP permanece no total.</p>}
        </section>

      </div>

      <section className="encounter-panel encounter-result encounter-result-full" id="resultado-encontro" aria-live="polite">
          <h2>Resultado</h2>
          {validationError && <p className="error-message">{validationError}</p>}
          {!validationError && !enemies.length && <p>Adicione ao menos um inimigo para avaliar o encontro.</p>}
          {!validationError && enemies.length > 0 && (
            <>
              <p className="encounter-difficulty" data-difficulty={result.difficulty}>
                <DifficultyFace difficulty={result.difficulty} />
                {result.difficulty}
              </p>
              <p>XP dos inimigos: <strong>{formatNumber(result.totalXp)}</strong> · {result.count} para o multiplicador · × {result.multiplier} · XP ajustado: <strong>{formatNumber(result.adjustedXp)}</strong></p>
              <p>Limiares do grupo: {difficultyNames.map((name, index) => `${name} ${formatNumber(result.thresholds[index])}`).join(" · ")} XP</p>
              <p>O XP ajustado serve apenas para estimar a dificuldade; o XP concedido é o total sem multiplicador. Terreno, recursos e estratégia podem mudar o resultado.</p>
            </>
          )}
        </section>

      {enemies.length > 0 && (
        <aside className={`encounter-floating${summaryExpanded ? " encounter-panel" : " encounter-floating-collapsed"}`} aria-label="Resumo fixo do encontro">
          {summaryExpanded ? (
            <>
              <div className="encounter-floating-header">
                <a href="#resultado-encontro">Resultado</a>
                <button className="icon-round" type="button" aria-label="Ocultar resultado" title="Ocultar resultado"
                  onClick={() => setSummaryExpanded(false)}>
                  <EyeIcon open />
                </button>
              </div>
              {validationError ? (
                <p className="error-message">Preencha os dados para calcular.</p>
              ) : (
                <>
                  <p className="encounter-difficulty" data-difficulty={result.difficulty}>
                    <DifficultyFace difficulty={result.difficulty} />
                    {result.difficulty}
                  </p>
                </>
              )}
            </>
          ) : (
            <button className="icon-round" type="button" aria-label="Mostrar resultado" title="Mostrar resultado"
              onClick={() => setSummaryExpanded(true)}>
              <EyeIcon open={false} />
            </button>
          )}
        </aside>
      )}

      <p className="source-note">
        Estimativa baseada nas <a href={sourceUrl} target="_blank" rel="noreferrer">regras oficiais de encontros de 2014</a>. Os níveis equivalentes de NPCs aliados são escolhidos pelo mestre.
      </p>
      <footer><span>FEITO PARA QUEM CONDUZ A AVENTURA</span><span>DnD · MESA DO MESTRE</span></footer>
    </main>
  );
}

function NpcPicker({ items, status, onAddAlly, onAddEnemy }) {
  const [side, setSide] = useState("ally");
  return (
    <>
      <label className="encounter-side">Lado do NPC
        <select value={side} onChange={(event) => setSide(event.target.value)}>
          <option value="ally">Aventureiros</option>
          <option value="enemy">Inimigos</option>
        </select>
      </label>
      <CatalogPicker label="NPC" items={items} status={status}
        onAdd={(item) => side === "ally" ? onAddAlly(item) : onAddEnemy(item)} />
    </>
  );
}
