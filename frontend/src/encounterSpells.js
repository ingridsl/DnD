export function availableSpells(sheet, rules) {
  const ids = [...new Set([...sheet.cantrips, ...sheet.known_spells, ...sheet.prepared_spells, ...sheet.arcanum])];
  return ids.map((id) => rules.spells.find((spell) => spell.id === id) || { id, name: id, level: null });
}

export function initialUsedSlots(maximums, remaining) {
  return maximums.map((maximum, level) =>
    Array.from({ length: maximum }, (_, slot) => slot < maximum - (remaining.length ? remaining[level] : maximum)),
  );
}

export function manualSpellRules(manual) {
  return {
    sheet: {
      character_class: null,
      cantrips: manual.spells.filter((spell) => spell.level === 0).map((spell) => spell.id),
      known_spells: manual.spells.filter((spell) => spell.level > 0).map((spell) => spell.id),
      prepared_spells: [],
      arcanum: [],
      slots_remaining: manual.slots_remaining,
    },
    rules: {
      spells: manual.spells,
      spellcasting: Object.fromEntries(manual.slots_maximum.map((count, index) => [`spell_slots_level_${index + 1}`, count])),
    },
  };
}
