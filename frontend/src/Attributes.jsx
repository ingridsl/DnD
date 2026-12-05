const attributes = [
  {
    name: "Força",
    abbreviation: "STR",
    english: "Strength",
    summary: "esforço físico.",
    skills: [{ portuguese: "Atletismo", english: "Athletics" }],
  },
  {
    name: "Destreza",
    abbreviation: "DEX",
    english: "Dexterity",
    summary: "agilidade e precisão.",
    skills: [
      { portuguese: "Acrobacia", english: "Acrobatics" },
      { portuguese: "Furtividade", english: "Stealth" },
      { portuguese: "Prestidigitação", english: "Sleight of Hand" },
    ],
  },
  {
    name: "Inteligência",
    abbreviation: "INT",
    english: "Intelligence",
    summary: "conhecimento e raciocínio.",
    skills: [
      { portuguese: "Arcanismo", english: "Arcana" },
      { portuguese: "História", english: "History" },
      { portuguese: "Investigação", english: "Investigation" },
      { portuguese: "Natureza", english: "Nature" },
      { portuguese: "Religião", english: "Religion" },
    ],
  },
  {
    name: "Sabedoria",
    abbreviation: "WIS",
    english: "Wisdom",
    summary: "percepção e instinto.",
    skills: [
      { portuguese: "Adestrar Animais", english: "Animal Handling" },
      { portuguese: "Intuição", english: "Insight" },
      { portuguese: "Medicina", english: "Medicine" },
      { portuguese: "Percepção", english: "Perception" },
      { portuguese: "Sobrevivência", english: "Survival" },
    ],
  },
  {
    name: "Carisma",
    abbreviation: "CHA",
    english: "Charisma",
    summary: "influência e interação social.",
    skills: [
      { portuguese: "Atuação", english: "Performance" },
      { portuguese: "Enganação", english: "Deception" },
      { portuguese: "Intimidação", english: "Intimidation" },
      { portuguese: "Persuasão", english: "Persuasion" },
    ],
  },
  {
    name: "Constituição",
    abbreviation: "CON",
    english: "Constitution",
    summary: "resistência física.",
    skills: [{ portuguese: "Nenhuma", english: "—" }],
  },
];

const difficultyClasses = [
  ["5", "Muito fácil"],
  ["10", "Fácil"],
  ["15", "Média"],
  ["20", "Difícil"],
  ["25", "Muito difícil"],
  ["30", "Quase impossível"],
];

export default function AttributesPage({ databaseStatus, statusText }) {
  return (
    <main className="page-shell monsters-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Mesa do Mestre - início">
          <span className="brand-die" aria-hidden="true">20</span>
          <span>MESA DO MESTRE</span>
        </a>
        <nav className="main-nav" aria-label="Navegação principal">
          <a href="/">Início</a>
          <a href="/monstros">Monstros</a>
          <a href="/tipos">Tipos</a>
          <a href="/atributos" aria-current="page">Atributos</a>
        </nav>
        <div className={`connection-status ${databaseStatus}`}>
          <span className="status-dot" />
          {statusText}
        </div>
      </header>

      <section className="monster-heading">
        <p className="eyebrow"><span /> REFERÊNCIA RÁPIDA</p>
        <h1>Atributos e perícias</h1>
        <p className="intro">Consulte os atributos, suas perícias e a dificuldade dos testes.</p>
      </section>

      <section className="reference-section" aria-labelledby="attribute-cheatsheet">
        <div className="reference-heading">
          <p className="eyebrow">COLINHA RÁPIDA PARA O MESTRE</p>
          <h2 id="attribute-cheatsheet">O que cada atributo representa</h2>
        </div>
        <div className="attribute-summary-grid">
          {attributes.map((attribute) => (
            <article className="attribute-summary-card" key={attribute.abbreviation}>
              <span>{attribute.abbreviation}</span>
              <h3>{attribute.name}</h3>
              <p>{attribute.summary}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="reference-section" aria-labelledby="skills-heading">
        <div className="reference-heading">
          <p className="eyebrow">ATRIBUTOS E EQUIVALÊNCIAS</p>
          <h2 id="skills-heading">Perícias em português e inglês</h2>
          <p>Passe o mouse sobre um atributo para ver um resumo do que ele mede.</p>
        </div>
        <div className="reference-table-wrap">
          <table className="reference-table">
            <thead>
              <tr>
                <th scope="col">Atributo</th>
                <th scope="col">Perícias em português</th>
                <th scope="col">Perícias em inglês</th>
              </tr>
            </thead>
            <tbody>
              {attributes.map((attribute) =>
                attribute.skills.map((skill, index) => (
                  <tr key={`${attribute.abbreviation}-${skill.portuguese}`}>
                    {index === 0 && (
                      <th className="attribute-table-name" rowSpan={attribute.skills.length} scope="rowgroup">
                        <span
                          className="attribute-label"
                          title={`${attribute.abbreviation}: ${attribute.summary}`}
                          aria-label={`${attribute.name} (${attribute.abbreviation}), ${attribute.summary}`}
                        >
                          {attribute.name} ({attribute.abbreviation})
                          <span aria-hidden="true"> ⓘ</span>
                        </span>
                        <small>{attribute.english}</small>
                      </th>
                    )}
                    <td>{skill.portuguese}</td>
                    <td>{skill.english}</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="reference-section difficulty-section" aria-labelledby="difficulty-heading">
        <div className="reference-heading">
          <p className="eyebrow">TESTES DE HABILIDADE</p>
          <h2 id="difficulty-heading">Como determinar a dificuldade (CD)</h2>
          <p>CD é a Classe de Dificuldade; em inglês, DC (Difficulty Class).</p>
        </div>
        <div className="reference-table-wrap difficulty-table-wrap">
          <table className="reference-table">
            <thead>
              <tr>
                <th scope="col">CD (DC)</th>
                <th scope="col">Dificuldade</th>
              </tr>
            </thead>
            <tbody>
              {difficultyClasses.map(([dc, difficulty]) => (
                <tr key={dc}>
                  <th scope="row">{dc}</th>
                  <td>{difficulty}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <footer>
        <span>FEITO PARA QUEM CONDUZ A AVENTURA</span>
        <span>DnD · MESA DO MESTRE</span>
      </footer>
    </main>
  );
}
