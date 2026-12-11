import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 30;

/** GET /api/fetch-blob?url=... -> { ok, dataUrl, contentType }
 *
 * Server-side image download for bottle shots. The dashboard downloads
 * images from producer/retailer pages and the weserv image proxy, so any
 * https host is allowed here — but the response must actually be an
 * image, is capped at 12 MB (the same cap the app applies), and the
 * whole app sits behind the password gate, so this is not a public proxy.
 * Returns the image as a base64 data URL, which the app can use exactly
 * like a Blob it fetched itself. */
const MAX_BYTES = 12 * 1024 * 1024;

export async function GET(req: Request) {
  const url = new URL(req.url).searchParams.get("url");
  if (!url) return NextResponse.json({ error: "Missing url" }, { status: 400 });
  let target: URL;
  try {
    target = new URL(url);
  } catch {
    return NextResponse.json({ error: "Bad url" }, { status: 400 });
  }
  if (target.protocol !== "https:") {
    return NextResponse.json({ error: "Only https allowed" }, { status: 403 });
  }
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 20000);
  try {
    const r = await fetch(target.href, { signal: ctl.signal, redirect: "follow" });
    if (!r.ok) {
      return NextResponse.json({ ok: false, error: "HTTP " + r.status }, { status: 502 });
    }
    const contentType = r.headers.get("content-type") || "";
    if (!contentType.startsWith("image/")) {
      return NextResponse.json({ ok: false, error: "Not an image" }, { status: 502 });
    }
    const buf = Buffer.from(await r.arrayBuffer());
    if (buf.length > MAX_BYTES || buf.length < 2500) {
      return NextResponse.json({ ok: false, error: "Image size out of range" }, { status: 502 });
    }
    const dataUrl = `data:${contentType.split(";")[0]};base64,${buf.toString("base64")}`;
    return NextResponse.json({ ok: true, dataUrl, contentType: contentType.split(";")[0] });
  } catch (e) {
    return NextResponse.json(
      { ok: false, error: (e as Error).message || "Fetch failed" },
      { status: 502 }
    );
  } finally {
    clearTimeout(timer);
  }
}
