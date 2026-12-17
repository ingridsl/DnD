import { useEffect, useState } from "react";

const classes = [
  ["barbarian", "Barbarian (Bárbaro)"], ["bard", "Bard (Bardo)"],
  ["cleric", "Cleric (Clérigo)"], ["druid", "Druid (Druida)"],
  ["fighter", "Fighter (Guerreiro)"], ["monk", "Monk (Monge)"],
  ["paladin", "Paladin (Paladino)"], ["ranger", "Ranger (Patrulheiro)"],
  ["rogue", "Rogue (Ladino)"], ["sorcerer", "Sorcerer (Feiticeiro)"],
  ["warlock", "Warlock (Bruxo)"], ["wizard", "Wizard (Mago)"],
];
const abilities = { cleric: "Sabedoria", druid: "Sabedoria", paladin: "Carisma", wizard: "Inteligência" };
const knownClasses = new Set(["bard", "ranger", "sorcerer", "warlock"]);

export function newClassSheet(characterClass = "", level = 1) {
  return {
    character_class: characterClass, level, race: "", ability_score: 10, cantrips: [],
    known_spells: [], spellbook: [], prepared_spells: [], arcanum: [], slots_remaining: [],
  };
}

export function SpellPicker({ title, spells, selected, onChange, limit, bardSecrets = false }) {
  const [query, setQuery] = useState("");
  const missing = selected.filter((id) => !spells.some((spell) => spell.id === id))
    .map((id) => ({ id, name: `${id} (indisponível no catálogo)`, level: null, class_spell: true }));
  const matches = [...missing, ...spells].filter((spell) => spell.name.toLowerCase().includes(query.toLowerCase().trim()));
  return (
    <section className="npc-spells npc-form-wide" aria-label={title}>
      <h3>{title} ({selected.length}{limit == null ? "" : ` / ${limit}`})</h3>
      <label>
        Buscar em {title.toLowerCase()}
        <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
      </label>
      <div className="npc-spell-list">
        {matches.length === 0 && <p>Nenhuma magia encontrada.</p>}
        {matches.map((spell) => {
          const checked = selected.includes(spell.id);
          return (
            <label key={spell.id}>
              <input
                type="checkbox" checked={checked}
                disabled={!checked && limit != null && selected.length >= limit}
                onChange={() => onChange(checked
                  ? selected.filter((id) => id !== spell.id)
                  : [...selected, spell.id])}
              />
              <span>{spell.name}{spell.level != null && ` — ${spell.level === 0 ? "truque" : `${spell.level}º círculo`}`}
                {bardSecrets && (!spell.class_spell || spell.level === 0) && " · segredo mágico"}
              </span>
            </label>
          );
        })}
      </div>
    </section>
  );
}

