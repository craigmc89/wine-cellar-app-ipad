import { NextResponse } from "next/server";
import { fetchText } from "../../../lib/search-server";
import { isPrivateHost } from "../../../lib/net-guard";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 30;

/** GET /api/fetch?url=... -> { ok, status, text }
 *
 * Server-side text fetch for the dashboard's lookups. Only the search
 * reader/proxy hosts the app actually uses are allowed, on port 443,
 * and for the proxy hosts the INNER url must itself be a public https
 * URL — otherwise r.jina.ai/<anything> turns this into an open proxy
 * (14 Dec 2026 hardening). Redirects are re-validated inside
 * fetchText when a validator is supplied. */
const ALLOWED_HOSTS = new Set([
  "r.jina.ai",
  "proxy.cors.dev",
  "images.weserv.nl",
  "search.brave.com",
  "html.duckduckgo.com",
  "duckduckgo.com",
]);
const PROXY_HOSTS = new Set(["r.jina.ai", "proxy.cors.dev"]);


function allowedTarget(target: URL): boolean {
  if (target.protocol !== "https:") return false;
  if (target.port && target.port !== "443") return false;
  if (target.username || target.password) return false;
  if (!ALLOWED_HOSTS.has(target.hostname)) return false;
  if (PROXY_HOSTS.has(target.hostname)) {
    const inner = target.pathname.slice(1) +
      (target.search ? target.search : "");
    let innerUrl: URL;
    try { innerUrl = new URL(decodeURIComponent(inner)); }
    catch { return false; }
    if (innerUrl.protocol !== "https:") return false;
    if (innerUrl.port && innerUrl.port !== "443") return false;
    if (innerUrl.username || innerUrl.password) return false;
    if (isPrivateHost(innerUrl.hostname)) return false;
  }
  if (target.hostname === "images.weserv.nl") {
    const inner = target.searchParams.get("url") || "";
    const host = inner.replace(/^https?:\/\//, "").split(/[/?#]/)[0];
    if (!host || isPrivateHost(host)) return false;
  }
  return true;
}

const MAX_BYTES = 5 * 1024 * 1024;

export async function GET(req: Request) {
  const url = new URL(req.url).searchParams.get("url");
  if (!url) return NextResponse.json({ error: "Missing url" }, { status: 400 });
  let target: URL;
  try {
    target = new URL(url);
  } catch {
    return NextResponse.json({ error: "Bad url" }, { status: 400 });
  }
  if (!allowedTarget(target)) {
    return NextResponse.json({ error: "Host not allowed" }, { status: 403 });
  }
  try {
    const text = await fetchText(target.href, 25000, {
      maxBytes: MAX_BYTES,
      validateUrl: (u: string) => {
        try { return allowedTarget(new URL(u)); } catch { return false; }
      },
    });
    return NextResponse.json({ ok: true, status: 200, text });
  } catch (e) {
    console.error("[wine-cellar] fetch proxy failed:", e);
    return NextResponse.json(
      { ok: false, error: "Fetch failed" },
      { status: 502 }
    );
  }
}
