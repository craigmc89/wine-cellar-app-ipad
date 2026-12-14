import { NextResponse } from "next/server";
import { lookupWineScores } from "../../../lib/search-server";
import { cacheKey, getCached, setCached, TTL } from "../../../lib/search-cache";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

/** POST { name, producer?, vintage?, grapes?, region?, country? }
 *  -> { scores: [{ source, score, scale, sourceUrl, text, checkedAt }] }
 *
 * Server-side score lookup across trusted sources only: CellarTracker
 * (community), Decanter, Wine Spectator, Wine Enthusiast, James
 * Suckling and Wine-Searcher. One entry per source, always in the same
 * order; a source with no published score for the wine returns
 * score: null ("No score published") — never a guess, never another
 * wine's score. Vivino and other login-walled sources are deliberately
 * not queried.
 *
 * Auth is the same password cookie as the rest of the app (enforced by
 * the middleware); this route only adds the lookup itself. */
export async function POST(req: Request) {
  let body: {
    name?: unknown;
    producer?: unknown;
    vintage?: unknown;
    grapes?: unknown;
    region?: unknown;
    country?: unknown;
  } = {};
  try {
    const parsed = await req.json();
    if (parsed && typeof parsed === "object") body = parsed;
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  const str = (v: unknown) => (typeof v === "string" ? v.trim().slice(0, 120) : "");
  const name = str(body.name);
  if (!name) {
    return NextResponse.json({ error: "Missing wine name" }, { status: 400 });
  }
  const identity = {
      name,
      producer: str(body.producer),
      vintage: str(body.vintage),
      grapes: str(body.grapes),
      region: str(body.region),
      country: str(body.country),
    };
  const key = cacheKey("scores",
    [identity.producer, identity.name, identity.vintage,
     identity.grapes, identity.region, identity.country]);
  const cached = await getCached<unknown[]>(key);
  if (cached) return NextResponse.json({ scores: cached, cached: true });
  try {
    const scores = await lookupWineScores(identity);
    // Cache only a lookup that actually found something. An all-null
    // result may just be a search outage; remembering it for 7 days
    // would hide a real score. (Genuine no-score wines simply
    // re-check next time — correct, if slower.)
    const found = Array.isArray(scores) && scores.some(
      (s: { score?: unknown; sourceUrl?: unknown }) =>
        s && (s.score != null || s.sourceUrl));
    if (found) {
      await setCached(key, scores, TTL.scoresSeconds);
    }
    return NextResponse.json({ scores });
  } catch (e) {
    return NextResponse.json(
      { scores: [], error: "Score lookup failed" },
      { status: 502 }
    );
  }
}
