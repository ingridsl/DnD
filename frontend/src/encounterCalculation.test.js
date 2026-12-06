import assert from "node:assert/strict";
import test from "node:test";
import { calculateEncounter } from "./encounterCalculation.js";

test("calculates shared player level and ally levels from adjusted XP", () => {
  const result = calculateEncounter({ level: 3, quantity: 3 }, [2], [
    { xp: 200, quantity: 1, countForMultiplier: true },
    { xp: 100, quantity: 3, countForMultiplier: true },
  ]);
  assert.deepEqual(result.thresholds, [275, 550, 825, 1400]);
  assert.equal(result.totalXp, 500);
  assert.equal(result.adjustedXp, 1000);
  assert.equal(result.difficulty, "Difícil");
});

test("adjusts multiplier for small and large groups, including extreme counts", () => {
  const enemy = (quantity) => [{ xp: 10, quantity, countForMultiplier: true }];
  assert.equal(calculateEncounter({ level: 1, quantity: 2 }, [], enemy(15)).multiplier, 5);
  assert.equal(calculateEncounter({ level: 1, quantity: 6 }, [], enemy(1)).multiplier, 0.5);
  assert.equal(calculateEncounter({ level: 1, quantity: 3 }, [], enemy(2)).multiplier, 1.5);
});

test("weak enemies can be excluded from multiplier without removing their XP", () => {
  const result = calculateEncounter({ level: 1, quantity: 4 }, [], [
    { xp: 200, quantity: 1, countForMultiplier: true },
    { xp: 10, quantity: 3, countForMultiplier: false },
  ]);
  assert.equal(result.count, 1);
  assert.equal(result.totalXp, 230);
  assert.equal(result.adjustedXp, 230);
});

test("accepts zero XP and refuses missing XP or invalid levels", () => {
  const players = { level: 1, quantity: 1 };
  assert.equal(calculateEncounter(players, [], [{ xp: 0, quantity: 1, countForMultiplier: true }]).totalXp, 0);
  assert.throws(() => calculateEncounter(players, [], [{ xp: null, quantity: 1 }]), /XP/);
  assert.throws(() => calculateEncounter({ level: 0, quantity: 1 }, [], []), /nível/);
  assert.throws(() => calculateEncounter({ level: 1, quantity: 0 }, [], []), /quantidade/);
  assert.throws(() => calculateEncounter({ level: 1, quantity: 1.5 }, [], []), /quantidade/);
});

test("classifies an exact threshold and includes ally levels in group size", () => {
  const enemy = [{ xp: 400, quantity: 1, countForMultiplier: true }];
  const result = calculateEncounter({ level: 1, quantity: 4 }, [], enemy);
  assert.equal(result.difficulty, "Mortal");
  assert.equal(result.multiplier, 1);
  assert.equal(calculateEncounter({ level: 1, quantity: 4 }, [1, 1], enemy).multiplier, 0.5);
});
