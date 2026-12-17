import { useEffect, useState } from "react";
import { SpellPicker } from "./NpcClassFields.jsx";

export function newManualSpellcasting() {
  return { spells: [], slots_maximum: Array(9).fill(0), slots_remaining: Array(9).fill(0) };
}

export default function NpcManualSpells({ value, onChange }) {
  const [catalog, setCatalog] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/spells", { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Não foi possível carregar o catálogo de magias.");
        return response.json();
      })
      .then((data) => {
        if (!controller.signal.aborted) {
          if (!Array.isArray(data.results) || data.results.some((spell) =>
            typeof spell.id !== "string" || !spell.id || typeof spell.name !== "string" ||
            !Number.isInteger(spell.level_number) || spell.level_number < 0 || spell.level_number > 9)) {
            throw new Error("Catálogo de magias inválido.");
          }
          setCatalog(data.results.map((spell) => ({ id: spell.id, name: spell.name, level: spell.level_number })));
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Não foi possível carregar o catálogo de magias.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  const options = [...catalog, ...value.spells.filter((spell) => !catalog.some((item) => item.id === spell.id))];

  function changeMaximum(index, raw) {
    const maximums = [...value.slots_maximum];
    const remaining = [...value.slots_remaining];
    const next = raw === "" ? "" : Number(raw);
    if (next !== "") {
      remaining[index] = remaining[index] === maximums[index] ? next : Math.min(remaining[index], next);
    }
    maximums[index] = next;
    onChange({ ...value, slots_maximum: maximums, slots_remaining: remaining });
  }

  function changeSpells(group, ids) {
    const inGroup = (spell) => (spell.level === 0) === (group === 0);
    const others = value.spells.filter((spell) => !inGroup(spell));
    const chosen = ids.map((id) => options.find((spell) => spell.id === id)).filter(Boolean);
    onChange({ ...value, spells: [...others, ...chosen] });
  }

  return (
    <>
      <section className="npc-form-wide npc-slots" aria-label="Espaços de magia manuais">
        <h3>Espaços de magia</h3>
        <p>Informe o máximo e quantos espaços ainda estão disponíveis em cada círculo.</p>
        {value.slots_maximum.map((maximum, index) => (
          <div className="npc-manual-slot-row" key={index}>
            <label>Máximo do {index + 1}º círculo
              <input type="number" min="0" max="99" step="1" required value={maximum}
                onChange={(event) => changeMaximum(index, event.target.value)} />
            </label>
            <label>Restantes do {index + 1}º círculo
              <input type="number" min="0" max={maximum === "" ? 0 : maximum} step="1" required
                value={value.slots_remaining[index]}
                onChange={(event) => {
                  const remaining = [...value.slots_remaining];
                  remaining[index] = event.target.value === "" ? "" : Number(event.target.value);
                  onChange({ ...value, slots_remaining: remaining });
                }} />
            </label>
          </div>
        ))}
      </section>
      {loading && <p className="npc-form-wide" role="status">Carregando magias...</p>}
      {error && <p className="npc-form-wide error-message" role="alert">{error} As magias já selecionadas foram mantidas.</p>}
      <SpellPicker title="Truques do NPC" spells={options.filter((spell) => spell.level === 0)}
        selected={value.spells.filter((spell) => spell.level === 0).map((spell) => spell.id)}
        onChange={(ids) => changeSpells(0, ids)} />
      <SpellPicker title="Magias do NPC" spells={options.filter((spell) => spell.level > 0)}
        selected={value.spells.filter((spell) => spell.level > 0).map((spell) => spell.id)}
        onChange={(ids) => changeSpells(1, ids)} />
    </>
  );
}
