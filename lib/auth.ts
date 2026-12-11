import { createHmac } from "crypto";

export const COOKIE_NAME = "wc_auth";
const COOKIE_MESSAGE = "wine-cellar-auth-v1";

/** The cookie value for a correct password: HMAC-SHA256 of a fixed
 *  message, keyed by the password. The password itself never leaves
 *  the server and is never stored in the cookie. */
export function authCookieValue(password: string): string {
  return createHmac("sha256", password).update(COOKIE_MESSAGE).digest("hex");
}

export function passwordConfigured(): boolean {
  return Boolean(process.env.WINE_APP_PASSWORD);
}

/** True when the request carries a cookie proving the password. */
export function requestIsAuthed(cookieHeader: string | null): boolean {
  const password = process.env.WINE_APP_PASSWORD;
  if (!password || !cookieHeader) return false;
  const cookies = Object.fromEntries(
    cookieHeader.split(";").map((part) => {
      const i = part.indexOf("=");
      return [part.slice(0, i).trim(), decodeURIComponent(part.slice(i + 1).trim())];
    })
  );
  const presented = cookies[COOKIE_NAME];
  if (!presented) return false;
  const expected = authCookieValue(password);
  if (presented.length !== expected.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i++) diff |= presented.charCodeAt(i) ^ expected.charCodeAt(i);
  return diff === 0;
}
