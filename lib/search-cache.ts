import { sql } from "@vercel/postgres";

/**
 * Server-side cache for web lookups (Craig's pick 4, 14 Dec 2026).
 *
 * Repeat lookups — the same wine searched from the phone and the iPad,
 * price checks, score refreshes — used to re-run the public search
 * routes every time. Results are now cached in Postgres (the same
 * database as the cellar, so both apps share one cache) in a
 * `search_cache` table created on first use:
 *   search_cache(cache_key TEXT PRIMARY KEY, data JSONB,
 *                expires_at TIMESTAMPTZ)
 *
 * TTLs (no stale-price risk):
 *   - price-flavoured search queries: 30 minutes
 *   - general search queries:         6 hours
 *   - critic scores:                  7 days
 *   - barcode resolutions:            30 days (not-found: 1 day)
 * Failures and empty search results are never cached, so a rate-limit
 * blip is retried next time rather than remembered.
 *
 * Without POSTGRES_URL (local dev only) an in-memory map stands in;
 * production always has the database. Cache errors never break a
 * lookup — every function here swallows its own failures.
 */

export const TTL = {
  searchPriceSeconds: 30 * 60,
  searchSeconds: 6 * 60 * 60,
  scoresSeconds: 7 * 24 * 60 * 60,
  barcodeSeconds: 30 * 24 * 60 * 60,
  barcodeMissSeconds: 24 * 60 * 60,
};

function dbConfigured(): boolean {
  return Boolean(process.env.POSTGRES_URL || process.env.POSTGRES_URL_NON_POOLING);
}

/** Normalised cache key: accent-folded, lower-cased, single-spaced. */
export function cacheKey(kind: string, parts: string[]): string {
  const norm = parts
    .join(" ")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
  return kind + ":" + norm;
}

/** Price-flavoured queries get the short TTL. */
export function isPriceQuery(query: string): boolean {
  return /\b(price|buy|shop|offer|deal|cheap|£|\$|€)\b/i.test(query) ||
    query.indexOf("£") !== -1;
}

const memory = new Map<string, { data: unknown; expiresAt: number }>();

let tableReady: Promise<void> | null = null;
function ensureTable(): Promise<void> {
  if (!tableReady) {
    tableReady = (async () => {
      await sql`
        CREATE TABLE IF NOT EXISTS search_cache (
          cache_key TEXT PRIMARY KEY,
          data JSONB NOT NULL,
          expires_at TIMESTAMPTZ NOT NULL
        )
      `;
      // Opportunistic prune so the table cannot grow without bound.
      await sql`DELETE FROM search_cache WHERE expires_at < NOW()`;
    })().catch((e) => {
      tableReady = null;
      throw e;
    });
  }
  return tableReady;
}

export async function getCached<T>(key: string): Promise<T | null> {
  try {
    if (!dbConfigured()) {
      const hit = memory.get(key);
      if (hit && hit.expiresAt > Date.now()) return hit.data as T;
      if (hit) memory.delete(key);
      return null;
    }
    await ensureTable();
    const { rows } = await sql`
      SELECT data FROM search_cache
      WHERE cache_key = ${key} AND expires_at > NOW()
    `;
    return rows.length ? (rows[0].data as T) : null;
  } catch {
    return null;
  }
}

export async function setCached(
  key: string,
  data: unknown,
  ttlSeconds: number
): Promise<void> {
  try {
    if (!dbConfigured()) {
      memory.set(key, { data, expiresAt: Date.now() + ttlSeconds * 1000 });
      return;
    }
    await ensureTable();
    const expires = new Date(Date.now() + ttlSeconds * 1000).toISOString();
    await sql`
      INSERT INTO search_cache (cache_key, data, expires_at)
      VALUES (${key}, ${JSON.stringify(data)}::jsonb, ${expires}::timestamptz)
      ON CONFLICT (cache_key) DO UPDATE
        SET data = EXCLUDED.data, expires_at = EXCLUDED.expires_at
    `;
  } catch {
    /* A cache write failing must never fail the lookup itself. */
  }
}
