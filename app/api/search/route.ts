import { NextResponse } from "next/server";
import { searchWeb } from "../../../lib/search-server";
import { cacheKey, getCached, setCached, isPriceQuery, TTL } from "../../../lib/search-cache";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

/** POST { query } -> { results: [{ title, url, snippet }] }
 *
 * Server-side web search (DuckDuckGo via Jina Reader, Brave fallback),
 * the same search the dashboard used to run from the phone. Used by the
 * daily price-watch cron, and available to the app as a faster route.
 * Results are parsed text only, never executed. */
export async function POST(req: Request) {
  let body: { query?: unknown } = {};
  try {
    const parsed = await req.json();
    if (parsed && typeof parsed === "object") body = parsed;
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  const query = typeof body.query === "string" ? body.query.trim() : "";
  if (!query || query.length > 300) {
    return NextResponse.json({ error: "Missing or too-long query" }, { status: 400 });
  }
  const key = cacheKey("search", [query]);
  const cached = await getCached<unknown[]>(key);
  if (cached) return NextResponse.json({ results: cached, cached: true });
  try {
    const results = await searchWeb(query);
    if (Array.isArray(results) && results.length) {
      void setCached(key, results,
        isPriceQuery(query) ? TTL.searchPriceSeconds : TTL.searchSeconds);
    } else if (Array.isArray(results)) {
      /* Upstream answered with nothing: remember briefly so obscure
         queries don't re-hammer the rate limit on every tap. */
      void setCached(key, [], TTL.searchEmptySeconds);
    }
    return NextResponse.json({ results });
  } catch (e) {
    const status = (e as { status?: number })?.status;
    return NextResponse.json(
      { results: [], error: status === 429 ? "Search is busy — try again in a moment" : "Search failed" },
      { status: 502 }
    );
  }
}
