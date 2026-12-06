// XP thresholds for D&D 5e's 2014 encounter-building method, indexed by level.
const thresholdsByLevel = [
  null,
  [25, 50, 75, 100],
  [50, 100, 150, 200],
  [75, 150, 225, 400],
  [125, 250, 375, 500],
  [250, 500, 750, 1100],
  [300, 600, 900, 1400],
  [350, 750, 1100, 1700],
  [450, 900, 1400, 2100],
  [550, 1100, 1600, 2400],
  [600, 1200, 1900, 2800],
  [800, 1600, 2400, 3600],
  [1000, 2000, 3000, 4500],
  [1100, 2200, 3400, 5100],
  [1250, 2500, 3800, 5700],
  [1400, 2800, 4300, 6400],
  [1600, 3200, 4800, 7200],
  [2000, 3900, 5900, 8800],
  [2100, 4200, 6300, 9500],
  [2400, 4900, 7300, 10900],
  [2800, 5700, 8500, 12700],
];

const multipliers = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5];
const difficulties = ["Fácil", "Médio", "Difícil", "Mortal"];

export function calculateEncounter(players, allyLevels, enemies) {
  const levels = [players.level, ...allyLevels];
  if (levels.some((level) => !Number.isInteger(level) || level < 1 || level > 20)) {
    throw new Error("Informe um nível de 1 a 20 para cada aventureiro e aliado.");
  }
  if (!Number.isSafeInteger(players.quantity) || players.quantity < 1) {
    throw new Error("Informe uma quantidade válida de jogadores.");
  }
  if (enemies.some((enemy) =>
    !Number.isInteger(enemy.quantity) || enemy.quantity < 1 ||
    !Number.isInteger(enemy.xp) || enemy.xp < 0
  )) {
    throw new Error("Todos os inimigos precisam de XP e quantidade válida.");
  }

  const thresholds = allyLevels.reduce(
    (totals, level) => totals.map((total, index) => total + thresholdsByLevel[level][index]),
    thresholdsByLevel[players.level].map((threshold) => threshold * players.quantity),
  );
  const totalXp = enemies.reduce((total, enemy) => total + enemy.xp * enemy.quantity, 0);
  const count = enemies.reduce(
    (total, enemy) => total + (enemy.countForMultiplier ? enemy.quantity : 0), 0,
  );
  let multiplier = 1;
  if (count) {
    const index = count === 1 ? 1 : count === 2 ? 2 : count <= 6 ? 3 :
      count <= 10 ? 4 : count <= 14 ? 5 : 6;
    const partySize = players.quantity + allyLevels.length;
    const adjustment = partySize < 3 ? 1 : partySize >= 6 ? -1 : 0;
    multiplier = multipliers[index + adjustment];
  }
  const adjustedXp = totalXp * multiplier;
  if (!Number.isSafeInteger(totalXp) || !Number.isSafeInteger(count) ||
      thresholds.some((threshold) => !Number.isSafeInteger(threshold)) ||
      !Number.isSafeInteger(adjustedXp * 2)) {
    throw new Error("Os valores informados são grandes demais para calcular com precisão.");
  }
  let difficulty = "Abaixo de fácil";
  thresholds.forEach((threshold, index) => {
    if (adjustedXp >= threshold) difficulty = difficulties[index];
  });
  return { thresholds, totalXp, count, multiplier, adjustedXp, difficulty };
}
