export function availableSpells(sheet, rules) {
  const ids = [...new Set([...sheet.cantrips, ...sheet.known_spells, ...sheet.prepared_spells, ...sheet.arcanum])];
  return ids.map((id) => rules.spells.find((spell) => spell.id === id) || { id, name: id, level: null });
}

export function initialUsedSlots(maximums, remaining) {
  return maximums.map((maximum, level) =>
    Array.from({ length: maximum }, (_, slot) => slot < maximum - (remaining.length ? remaining[level] : maximum)),
  );
}
