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
  drinkersSeconds: 24 * 60 * 60,
  negativeSeconds: 12 * 60 * 60,
  searchEmptySeconds: 60 * 60,
  barcodeWebSeconds: 7 * 24 * 60 * 60,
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
  // Hash the exact parts (accent-folded, lower-cased, whitespace
  // collapsed) with unambiguous separators. The old join-and-strip
  // scheme collided: quoted vs unquoted queries, site: operators, and
  // producer/name boundaries all mapped to the same key.
  const norm = parts
    .map((p) => String(p || "")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase()
      .replace(/\s+/g, " ")
      .trim())
    .join("\u0001");
  let h1 = 0x811c9dc5, h2 = 0x01000193;
  for (let i = 0; i < norm.length; i++) {
    const c = norm.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 0x01000193) >>> 0;
    h2 = Math.imul(h2 ^ (c + i), 0x85ebca6b) >>> 0;
  }
  return kind + ":" + h1.toString(36) + "-" + h2.toString(36) + ":" + norm.length;
}

/** Price-flavoured queries get the short TTL. */
export function isPriceQuery(query: string): boolean {
  return /\b(price|buy|shop|offer|deal|cheap)\b/i.test(query) ||
    /[£$€]/.test(query);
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
      await sql`CREATE INDEX IF NOT EXISTS search_cache_expires_idx
        ON search_cache (expires_at)`;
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
    const hit = memory.get(key);
    if (hit && hit.expiresAt > Date.now()) return hit.data as T;
    if (hit) memory.delete(key);
    if (!dbConfigured()) return null;
    const query = (async () => {
      await ensureTable();
      const { rows } = await sql`
        SELECT data FROM search_cache
        WHERE cache_key = ${key} AND expires_at > NOW()
      `;
      return rows.length ? (rows[0].data as T) : null;
    })();
    /* A hung database connection must not hang the lookup: after
       1.5s treat it as a cache miss and search live. */
    const data = await Promise.race([
      query,
      new Promise<null>((res) => setTimeout(() => res(null), 1500)),
    ]);
    if (data != null) memory.set(key, { data, expiresAt: Date.now() + 5 * 60 * 1000 });
    return data;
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
    memory.set(key, { data, expiresAt: Date.now() + Math.min(ttlSeconds, 300) * 1000 });
    if (!dbConfigured()) {
      if (memory.size > 500) {
        const now = Date.now();
        for (const [k, v] of memory) if (v.expiresAt <= now) memory.delete(k);
        if (memory.size > 500) memory.clear();
      }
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
