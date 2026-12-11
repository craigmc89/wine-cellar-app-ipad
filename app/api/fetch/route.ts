import { NextResponse } from "next/server";
import { fetchText } from "../../../lib/search-server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 30;

/** GET /api/fetch?url=... -> { ok, status, text }
 *
 * Server-side text fetch for the dashboard's lookups. The app's own
 * searches run through the Jina Reader and CORS-proxy routes, so only
 * those hosts are allowed here; anything else is refused. That keeps
 * this from becoming an open proxy while covering every URL the app
 * actually fetches (search pages and producer/retailer pages, always
 * via the reader/proxy prefixes). */
const ALLOWED_HOSTS = new Set([
  "r.jina.ai",
  "proxy.cors.dev",
  "images.weserv.nl",
  "search.brave.com",
  "html.duckduckgo.com",
  "duckduckgo.com",
]);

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
  if (target.protocol !== "https:" || !ALLOWED_HOSTS.has(target.hostname)) {
    return NextResponse.json({ error: "Host not allowed" }, { status: 403 });
  }
  try {
    const text = await fetchText(target.href, 25000);
    if (Buffer.byteLength(text, "utf8") > MAX_BYTES) {
      return NextResponse.json({ error: "Response too large" }, { status: 413 });
    }
    return NextResponse.json({ ok: true, status: 200, text });
  } catch (e) {
    return NextResponse.json(
      { ok: false, error: (e as Error).message || "Fetch failed" },
      { status: 502 }
    );
  }
}
