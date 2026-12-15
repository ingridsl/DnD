import { useEffect, useRef, useState } from "react";
import { availableSpells, initialUsedSlots, manualSpellRules } from "./encounterSpells.js";

async function loadJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error("Não foi possível carregar os dados de magia.");
  return response.json();
}

export default function EncounterNpcSpells({ npcId, quantity, participant = "inimigo", usedSlots, onUsedSlotsChange, onClassLevel, onLoadingChange }) {
  const [data, setData] = useState(null);
  const [catalog, setCatalog] = useState(null);
  const [error, setError] = useState("");
  const [catalogError, setCatalogError] = useState(false);
  const [retry, setRetry] = useState(0);
  const [individual, setIndividual] = useState("1");
  const onClassLevelRef = useRef(onClassLevel);
  onClassLevelRef.current = onClassLevel;
  const slotsRef = useRef({ usedSlots, onUsedSlotsChange });
  slotsRef.current = { usedSlots, onUsedSlotsChange };
  const loadingRef = useRef(onLoadingChange);
  loadingRef.current = onLoadingChange;

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setCatalog(null);
    setError("");
    setCatalogError(false);
    loadingRef.current(true);
    async function load() {
      try {
        const npc = await loadJson(`/api/npcs/${npcId}`, controller.signal);
        if (!npc.class_sheet && !npc.manual_spellcasting) {
          if (!controller.signal.aborted) setData({ sheet: null });
          return;
        }
        const manual = Boolean(npc.manual_spellcasting);
        let sheet;
        let rules;
        if (manual) {
          ({ sheet, rules } = manualSpellRules(npc.manual_spellcasting));
        } else {
          sheet = npc.class_sheet;
          if (!controller.signal.aborted) onClassLevelRef.current?.(sheet.level);
          rules = await loadJson(
            `/api/classes/${sheet.character_class}/levels/${sheet.level}`,
            controller.signal,
          );
        }
        if (controller.signal.aborted) return;
        if (!slotsRef.current.usedSlots.default) {
          const maximums = Array.from({ length: 9 }, (_, i) => rules.spellcasting[`spell_slots_level_${i + 1}`] ?? 0);
          slotsRef.current.onUsedSlotsChange({
            ...slotsRef.current.usedSlots,
            default: initialUsedSlots(maximums, sheet.slots_remaining),
          });
        }
        setData({ sheet, rules, manual });
        if (manual) return;
        if (![...sheet.cantrips, ...sheet.known_spells, ...sheet.prepared_spells, ...sheet.arcanum].length) return;
        try {
          const spells = await loadJson("/api/spells", controller.signal);
          if (!controller.signal.aborted) setCatalog(spells.results);
        } catch {
          if (!controller.signal.aborted) setCatalogError(true);
        }
      } catch {
        if (!controller.signal.aborted) setError("Não foi possível carregar a ficha ou as magias deste NPC.");
      } finally {
        if (!controller.signal.aborted) loadingRef.current(false);
      }
    }
    load();
    return () => {
      controller.abort();
      loadingRef.current(false);
    };
  }, [npcId, retry]);

  if (error) return (
    <div>
      <p className="error-message" role="alert">{error}</p>
      <button type="button" className="cell-action cancel" onClick={() => setRetry((value) => value + 1)}>
        Tentar novamente
      </button>
    </div>
  );
  if (!data) return <p role="status">Carregando magias do NPC...</p>;
  if (!data.sheet) return <p>Esta ficha não possui magias cadastradas.</p>;

  const { sheet, rules, manual } = data;
  const spells = availableSpells(sheet, rules);
  const maximums = Array.from({ length: 9 }, (_, i) => rules.spellcasting[`spell_slots_level_${i + 1}`] ?? 0);
  const validQuantity = Number.isSafeInteger(Number(quantity)) && Number(quantity) > 0;
  const selected = Number(quantity) === 1 ? 1 : Number(individual);
  const validIndividual = validQuantity && Number.isSafeInteger(selected) && selected >= 1 && selected <= Number(quantity);
  const initialSlots = initialUsedSlots(maximums, sheet.slots_remaining);
  const individualSlots = initialSlots.map((slots, level) =>
    slots.map((initial, index) => usedSlots[selected]?.[level]?.[index] ?? usedSlots.default?.[level]?.[index] ?? initial),
  );

  function setSlot(level, index, checked) {
    const updated = individualSlots.map((slots) => [...slots]);
    updated[level][index] = checked;
    onUsedSlotsChange({ ...usedSlots, [selected]: updated }, true);
  }

  function spellList(items) {
    const rows = [];
    for (let index = 0; index < items.length; index += 3) rows.push(items.slice(index, index + 3));
    return (
      <table className="spell-table">
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((spell) => {
                const reference = catalog?.find((item) => item.name.toLowerCase() === spell.name.toLowerCase());
                const url = manual
                  ? `https://open5e.com/spells/srd_${encodeURIComponent(spell.id)}`
                  : reference?.url || `https://www.dnd5eapi.co/api/2014/spells/${encodeURIComponent(spell.id)}`;
                return (
                  <td key={spell.id}>
                    <a href={url} target="_blank" rel="noreferrer">{spell.name}</a>
                    {!manual && !reference && " (dados da D&D 5e API)"}
                    {sheet.arcanum.includes(spell.id) && " · arcano místico"}
                  </td>
                );
              })}
              {Array.from({ length: 3 - row.length }, (_, emptyIndex) => <td key={`empty-${emptyIndex}`} />)}
            </tr>
          ))}
        </tbody>
      </table>
    );
  }

  return (
    <div className="encounter-spells">
      <h3>Magias disponíveis</h3>
      {spells.length === 0 && <p>Nenhuma magia disponível cadastrada nesta ficha.</p>}
      {catalogError && <p className="error-message" role="alert">Não foi possível carregar os links do catálogo. Os links abrem os dados da D&amp;D 5e API.</p>}
      {!manual && spells.length > 0 && !catalog && !catalogError && <p role="status">Carregando links das magias...</p>}
      {spells.some((spell) => spell.level === 0) && (
        <section aria-label="Truques">
          <h3>Truques</h3>
          {spellList(spells.filter((spell) => spell.level === 0))}
        </section>
      )}
      {maximums.some(Boolean) && (
        <div>
          <h3>Espaços de magia{sheet.character_class === "warlock" ? " (Magia de Pacto)" : ""}</h3>
          <p>Espaços marcados como usados.</p>
          {validQuantity && Number(quantity) > 1 && (
            <label>Inimigo individual (1 a {quantity})
              <input type="number" min="1" max={quantity} step="1" value={individual}
                onChange={(event) => setIndividual(event.target.value)} />
            </label>
          )}
          {!validIndividual && <p>Informe uma quantidade e um inimigo individual válidos para marcar os espaços.</p>}
        </div>
      )}
      {maximums.map((maximum, level) => {
        const levelSpells = spells.filter((spell) => spell.level === level + 1);
        if (!maximum && !levelSpells.length) return null;
        return (
          <section aria-label={`${level + 1}º círculo`} key={level}>
            <h3>{level + 1}º círculo</h3>
            {maximum > 0 && validIndividual && (
              <div className="encounter-slot-row">
                <span>Espaços usados</span>
                {individualSlots[level].map((checked, index) => (
                  <input key={index} type="checkbox" checked={checked}
                    aria-label={`${level + 1}º círculo, espaço ${index + 1} usado, ${participant} ${selected}`}
                    onChange={(event) => setSlot(level, index, event.target.checked)} />
                ))}
              </div>
            )}
            {levelSpells.length > 0 && spellList(levelSpells)}
          </section>
        );
      })}
      {spells.some((spell) => spell.level == null) && (
        <section aria-label="Magias sem círculo identificado">
          <h3>Magias sem círculo identificado</h3>
          <p className="error-message">Estas magias não foram encontradas na lista atual da classe.</p>
          {spellList(spells.filter((spell) => spell.level == null))}
        </section>
      )}
    </div>
  );
}
