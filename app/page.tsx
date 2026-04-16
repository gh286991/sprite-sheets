import Link from "next/link";
import { getCharacters } from "@/lib/character-store";

function money(value: number | null | undefined) {
  if (value == null) return "NT$-";
  return `NT$${value.toFixed(2)}`;
}

export default function HomePage() {
  const characters = getCharacters();
  const totalImages = characters.reduce((sum, character) => sum + character.totalImages, 0);
  const totalCost = characters.reduce(
    (sum, character) => sum + (character.totalCostTwd ?? 0),
    0,
  );

  return (
    <div className="stack">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">Overview</p>
          <h1>Character generations in one place</h1>
          <p className="hero-copy">
            Browse every character, keep related renders together, and track what each
            generation cost in Taiwan dollars.
          </p>
        </div>
        <div className="stats-grid">
          <article className="stat-card">
            <span className="stat-label">Characters</span>
            <strong>{characters.length}</strong>
          </article>
          <article className="stat-card">
            <span className="stat-label">Images</span>
            <strong>{totalImages}</strong>
          </article>
          <article className="stat-card">
            <span className="stat-label">Tracked Cost</span>
            <strong>{money(totalCost)}</strong>
          </article>
        </div>
      </section>

      <section className="stack">
        <div className="section-heading">
          <h2>Characters</h2>
          <p>Each character folder keeps images, prompts, seed state, and per-image cost.</p>
        </div>

        {characters.length === 0 ? (
          <div className="empty-state">
            <p>No characters found yet.</p>
            <p className="muted">
              Run the generation script with <code>--character</code> to start tracking a new
              set.
            </p>
          </div>
        ) : (
          <div className="card-grid">
            {characters.map((character) => (
              <Link
                key={character.slug}
                href={`/characters/${character.slug}`}
                className="character-card"
              >
                {character.latestImage ? (
                  <img
                    className="character-card-image"
                    src={`/api/assets/${character.latestImage.relativePath}`}
                    alt={character.name}
                  />
                ) : (
                  <div className="character-card-image placeholder">No Preview</div>
                )}
                <div className="character-card-body">
                  <div className="card-title-row">
                    <h3>{character.name}</h3>
                    <span className="chip">{character.totalImages} imgs</span>
                  </div>
                  <p className="muted small">Seed: {character.seed ?? "Unavailable"}</p>
                  <p className="muted small">Updated: {character.updatedAtDisplay}</p>
                  <div className="card-metrics">
                    <span>{money(character.totalCostTwd)}</span>
                    <span className="muted">USD ${character.totalCostUsd.toFixed(4)}</span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
