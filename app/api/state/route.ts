import { NextResponse } from "next/server";
import { getState, putState, isValidEnvelope } from "../../../lib/db";

const NO_STORE = { "Cache-Control": "no-store" };

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** GET -> the whole cellar envelope { savedAt, wines, recEnrichment,
 *  watchAuto, recDismissed }, or { wines: null } when the database
 *  has nothing yet (the app then seeds the Errazuriz and saves it). */
export async function GET() {
  try {
    const state = await getState();
    if (!state) return NextResponse.json({ wines: null }, { headers: NO_STORE });
    return NextResponse.json(state, { headers: NO_STORE });
  } catch (e) {
    if ((e as Error).message === "DATABASE_NOT_CONFIGURED") {
      return NextResponse.json(
        { error: "Database not set up yet — create a Vercel Postgres database (see README)" },
        { status: 503 }
      );
    }
    console.error("[wine-cellar] state GET failed:", e);
    return NextResponse.json({ error: "Could not load the cellar" }, { status: 500 });
  }
}

/** PUT { savedAt, wines, ... } -> replaces the whole cellar.
 *  Last write wins; the app only ever writes its own newest snapshot,
 *  and the snapshot carries savedAt so a stale tab cannot clobber a
 *  newer one (the app checks savedAt before writing). */
export async function PUT(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  if (!isValidEnvelope(body)) {
    return NextResponse.json(
      { error: "Envelope must be an object with a wines array of named wines" },
      { status: 400 }
    );
  }
  try {
    // Staleness guard: a snapshot older than the stored one (stale tab,
    // device that never reloaded) must not silently roll the cellar
    // back. The client handles 409 by reloading, merging and re-saving.
    // A missing savedAt is treated as "now" for compatibility.
    if (typeof body.savedAt === "number") {
      const existing = await getState().catch(() => null);
      const storedAt = existing && typeof existing.savedAt === "number"
        ? existing.savedAt : 0;
      if (storedAt && body.savedAt < storedAt) {
        return NextResponse.json(
          { error: "Stale snapshot — reload and merge first", storedAt },
          { status: 409 }
        );
      }
    }
    await putState(body);
    return NextResponse.json({ ok: true, savedAt: body.savedAt ?? Date.now() });
  } catch (e) {
    const msg = (e as Error).message;
    if (msg === "DATABASE_NOT_CONFIGURED") {
      return NextResponse.json(
        { error: "Database not set up yet — create a Vercel Postgres database (see README)" },
        { status: 503 }
      );
    }
    if (msg === "STATE_TOO_LARGE") {
      return NextResponse.json({ error: "Cellar snapshot too large" }, { status: 413 });
    }
    console.error("[wine-cellar] state PUT failed:", e);
    return NextResponse.json({ error: "Could not save the cellar" }, { status: 500 });
  }
}
