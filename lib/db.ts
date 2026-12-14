import { sql } from "@vercel/postgres";

/**
 * The cellar is stored as ONE row: the whole snapshot envelope
 *   { savedAt, wines, recEnrichment, watchAuto, recDismissed }
 * in a JSONB column. That matches the app, which always reads and
 * writes the whole cellar at once (save() writes a snapshot), and it
 * keeps photos, drink log, wishlist, prices and recommendation cache
 * together so a backup import is a single write.
 *
 * Table: cellar_state(id TEXT PRIMARY KEY, data JSONB, updated_at TIMESTAMPTZ)
 * Row id is always 'main' — this is a single-household app.
 */

const ROW_ID = "main";
const MAX_BYTES = 50 * 1024 * 1024; // 50 MB snapshot cap (photos are downscaled)

export type StateEnvelope = {
  savedAt?: number;
  wines: unknown[];
  recEnrichment?: unknown;
  watchAuto?: boolean;
  recDismissed?: unknown;
};

function dbConfigured(): boolean {
  return Boolean(process.env.POSTGRES_URL || process.env.POSTGRES_URL_NON_POOLING);
}

/* Development-only file-backed stand-in, so the app can be run and tested
 * locally without a database. It is NEVER used in production: on Vercel,
 * NODE_ENV is "production" and a missing database is a loud 503 instead
 * of silently losing data. A file (not module memory) is used because
 * each API route is bundled separately and does not share module state.
 * The file lives in the OS temp dir and is dev-only. */
import { promises as fs } from "fs";
import { tmpdir } from "os";
import { join } from "path";

const DEV_STATE_FILE = join(tmpdir(), "wine-cellar-dev-state.json");

async function devRead(): Promise<StateEnvelope | null> {
  try {
    return JSON.parse(await fs.readFile(DEV_STATE_FILE, "utf8")) as StateEnvelope;
  } catch {
    return null;
  }
}

async function devWrite(envelope: StateEnvelope): Promise<void> {
  const tmp = DEV_STATE_FILE + ".tmp";
  await fs.writeFile(tmp, JSON.stringify(envelope), "utf8");
  await fs.rename(tmp, DEV_STATE_FILE);
}

async function ensureTable() {
  await sql`
    CREATE TABLE IF NOT EXISTS cellar_state (
      id TEXT PRIMARY KEY,
      data JSONB NOT NULL,
      updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
  `;
}

export async function getState(): Promise<StateEnvelope | null> {
  if (!dbConfigured()) {
    if (process.env.NODE_ENV === "production") {
      throw new Error("DATABASE_NOT_CONFIGURED");
    }
    console.warn("[wine-cellar] No POSTGRES_URL — using dev file state (dev only).");
    return devRead();
  }
  await ensureTable();
  const { rows } = await sql`SELECT data FROM cellar_state WHERE id = ${ROW_ID}`;
  if (!rows.length) return null;
  return rows[0].data as StateEnvelope;
}

export async function putState(envelope: StateEnvelope): Promise<void> {
  const bytes = Buffer.byteLength(JSON.stringify(envelope), "utf8");
  if (bytes > MAX_BYTES) throw new Error("STATE_TOO_LARGE");
  if (!dbConfigured()) {
    if (process.env.NODE_ENV === "production") {
      throw new Error("DATABASE_NOT_CONFIGURED");
    }
    console.warn("[wine-cellar] No POSTGRES_URL — keeping state in dev file (dev only).");
    await devWrite(envelope);
    return;
  }
  await ensureTable();
  // Keep the last 10 snapshots before overwriting, so a bad write
  // (buggy client, bad import) is recoverable from the database
  // itself, not only from Craig's emailed backup. Best-effort: a
  // history failure must never block the save.
  try {
    await sql`
      CREATE TABLE IF NOT EXISTS cellar_state_history (
        id BIGSERIAL PRIMARY KEY,
        data JSONB NOT NULL,
        saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
      )
    `;
    await sql`
      INSERT INTO cellar_state_history (data)
      SELECT data FROM cellar_state WHERE id = ${ROW_ID}
    `;
    await sql`
      DELETE FROM cellar_state_history
      WHERE id NOT IN (SELECT id FROM cellar_state_history ORDER BY id DESC LIMIT 10)
    `;
  } catch (e) {
    console.error("[wine-cellar] history snapshot failed (save continues):", e);
  }
  await sql`
    INSERT INTO cellar_state (id, data, updated_at)
    VALUES (${ROW_ID}, ${JSON.stringify(envelope)}::jsonb, NOW())
    ON CONFLICT (id) DO UPDATE
      SET data = EXCLUDED.data, updated_at = NOW()
  `;
}

/** Validate an incoming envelope before it touches the database. */
export function isValidEnvelope(value: unknown): value is StateEnvelope {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const v = value as Record<string, unknown>;
  if (!Array.isArray(v.wines)) return false;
  if (v.savedAt != null && typeof v.savedAt !== "number") return false;
  // Every wine must at least be an object with a name — a snapshot of
  // [null, 42, "x"] used to round-trip and then crash the cron.
  return v.wines.every(
    (w) => w && typeof w === "object" && !Array.isArray(w) &&
      typeof (w as Record<string, unknown>).name === "string" &&
      ((w as Record<string, unknown>).name as string).length > 0
  );
}
