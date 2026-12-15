import test from "node:test";
import assert from "node:assert/strict";
import { synchronizeEnemyXp } from "./encounterCatalog.js";

test("refreshes saved monster and NPC XP, preserving other encounter data", () => {
  const enemies = [
    { key: 1, kind: "Monstro", id: 8, xp: "100", quantity: "3", pageEn: 10, pagePt: 11 },
    { key: 2, kind: "NPC", id: 8, xp: "500", quantity: "1", usedSlots: { default: [[true]] } },
  ];
  assert.deepEqual(synchronizeEnemyXp(enemies,
    [{ id: 8, xp: 0, page_en: 20, page_pt: null }],
    [{ id: 8, xp: 700 }],
  ), [
    { key: 1, kind: "Monstro", id: 8, xp: "0", quantity: "3", pageEn: 20, pagePt: null },
    { key: 2, kind: "NPC", id: 8, xp: "700", quantity: "1", usedSlots: { default: [[true]] } },
  ]);
  assert.equal(enemies[0].xp, "100");
});

test("keeps unavailable participants and clears XP when the source has none", () => {
  const enemies = [
    { key: 1, kind: "Monstro", id: 5, xp: "100" },
    { key: 2, kind: "NPC", id: 6, xp: "200" },
  ];
  assert.deepEqual(synchronizeEnemyXp(enemies, [], [{ id: 6, xp: null }]), [
    { key: 1, kind: "Monstro", id: 5, xp: "100" },
    { key: 2, kind: "NPC", id: 6, xp: "" },
  ]);
});
