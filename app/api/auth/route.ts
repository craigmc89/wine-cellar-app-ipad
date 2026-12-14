import { NextResponse } from "next/server";
import { authCookieValue, COOKIE_NAME, passwordConfigured, safeEqual } from "../../../lib/auth";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** POST { password } -> sets the auth cookie when the password matches.
 *  No account, no sessions table: the cookie is an HMAC of a fixed
 *  message keyed by the password, so it stays valid until the password
 *  changes and cannot be forged without it.
 *
 *  Brute-force guard (14 Dec 2026): failed attempts are counted per IP
 *  in module memory — 8 failures inside 10 minutes locks that IP out
 *  for 10 minutes (429). Serverless instances don't share memory, so
 *  this is a speed bump rather than a wall, but it turns an online
 *  guessing run from thousands/sec into a trickle per instance. */
const FAIL_LIMIT = 8;
const WINDOW_MS = 10 * 60 * 1000;
const failures = new Map<string, { count: number; firstAt: number; lockedUntil: number }>();

function clientIp(req: Request): string {
  const fwd = req.headers.get("x-forwarded-for") || "";
  return fwd.split(",")[0].trim() || req.headers.get("x-real-ip") || "unknown";
}

export async function POST(req: Request) {
  if (!passwordConfigured()) {
    return NextResponse.json(
      { error: "WINE_APP_PASSWORD is not set on the server" },
      { status: 503 }
    );
  }
  const ip = clientIp(req);
  const rec = failures.get(ip);
  if (rec && rec.lockedUntil > Date.now()) {
    return NextResponse.json(
      { error: "Too many attempts — wait a few minutes and try again" },
      { status: 429 }
    );
  }
  let body: { password?: unknown } = {};
  try {
    const parsed = await req.json();
    if (parsed && typeof parsed === "object") body = parsed;
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  const password = process.env.WINE_APP_PASSWORD as string;
  if (typeof body.password !== "string" || !safeEqual(body.password, password)) {
    const now = Date.now();
    const r = rec && now - rec.firstAt < WINDOW_MS
      ? rec
      : { count: 0, firstAt: now, lockedUntil: 0 };
    r.count++;
    if (r.count >= FAIL_LIMIT) r.lockedUntil = now + WINDOW_MS;
    failures.set(ip, r);
    if (failures.size > 1000) failures.clear();
    // Small fixed delay so even distributed guessing stays slow.
    await new Promise((res) => setTimeout(res, 400));
    return NextResponse.json({ error: "Wrong password" }, { status: 401 });
  }
  failures.delete(ip);
  const res = NextResponse.json({ ok: true });
  res.headers.set("Cache-Control", "no-store");
  res.cookies.set(COOKIE_NAME, authCookieValue(password), {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 60 * 60 * 24 * 30, // 30 days
  });
  return res;
}

/** DELETE -> sign out (clears the cookie). */
export async function DELETE() {
  const res = NextResponse.json({ ok: true });
  res.headers.set("Cache-Control", "no-store");
  res.cookies.set(COOKIE_NAME, "", {
    httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 0,
  });
  return res;
}
