import Link from "next/link";
import { notFound } from "next/navigation";
import { getCharacterBySlug } from "@/lib/character-store";
import { SpriteSheetPlayer } from "@/components/sprite-sheet-player";

function moneyTwd(value: number | null | undefined) {
  if (value == null) return "NT$-";
  return `NT$${value.toFixed(2)}`;
}

function moneyUsd(value: number | null | undefined) {
  if (value == null) return "USD -";
  return `USD $${value.toFixed(4)}`;
}

function isSpriteSheet(label: string, path: string) {
  const normalized = `${label} ${path}`.toLowerCase();
  return normalized.includes("sheet");
}

export default async function CharacterPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const character = getCharacterBySlug(slug);

  if (!character) {
    notFound();
  }

  return (
    <div className="stack">
      <Link href="/" className="back-link">
        ← Back to dashboard
      </Link>

      <section className="hero-panel">
        <div>
          <p className="eyebrow">Character</p>
          <h1>{character.name}</h1>
          <p className="hero-copy">
            All renders for this character stay in the same folder and keep their prompt,
            model, seed availability, and tracked cost.
          </p>
        </div>
        <div className="stats-grid">
          <article className="stat-card">
            <span className="stat-label">Images</span>
            <strong>{character.totalImages}</strong>
          </article>
          <article className="stat-card">
            <span className="stat-label">Seed</span>
            <strong>{character.seed ?? "N/A"}</strong>
          </article>
          <article className="stat-card">
            <span className="stat-label">Cost</span>
            <strong>{moneyTwd(character.totalCostTwd)}</strong>
          </article>
        </div>
      </section>

      <section className="detail-grid">
        <article className="detail-panel">
          <h2>Character Info</h2>
          <dl className="meta-list">
            <div>
              <dt>Slug</dt>
              <dd>{character.slug}</dd>
            </div>
            <div>
              <dt>Created</dt>
              <dd>{character.createdAtDisplay}</dd>
            </div>
            <div>
              <dt>Updated</dt>
              <dd>{character.updatedAtDisplay}</dd>
            </div>
            <div>
              <dt>Folder</dt>
              <dd>{character.relativeManifestDir}</dd>
            </div>
            <div>
              <dt>Total Cost</dt>
              <dd>
                {moneyTwd(character.totalCostTwd)} / {moneyUsd(character.totalCostUsd)}
              </dd>
            </div>
          </dl>
        </article>

        <article className="detail-panel">
          <h2>Prompt Reuse Notes</h2>
          <p className="muted">
            Gemini does not consistently expose a reusable seed for image generation. When no
            seed is returned, the dashboard stores <code>null</code> so you still keep the
            image history, prompt, references, and model used.
          </p>
        </article>
      </section>

      <section className="stack">
        <div className="section-heading">
          <h2>Images</h2>
          <p>Newest first. Each image keeps its own cost record and prompt snapshot.</p>
        </div>
        <div className="image-list">
          {character.images
            .slice()
            .reverse()
            .map((image) => (
              <article key={image.id} className="image-card">
                <img
                  className="image-preview"
                  src={`/api/assets/${image.relativePath}`}
                  alt={image.label}
                />
                <div className="image-card-body">
                  <div className="card-title-row">
                    <h3>{image.label}</h3>
                    <span className="chip">{image.width && image.height ? `${image.width}×${image.height}` : "PNG"}</span>
                  </div>
                  <dl className="meta-list compact">
                    <div>
                      <dt>Created</dt>
                      <dd>{image.createdAtDisplay}</dd>
                    </div>
                    <div>
                      <dt>Model</dt>
                      <dd>{image.model}</dd>
                    </div>
                    <div>
                      <dt>Seed</dt>
                      <dd>{image.seed ?? "Unavailable"}</dd>
                    </div>
                    <div>
                      <dt>Cost</dt>
                      <dd>
                        {moneyTwd(image.cost.twd)} / {moneyUsd(image.cost.usd)}
                        {image.cost.estimated ? " (est.)" : ""}
                      </dd>
                    </div>
                    <div>
                      <dt>Path</dt>
                      <dd>{image.relativePath}</dd>
                    </div>
                  </dl>
                  <div className="prompt-box">
                    <strong>Prompt</strong>
                    <p>{image.prompt}</p>
                  </div>
                  {isSpriteSheet(image.label, image.relativePath) ? (
                    <SpriteSheetPlayer
                      src={`/api/assets/${image.relativePath}`}
                      alt={image.label}
                      label={image.label}
                    />
                  ) : null}
                </div>
              </article>
            ))}
        </div>
      </section>
    </div>
  );
}
