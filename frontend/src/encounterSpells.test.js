import assert from "node:assert/strict";
import test from "node:test";
import { availableSpells, initialUsedSlots, manualSpellRules } from "./encounterSpells.js";

test("shows castable spells once without including unprepared spellbook spells", () => {
  const sheet = {
    cantrips: ["light"], known_spells: ["light"], prepared_spells: ["shield"],
    spellbook: ["shield", "sleep"], arcanum: ["mystic"],
  };
  const rules = { spells: [
    { id: "light", name: "Light", level: 0 },
    { id: "shield", name: "Shield", level: 1 },
    { id: "sleep", name: "Sleep", level: 1 },
  ] };
  assert.deepEqual(availableSpells(sheet, rules), [
    rules.spells[0], rules.spells[1], { id: "mystic", name: "mystic", level: null },
  ]);
});

test("initializes used spell slots from saved remaining values or full capacity", () => {
  assert.deepEqual(initialUsedSlots([4, 2, 0], [1, 0, 0]), [
    [true, true, true, false], [true, true], [],
  ]);
  assert.deepEqual(initialUsedSlots([2, 1], []), [[false, false], [false]]);
});

test("manual monster spells retain their circles and initialize remaining slots", () => {
  const manual = {
    spells: [{ id: "light", name: "Light", level: 0 }, { id: "shield", name: "Shield", level: 1 }],
    slots_maximum: [3, 1, 0, 0, 0, 0, 0, 0, 0],
    slots_remaining: [1, 1, 0, 0, 0, 0, 0, 0, 0],
  };
  const { sheet, rules } = manualSpellRules(manual);
  assert.deepEqual(availableSpells(sheet, rules), manual.spells);
  assert.deepEqual(initialUsedSlots(
    [rules.spellcasting.spell_slots_level_1, rules.spellcasting.spell_slots_level_2],
    sheet.slots_remaining,
  ), [[true, true, false], [false]]);
});
