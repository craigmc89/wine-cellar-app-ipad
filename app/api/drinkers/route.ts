import { NextResponse } from "next/server";
import { lookupDrinkerReviews } from "../../../lib/search-server";
import { cacheKey, getCached, setCached, TTL } from "../../../lib/search-cache";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

/** POST { name, producer?, vintage?, grapes?, region?, country? }
 *  -> { reviews: [{ source, rating, scale, text, sourceUrl, checkedAt }] }
 *
 * "What drinkers say": community & customer reviews for a wine, shown
 * on the wine's page only when every trusted critic score came back
 * "No score published". Sources are retailer customer reviews (UK
 * shops that publish them), CellarTracker community tasting notes,
 * and — best-effort only, from search snippets — Vivino ratings.
 * A review is only returned when its page names the exact wine
 * (producer + name, vintage matched when given); a star rating must
 * sit next to "out of 5" / "/5" / "stars" wording. An empty array
 * means nothing was found — never a guess, never another wine's
 * review, never an invented rating or quote.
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
  const key = cacheKey("drinkers",
    [identity.producer, identity.name, identity.vintage,
     identity.grapes, identity.region, identity.country]);
  const cached = await getCached<unknown[]>(key);
  if (cached) return NextResponse.json({ reviews: cached, cached: true });
  try {
    const reviews = await lookupDrinkerReviews(identity);
    if (Array.isArray(reviews) && reviews.length) {
      void setCached(key, reviews, TTL.drinkersSeconds);
    } else if (Array.isArray(reviews)) {
      void setCached(key, [], TTL.negativeSeconds);
    }
    return NextResponse.json({ reviews });
  } catch (e) {
    return NextResponse.json(
      { reviews: [], error: "Drinker lookup failed" },
      { status: 502 }
    );
  }
}
