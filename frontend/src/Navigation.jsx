export default function Navigation({ activePage }) {
  function closeOtherMenus(event) {
    const summary = event.target.closest("summary");
    const selectedMenu = summary?.parentElement;
    event.currentTarget.querySelectorAll("details[open]").forEach((menu) => {
      if (menu !== selectedMenu) menu.open = false;
    });
  }

  return (
    <nav className="main-nav" aria-label="Navegação principal" onClick={closeOtherMenus}>
      <a href="/" aria-current={activePage === "home" ? "page" : undefined}>Início</a>
      <details className="nav-dropdown">
        <summary className={activePage === "monsters" || activePage === "types" ? "current" : undefined}>
          Monstros
        </summary>
        <div className="nav-dropdown-menu">
          <a href="/monstros" aria-current={activePage === "monsters" ? "page" : undefined}>Bestiário</a>
          <a href="/tipos" aria-current={activePage === "types" ? "page" : undefined}>Tipos</a>
        </div>
      </details>
      <a href="/atributos" aria-current={activePage === "attributes" ? "page" : undefined}>Atributos</a>
      <details className="nav-dropdown">
        <summary className={["spells", "weapons", "shields"].includes(activePage) ? "current" : undefined}>
          Compêndio
        </summary>
        <div className="nav-dropdown-menu">
          <a href="/feiticos" aria-current={activePage === "spells" ? "page" : undefined}>Feitiços</a>
          <a href="/armas" aria-current={activePage === "weapons" ? "page" : undefined}>Armas</a>
          <a href="/escudos" aria-current={activePage === "shields" ? "page" : undefined}>Escudos</a>
        </div>
      </details>
      <details className="nav-dropdown">
        <summary className={["encounter", "adventures", "npcs"].includes(activePage) ? "current" : undefined}>Aventura</summary>
        <div className="nav-dropdown-menu">
          <a href="/aventuras" aria-current={activePage === "adventures" ? "page" : undefined}>Aventuras</a>
          <a href="/npcs" aria-current={activePage === "npcs" ? "page" : undefined}>NPCs</a>
          <a href="/fichas/criar">Criar NPC</a>
          <a href="/fichas/partida" aria-current={activePage === "encounter" ? "page" : undefined}>Encontro</a>
        </div>
      </details>
    </nav>
  );
}
