import { NextResponse } from "next/server";
import { searchWeb } from "../../../lib/search-server";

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
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  const query = typeof body.query === "string" ? body.query.trim() : "";
  if (!query || query.length > 300) {
    return NextResponse.json({ error: "Missing or too-long query" }, { status: 400 });
  }
  try {
    const results = await searchWeb(query);
    return NextResponse.json({ results });
  } catch (e) {
    return NextResponse.json(
      { results: [], error: (e as Error).message || "Search failed" },
      { status: 502 }
    );
  }
}