export default function NpcClassFields({ sheet, onChange, onReady }) {
  const [rules, setRules] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setRules(null);
    setError("");
    setLoading(false);
    onReady(false);
    if (!sheet.character_class) return () => controller.abort();
    setLoading(true);
    fetch(`/api/classes/${sheet.character_class}/levels/${sheet.level}`, { signal: controller.signal })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Não foi possível carregar a classe.");
        return data;
      })
      .then((data) => {
        if (!controller.signal.aborted) {
          setRules(data);
          onReady(true);
        }
      })
      .catch((requestError) => {
        if (!controller.signal.aborted) setError(requestError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [sheet.character_class, sheet.level, onReady]);

  function changeProgression(characterClass, level) {
    const hasChoices = sheet.cantrips.length || sheet.known_spells.length || sheet.spellbook.length ||
      sheet.prepared_spells.length || sheet.arcanum.length || sheet.slots_remaining.length;
    if (hasChoices && !window.confirm("Trocar a classe ou o nível apagará as escolhas de magia e espaços desta ficha. Continuar?")) return;
    onChange({
      ...newClassSheet(characterClass, level),
      race: sheet.race ?? "",
      ability_score: sheet.character_class === characterClass ? sheet.ability_score : 10,
    });
  }

  function update(field, value) {
    onChange({ ...sheet, [field]: value });
  }

  const casting = rules?.spellcasting ?? {};
  const specific = rules?.class_specific ?? {};
  const slots = Array.from({ length: 9 }, (_, i) => casting[`spell_slots_level_${i + 1}`] ?? 0);
  const maxLevel = slots.reduce((max, count, i) => count ? i + 1 : max, 0);
  const spells = rules?.spells ?? [];
  const classSpells = spells.filter((spell) => spell.class_spell);
  const missingIds = rules && [
    ...sheet.cantrips, ...sheet.known_spells, ...sheet.spellbook, ...sheet.prepared_spells, ...sheet.arcanum,
  ].filter((id) => !spells.some((spell) => spell.id === id));
  const preparedLimit = Math.max(1,
    (sheet.character_class === "paladin" ? Math.floor(sheet.level / 2) : sheet.level) +
    Math.floor((sheet.ability_score - 10) / 2));
  const hasPrepared = Boolean(abilities[sheet.character_class]) && maxLevel > 0;
  const secrets = [5, 7, 9].map((level) => specific[`magical_secrets_max_${level}`] ?? 0);

  return (
    <>
      <label className="npc-row-1 npc-span-2">
        Raça
        <input maxLength={100} value={sheet.race ?? ""} onChange={(event) => update("race", event.target.value)}
          placeholder="Ex.: Elfo" />
      </label>
      <label className="npc-row-1 npc-span-2">
        Classe
        <select required value={sheet.character_class} onChange={(event) => changeProgression(event.target.value, sheet.level)}>
          <option value="">Selecione uma classe</option>
          {classes.map(([value, name]) => <option value={value} key={value}>{name}</option>)}
        </select>
      </label>
      <label className="npc-row-1 npc-span-2">
        Nível da classe
        <select value={sheet.level} onChange={(event) => changeProgression(sheet.character_class, Number(event.target.value))}>
          {Array.from({ length: 20 }, (_, i) => <option key={i + 1} value={i + 1}>{i + 1}</option>)}
        </select>
      </label>
      {loading && <p className="npc-form-wide" role="status">Carregando progressão e magias...</p>}
      {error && <p className="npc-form-wide error-message" role="alert">{error}</p>}
      {rules && (
        <>
          {missingIds.length > 0 && (
            <div className="npc-form-wide">
              <p className="error-message" role="alert">Há magias salvas que não estão mais no catálogo: {[...new Set(missingIds)].join(", ")}.</p>
              <button type="button" onClick={() => onChange({
                ...sheet,
                cantrips: sheet.cantrips.filter((id) => !missingIds.includes(id)),
                known_spells: sheet.known_spells.filter((id) => !missingIds.includes(id)),
                spellbook: sheet.spellbook.filter((id) => !missingIds.includes(id)),
                prepared_spells: sheet.prepared_spells.filter((id) => !missingIds.includes(id)),
                arcanum: sheet.arcanum.filter((id) => !missingIds.includes(id)),
              })}>Remover magias indisponíveis</button>
            </div>
          )}
          {hasPrepared && (
            <label className="npc-form-wide">
              Valor de {abilities[sheet.character_class]} (para magias preparadas)
              <input type="number" min="1" max="30" required value={sheet.ability_score}
                onChange={(event) => update("ability_score", event.target.value === "" ? "" : Number(event.target.value))} />
            </label>
          )}
          {maxLevel > 0 && (
            <section className="npc-form-wide npc-slots" aria-label="Espaços de magia">
              <h3>Espaços de magia{sheet.character_class === "warlock" ? " (Magia de Pacto)" : ""}</h3>
              <p>Informe quantos espaços ainda estão disponíveis.</p>
              {slots.map((maximum, i) => maximum > 0 && (
                <label key={i}>
                  {i + 1}º círculo (máximo {maximum})
                  <input type="number" min="0" max={maximum} required
                    value={sheet.slots_remaining.length ? sheet.slots_remaining[i] : maximum}
                    onChange={(event) => {
                      const remaining = sheet.slots_remaining.length ? [...sheet.slots_remaining] : [...slots];
                      remaining[i] = event.target.value === "" ? "" : Number(event.target.value);
                      update("slots_remaining", remaining);
                    }} />
                </label>
              ))}
            </section>
          )}
          {(casting.cantrips_known ?? 0) > 0 && (
            <SpellPicker title="Truques conhecidos" spells={classSpells.filter((s) => s.level === 0 && !sheet.known_spells.includes(s.id))}
              selected={sheet.cantrips} limit={casting.cantrips_known} onChange={(value) => update("cantrips", value)} />
          )}
          {knownClasses.has(sheet.character_class) && (casting.spells_known ?? 0) > 0 && (
            <>
              {sheet.character_class === "bard" && secrets.some(Boolean) && (
                <p className="npc-form-wide">Segredos mágicos: até {secrets.reduce((a, b) => a + b, 0)} magias de outras classes,
                  incluindo até {secrets[1] + secrets[2]} acima do 5º círculo e {secrets[2]} acima do 7º.</p>
              )}
              <SpellPicker title="Magias conhecidas"
                spells={spells.filter((s) => s.level <= maxLevel && (s.level > 0 && s.class_spell ||
                  sheet.character_class === "bard" && secrets.some(Boolean) &&
                  (!s.class_spell || s.level === 0 && !sheet.cantrips.includes(s.id))))}
                bardSecrets={sheet.character_class === "bard"}
                selected={sheet.known_spells} limit={casting.spells_known} onChange={(value) => update("known_spells", value)} />
            </>
          )}
          {sheet.character_class === "wizard" && maxLevel > 0 && (
            <SpellPicker title="Magias no grimório"
              spells={classSpells.filter((s) => s.level > 0 && s.level <= maxLevel)}
              selected={sheet.spellbook}
              onChange={(value) => onChange({ ...sheet, spellbook: value,
                prepared_spells: sheet.prepared_spells.filter((id) => value.includes(id)) })} />
          )}
          {hasPrepared && (
            <SpellPicker title="Magias preparadas"
              spells={classSpells.filter((s) => s.level > 0 && s.level <= maxLevel &&
                (sheet.character_class !== "wizard" || sheet.spellbook.includes(s.id)))}
              selected={sheet.prepared_spells} limit={preparedLimit} onChange={(value) => update("prepared_spells", value)} />
          )}
          {sheet.character_class === "warlock" && [6, 7, 8, 9].map((level) =>
            specific[`mystic_arcanum_level_${level}`] > 0 && (
              <SpellPicker key={level} title={`Arcano místico de ${level}º círculo`}
                spells={classSpells.filter((s) => s.level === level)}
                selected={sheet.arcanum.filter((id) => spells.some((s) => s.id === id && s.level === level))}
                limit={1} onChange={(value) => update("arcanum", [
                  ...sheet.arcanum.filter((id) => !spells.some((s) => s.id === id && s.level === level)),
                  ...value,
                ])} />
            ))}
          {maxLevel === 0 && !(casting.cantrips_known > 0) && (
            <p className="npc-form-wide">Esta classe e nível não possuem magias na progressão básica.</p>
          )}
          <p className="npc-form-wide">Magias e progressão: D&amp;D 5e API, SRD 2014. Subclasses não estão incluídas.</p>
        </>
      )}
    </>
  );
}
