import { NextRequest } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";

const PROJECT_ROOT = process.cwd();

function mimeTypeFor(filePath: string) {
  if (filePath.endsWith(".png")) return "image/png";
  if (filePath.endsWith(".jpg") || filePath.endsWith(".jpeg")) return "image/jpeg";
  if (filePath.endsWith(".webp")) return "image/webp";
  return "application/octet-stream";
}

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ assetPath: string[] }> },
) {
  const { assetPath } = await context.params;
  const joined = path.join(PROJECT_ROOT, ...assetPath);
  const normalized = path.normalize(joined);

  if (!normalized.startsWith(PROJECT_ROOT)) {
    return new Response("Forbidden", { status: 403 });
  }

  try {
    const file = await fs.readFile(normalized);
    return new Response(file, {
      headers: {
        "Content-Type": mimeTypeFor(normalized),
        "Cache-Control": "public, max-age=3600",
      },
    });
  } catch {
    return new Response("Not found", { status: 404 });
  }
}
