import Navigation from "./Navigation.jsx";

const sheetPages = {
  create: {
    title: "Criar ficha",
    description: "A criação de fichas de personagem será disponibilizada aqui em breve.",
  },
  currentGame: {
    title: "Fichas do jogo atual",
    description: "Aqui você poderá consultar e gerenciar as fichas da aventura atual.",
  },
};

export default function SheetPage({ mode, databaseStatus, statusText }) {
  const content = sheetPages[mode];

  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> GERENCIAMENTO DE FICHA</p>
        <h1>{content.title}</h1>
        <p className="intro">{content.description}</p>
      </section>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
