import { createHmac, timingSafeEqual } from "crypto";

export const COOKIE_NAME = "wc_auth";
const COOKIE_MESSAGE = "wine-cellar-auth-v1";

/** The cookie value for a correct password: HMAC-SHA256 of a fixed
 *  message, keyed by the password. The password itself never leaves
 *  the server and is never stored in the cookie. */
export function authCookieValue(password: string): string {
  return createHmac("sha256", password).update(COOKIE_MESSAGE).digest("hex");
}

/** Constant-time string compare (lengths leak, contents don't). */
export function safeEqual(a: string, b: string): boolean {
  const ba = Buffer.from(a), bb = Buffer.from(b);
  return ba.length === bb.length && timingSafeEqual(ba, bb);
}

export function passwordConfigured(): boolean {
  return Boolean(process.env.WINE_APP_PASSWORD);
}

/** True when the request carries a cookie proving the password. */
export function requestIsAuthed(cookieHeader: string | null): boolean {
  const password = process.env.WINE_APP_PASSWORD;
  if (!password || !cookieHeader) return false;
  const cookies: Record<string, string> = {};
  for (const part of cookieHeader.split(";")) {
    const i = part.indexOf("=");
    if (i < 0) continue;
    try {
      cookies[part.slice(0, i).trim()] = decodeURIComponent(part.slice(i + 1).trim());
    } catch { /* malformed cookie value: ignore that cookie, never 500 */ }
  }
  const presented = cookies[COOKIE_NAME];
  if (!presented) return false;
  return safeEqual(presented, authCookieValue(password));
}
