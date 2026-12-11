import { NextResponse, type NextRequest } from "next/server";

const COOKIE_NAME = "wc_auth";
const COOKIE_MESSAGE = "wine-cellar-auth-v1";

async function expectedCookie(password: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(password),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sig = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(COOKIE_MESSAGE)
  );
  return Array.from(new Uint8Array(sig))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export async function middleware(req: NextRequest) {
  const password = process.env.WINE_APP_PASSWORD;
  const path = req.nextUrl.pathname;

  // The login page and the auth endpoint must stay reachable.
  // (No cron route in this app — the price watch lives on the phone app.)
  if (path === "/login" || path.startsWith("/api/auth")) {
    return NextResponse.next();
  }

  // Without a password set, refuse rather than serve an open cellar.
  if (!password) {
    if (path.startsWith("/api/")) {
      return NextResponse.json(
        { error: "WINE_APP_PASSWORD is not set on the server" },
        { status: 503 }
      );
    }
    return NextResponse.redirect(new URL("/login?setup=1", req.url));
  }

  const presented = req.cookies.get(COOKIE_NAME)?.value;
  const expected = await expectedCookie(password);
  const authed =
    presented === expected && presented.length === expected.length;

  if (authed) return NextResponse.next();

  if (path.startsWith("/api/")) {
    return NextResponse.json({ error: "Not signed in" }, { status: 401 });
  }
  const login = new URL("/login", req.url);
  login.searchParams.set("next", path);
  return NextResponse.redirect(login);
}

export const config = {
  matcher: ["/", "/index.html", "/api/:path*"],
};
