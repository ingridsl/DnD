import { useEffect, useState } from "react";
import MonstersPage from "./Monsters.jsx";
import MonsterTypesPage from "./MonsterTypes.jsx";
import AttributesPage from "./Attributes.jsx";
import Navigation from "./Navigation.jsx";
import ReferenceCatalogPage from "./ReferenceCatalog.jsx";
import SheetPage from "./SheetPages.jsx";
import EncounterPage from "./Encounter.jsx";
import AdventuresPage from "./Adventures.jsx";

const availableTools = [
  {
    number: "01",
    name: "Bestiário de monstros",
    description: "Pesquise criaturas por nome, tipo, ND e XP.",
    href: "/monstros",
  },
  {
    number: "02",
    name: "Atributos e perícias",
    description: "Consulte atributos, perícias bilíngues e dificuldade dos testes.",
    href: "/atributos",
  },
  {
    number: "03",
    name: "Feitiços do SRD",
    description: "Pesquise nível, escola, alcance e classes dos feitiços.",
    href: "/feiticos",
  },
  {
    number: "04",
    name: "Armas e escudos",
    description: "Compare dano e dados básicos com acesso à fonte externa.",
    href: "/armas",
  },
  {
    number: "05",
    name: "Simulação de encontros",
    description: "Avalie encontros com jogadores, monstros e NPCs.",
    href: "/fichas/partida",
  },
];

const upcomingTools = [
  { number: "01", name: "Ordem de iniciativa", description: "Mantenha o combate em movimento." },
];

function ToolGrid({ tools }) {
  return (
    <div className="tool-grid">
      {tools.map((tool) => (
        <article className="tool-card" key={tool.name}>
          <span className="tool-number">{tool.number}</span>
          <h3>
            {tool.href ? <a href={tool.href}>{tool.name}</a> : tool.name}
          </h3>
          <p>{tool.description}</p>
          <span className="tool-arrow" aria-hidden="true">{tool.href ? "↗" : "◷"}</span>
        </article>
      ))}
    </div>
  );
}

export default function App() {
  const [databaseStatus, setDatabaseStatus] = useState("checking");

  useEffect(() => {
    let active = true;

    fetch("/api/status")
      .then((response) => {
        if (!response.ok) {
          throw new Error("A API não conseguiu acessar o banco de dados.");
        }
        return response.json();
      })
      .then(() => {
        if (active) setDatabaseStatus("connected");
      })
      .catch(() => {
        if (active) setDatabaseStatus("error");
      });

    return () => {
      active = false;
    };
  }, []);

  const statusText = {
    checking: "Verificando conexão",
    connected: "Banco conectado",
    error: "Banco indisponível",
  }[databaseStatus];

  if (window.location.pathname === "/monstros") {
    return <MonstersPage databaseStatus={databaseStatus} statusText={statusText} />;
  }
  if (window.location.pathname === "/tipos") {
    return <MonsterTypesPage databaseStatus={databaseStatus} statusText={statusText} />;
  }
  if (window.location.pathname === "/atributos") {
    return <AttributesPage databaseStatus={databaseStatus} statusText={statusText} />;
  }
  const referencePages = {
    "/feiticos": "spells",
    "/armas": "weapons",
    "/escudos": "shields",
  };
  if (referencePages[window.location.pathname]) {
    return (
      <ReferenceCatalogPage
        kind={referencePages[window.location.pathname]}
        databaseStatus={databaseStatus}
        statusText={statusText}
      />
    );
  }
  if (window.location.pathname === "/fichas/criar") {
    return <SheetPage mode="create" databaseStatus={databaseStatus} statusText={statusText} />;
  }
  if (window.location.pathname === "/fichas/partida") {
    return <EncounterPage databaseStatus={databaseStatus} statusText={statusText} />;
  }
  if (window.location.pathname === "/aventuras") {
    return <AdventuresPage databaseStatus={databaseStatus} statusText={statusText} />;
  }

  return (
    <main className="page-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <Navigation activePage="home" />
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="hero">
        <p className="eyebrow"><span /> SUA AVENTURA COMEÇA AQUI</p>
        <h1>Olá, mestre.</h1>
        <p className="intro">
          Menos tempo fazendo contas. Mais tempo contando histórias.
        </p>
        <div className="hero-rule"><span>✦</span></div>
      </section>

      <section className="tools-section" aria-labelledby="available-tools-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">PRONTAS PARA USAR</p>
            <h2 id="available-tools-title">Já implementadas</h2>
          </div>
        </div>
        <ToolGrid tools={availableTools} />
      </section>

      <section className="tools-section upcoming-tools" aria-labelledby="upcoming-tools-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">NA FILA DE DESENVOLVIMENTO</p>
            <h2 id="upcoming-tools-title">Virão em breve</h2>
          </div>
        </div>
        <ToolGrid tools={upcomingTools} />
      </section>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
