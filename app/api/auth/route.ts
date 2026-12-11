import { NextResponse } from "next/server";
import { authCookieValue, COOKIE_NAME, passwordConfigured } from "../../../lib/auth";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** POST { password } -> sets the auth cookie when the password matches.
 *  No account, no sessions table: the cookie is an HMAC of a fixed
 *  message keyed by the password, so it stays valid until the password
 *  changes and cannot be forged without it. */
export async function POST(req: Request) {
  if (!passwordConfigured()) {
    return NextResponse.json(
      { error: "WINE_APP_PASSWORD is not set on the server" },
      { status: 503 }
    );
  }
  let body: { password?: unknown } = {};
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Bad request" }, { status: 400 });
  }
  const password = process.env.WINE_APP_PASSWORD as string;
  if (typeof body.password !== "string" || body.password !== password) {
    return NextResponse.json({ error: "Wrong password" }, { status: 401 });
  }
  const res = NextResponse.json({ ok: true });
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
  res.cookies.set(COOKIE_NAME, "", { httpOnly: true, path: "/", maxAge: 0 });
  return res;
}
