import fs from "node:fs";
import path from "node:path";

const PROJECT_ROOT = process.cwd();
const CHARACTERS_ROOT = path.join(PROJECT_ROOT, "output", "characters");

type RawImageCost = {
  usd?: number | null;
  twd?: number | null;
  estimated?: boolean;
};

type RawImage = {
  id: string;
  label: string;
  createdAt: string;
  filename: string;
  relativePath: string;
  width?: number | null;
  height?: number | null;
  model: string;
  prompt: string;
  seed?: number | null;
  cost: RawImageCost;
};

type RawCharacter = {
  name: string;
  slug: string;
  seed?: number | null;
  createdAt: string;
  updatedAt: string;
  totalImages?: number;
  totalCostUsd?: number;
  totalCostTwd?: number;
  images: RawImage[];
};

export type DashboardImage = RawImage & {
  createdAtDisplay: string;
};

export type DashboardCharacter = Omit<RawCharacter, "images"> & {
  createdAtDisplay: string;
  updatedAtDisplay: string;
  relativeManifestDir: string;
  latestImage: DashboardImage | null;
  images: DashboardImage[];
  totalImages: number;
  totalCostUsd: number;
  totalCostTwd: number;
};

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("zh-TW", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function readCharacterManifest(manifestPath: string): DashboardCharacter | null {
  try {
    const raw = JSON.parse(fs.readFileSync(manifestPath, "utf-8")) as RawCharacter;
    const images = (raw.images ?? []).map((image) => ({
      ...image,
      createdAtDisplay: formatDate(image.createdAt),
    }));
    const latestImage = images[images.length - 1] ?? null;
    const manifestDir = path.relative(PROJECT_ROOT, path.dirname(manifestPath));

    return {
      ...raw,
      images,
      latestImage,
      relativeManifestDir: manifestDir,
      createdAtDisplay: formatDate(raw.createdAt),
      updatedAtDisplay: formatDate(raw.updatedAt),
      totalImages: raw.totalImages ?? images.length,
      totalCostUsd: raw.totalCostUsd ?? images.reduce((sum, image) => sum + (image.cost.usd ?? 0), 0),
      totalCostTwd: raw.totalCostTwd ?? images.reduce((sum, image) => sum + (image.cost.twd ?? 0), 0),
    };
  } catch {
    return null;
  }
}

export function getCharacters(): DashboardCharacter[] {
  if (!fs.existsSync(CHARACTERS_ROOT)) return [];

  const directories = fs
    .readdirSync(CHARACTERS_ROOT, { withFileTypes: true })
    .filter((entry) => entry.isDirectory());

  return directories
    .map((entry) => readCharacterManifest(path.join(CHARACTERS_ROOT, entry.name, "character.json")))
    .filter((value): value is DashboardCharacter => Boolean(value))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function getCharacterBySlug(slug: string): DashboardCharacter | null {
  const manifestPath = path.join(CHARACTERS_ROOT, slug, "character.json");
  return readCharacterManifest(manifestPath);
}
