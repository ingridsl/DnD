export function synchronizeEnemyXp(enemies, monsters, npcs) {
  const monsterById = new Map(monsters.map((monster) => [monster.id, monster]));
  const npcById = new Map(npcs.map((npc) => [npc.id, npc]));
  return enemies.map((enemy) => {
    const source = (enemy.kind === "Monstro" ? monsterById : npcById).get(enemy.id);
    if (!source) return enemy;
    return {
      ...enemy,
      xp: source.xp == null ? "" : String(source.xp),
      ...(enemy.kind === "Monstro" ? { pageEn: source.page_en, pagePt: source.page_pt } : {}),
    };
  });
}
